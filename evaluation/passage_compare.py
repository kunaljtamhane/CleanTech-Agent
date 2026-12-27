"""Compare article-lead vs full-text retrieval and independently check evidence spans."""

import csv
import json
import re
import sys
import time
from pathlib import Path
from statistics import mean, median

from backend.hybrid import MODELS, HybridRetriever, digest, identity
from evaluation.compare import metrics


def normalize(text):
    return "".join(re.findall(r"\w+", text.casefold()))


def evidence_test(engines, reference_csv, root):
    with reference_csv.open(encoding="utf-8-sig", newline="") as f:
        refs = list(csv.DictReader(f, delimiter=";"))
    engine = engines["passages"]
    by_url = {}
    for key, url in engine.urls.items():
        by_url.setdefault(url, []).append(key)
    results = []
    expanded = HybridRetriever(root, mode="passage_rrf")
    with engine.connect() as db:
        for row in refs:
            key = identity(row["article_url"])
            target = normalize(row["relevant_text"])
            outcome = {
                "example": row["example_id"],
                "question": row["question_id"],
                "matched": False,
            }
            results.append(outcome)
            if not key or not target:
                continue
            for article in by_url.get(key, []):
                body = db.execute(
                    "SELECT body FROM articles WHERE rowid=?", (article,)
                ).fetchone()[0]
                if target in normalize(body):
                    outcome["matched"] = True
                    break
            if not outcome["matched"]:
                continue
            runs = {
                label: retriever.search(row["question"])
                for label, retriever in engines.items()
            }
            for label, (ranked, docs) in runs.items():
                retriever = engines[label]
                matches = [i for i in ranked["hybrid"][:5] if retriever.urls[i] == key]
                outcome[label] = {
                    "article": bool(matches),
                    "span": any(target in normalize(docs[i][0]) for i in matches),
                }
            ranked, docs = runs["passages"]
            fused, expanded_docs = expanded.search(row["question"])
            if fused["rrf"][:5] != ranked["rrf"][:5]:
                raise ValueError("Context changed ranking")
            selected = [i for i in fused["rrf"][:5] if expanded.urls[i] == key]
            outcome["fusion"] = {
                "article": bool(selected),
                "single": any(target in normalize(docs[i][0]) for i in selected),
                "expanded": any(
                    target in normalize(expanded_docs[i][0]) for i in selected
                ),
            }
    return results


def run(root, cases_file, reference_csv, out):
    engines = {
        "lead": HybridRetriever(root),
        "passages": HybridRetriever(root, mode="passage_hybrid"),
    }
    cases = [
        json.loads(line) for line in cases_file.read_text().splitlines() if line.strip()
    ]
    records = []
    for row in cases:
        rec = {"id": row["id"], "ranks": {}, "ms": {}}
        for label, engine in engines.items():
            start = time.perf_counter()
            rankings, docs = engine.search(row["question"])
            rec["ms"][label] = round((time.perf_counter() - start) * 1000, 2)
            gold = set(map(identity, row["expected_urls"]))
            if (
                None in gold
                or not gold
                or gold != {engine.urls[int(i)] for i in row["article_ids"]}
            ):
                raise ValueError(row["id"])
            for method, ids in rankings.items():
                name = "bm25" if method == "bm25" else label + "_" + method
                top = ids[:5]
                if len({engine.urls[i] for i in top}) != 5:
                    raise ValueError("Expected five distinct articles")
                if name in rec["ranks"] and top != rec["ranks"][name]["ids"]:
                    raise ValueError("BM25 control changed")
                hits = [pos for pos, i in enumerate(top, 1) if engine.urls[i] in gold]
                rec["ranks"][name] = {
                    "ids": top,
                    "hits": hits,
                    **metrics(hits, len(gold)),
                }
            if label == "passages":
                rec["evidence"] = [
                    {
                        "id": i,
                        **{
                            k: docs[i][1][k]
                            for k in ("passage_index", "start_char", "end_char")
                        },
                    }
                    for i in rankings["hybrid"][:5]
                ]
        records.append(rec)
    spans = evidence_test(engines, reference_csv, root)
    manifest = engines["passages"].passages.manifest
    out.write_text(
        json.dumps(
            {
                "manifest": manifest,
                "models": MODELS,
                "cases": digest(cases_file),
                "references": digest(reference_csv),
                "results": records,
                "spans": spans,
            },
            indent=2,
        )
    )
    print("# Passage retrieval experiment\n")
    print(
        f"{manifest['count']:,} passages from {manifest['archive']['count']:,} articles. Each search returns five distinct article URLs. {len(records)} questions were run through both indexes on the same CPU.\n"
    )
    print("| Ranking | Precision | Recall | F1 | MRR | Any hit | All found |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for name in records[0]["ranks"]:
        rows = [r["ranks"][name] for r in records]
        scores = " | ".join(
            f"{mean(r[k] for r in rows):.4f}"
            for k in ("precision", "recall", "f1", "rr")
        )
        print(
            f"| {name.replace('_', ' ')} | {scores} | {sum(r['hit'] for r in rows)} | {sum(r['complete'] for r in rows)} |"
        )
    print("\n## Paired comparison\n")
    for method in ["vector", "hybrid", "anchored"]:
        differences = [
            len(r["ranks"]["passages_" + method]["hits"])
            - len(r["ranks"]["lead_" + method]["hits"])
            for r in records
        ]
        print(
            f"- {method.capitalize()} returned more expected articles for {sum(d > 0 for d in differences)} questions, tied for {differences.count(0)} and returned fewer for {sum(d < 0 for d in differences)}."
        )
    print("\n## Evidence check on the separate reference CSV\n")
    eligible = [s for s in spans if s["matched"]]
    print(
        f"{len(eligible)} of {len(spans)} rows had a matching article URL and reference excerpt in the archive. These span {len({s['question'] for s in eligible})} distinct questions. Unmatched rows are excluded.\n"
    )
    for name in engines:
        print(
            f"- {name.capitalize()} hybrid found the right article in {sum(r[name]['article'] for r in eligible)} rows and returned the complete reference excerpt in {sum(r[name]['span'] for r in eligible)}."
        )
    print(
        "\nMatching ignores spaces, punctuation and case. A paraphrase or partial excerpt can still be useful. This check does not judge factual accuracy.\n"
    )
    print(
        f"Exploratory context test: passage fusion without reranking found the correct article in {sum(s['fusion']['article'] for s in eligible)} rows. With the same rankings, exact excerpt matches went from {sum(s['fusion']['single'] for s in eligible)} using a single passage to {sum(s['fusion']['expanded'] for s in eligible)} including one neighbor on each side. The wider text increases the generation input budget.\n"
    )
    print("## Search cost and method\n")
    for name in engines:
        times = sorted(r["ms"][name] for r in records)
        print(
            f"- {name.capitalize()} hybrid median {median(times):.0f} ms, p95 {times[int(0.95 * len(times) + 0.99999) - 1]:.0f} ms."
        )
    print("""
Timings include keyword search, query embedding, fusion, passage selection and reranking. They exclude model startup and answer generation. The lead baseline embeds the title and opening 128 tokens combined. Its reranker sees a keyword-selected excerpt. The passage version embeds every 192-token window with a 32-token overlap and up to 24 title tokens. The highest cosine similarity determines each article’s score and excerpt.

Both systems use the same MiniLM models, BM25 article index, 50 candidates per branch and rank fusion offset of 60. RRF denotes reciprocal rank fusion. Hybrid reranks the first 20 fused results. Anchored keeps the top three keyword results and fills remaining slots from the reranked list.

Question-level means use the supplied article labels. Many labels overlap across questions. Treat these results as development evidence. The production Chroma index, topic filters and chat model were excluded.""")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
