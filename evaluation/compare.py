"""Compare article ranks using identical labels, archive, URL rules and cutoff."""

import json
import sys
import time
from pathlib import Path
from statistics import mean, median

from backend.hybrid import MODELS, HybridRetriever, digest, identity


def metrics(ranks, total):
    p, r = len(ranks) / 5, len(ranks) / total
    return {
        "precision": p,
        "recall": r,
        "f1": 2 * p * r / (p + r) if ranks else 0,
        "rr": 1 / ranks[0] if ranks else 0,
        "hit": int(bool(ranks)),
        "complete": int(len(ranks) == total),
    }


def compare(root, cases_file, out):
    engine = HybridRetriever(root)
    cases = [
        json.loads(line) for line in cases_file.read_text().splitlines() if line.strip()
    ]
    records = []
    for case in cases:
        start = time.perf_counter()
        results, _ = engine.search(case["question"])
        elapsed = (time.perf_counter() - start) * 1000
        # Labels are used only after retrieval.
        gold = set(map(identity, case["expected_urls"]))
        if (
            not gold
            or None in gold
            or gold != {engine.urls[int(i)] for i in case["article_ids"]}
        ):
            raise ValueError("Reference mismatch for " + case["id"])
        record = {"id": case["id"], "ms": round(elapsed, 2), "methods": {}}
        for name, ids in results.items():
            ranks = [pos for pos, i in enumerate(ids[:5], 1) if engine.urls[i] in gold]
            record["methods"][name] = {
                "ids": ids[:5],
                "hits": ranks,
                **metrics(ranks, len(gold)),
            }
        records.append(record)
    out.write_text(
        json.dumps(
            {
                "manifest": engine.manifest,
                "models": MODELS,
                "cases": digest(cases_file),
                "results": records,
            },
            indent=2,
        )
    )
    print("# CleanTech retrieval comparison\n")
    print(
        f"{len(cases)} questions · {len(engine.urls):,} articles · top 5 distinct URLs · offline CPU run\n"
    )
    print("| Method | Precision | Recall | F1 | MRR | Any hit | All found |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for name, label in [
        ("bm25", "BM25"),
        ("vector", "MiniLM"),
        ("rrf", "Rank fusion"),
        ("hybrid", "Fusion + reranker"),
        ("anchored", "BM25 top three + reranked remainder"),
    ]:
        data = [r["methods"][name] for r in records]
        print(
            f"| {label} | "
            + " | ".join(
                f"{mean(d[m] for d in data):.4f}"
                for m in ["precision", "recall", "f1", "rr"]
            )
            + f" | {sum(d['hit'] for d in data)} | {sum(d['complete'] for d in data)} |"
        )
    print(
        "\nHybrid wins, ties and losses by number of correct articles in the first five:\n"
    )
    for key in ["bm25", "vector", "rrf", "anchored"]:
        diff = [
            len(r["methods"]["hybrid"]["hits"]) - len(r["methods"][key]["hits"])
            for r in records
        ]
        print(
            f"- Hybrid vs {key} (W/T/L): {sum(x > 0 for x in diff)}/{diff.count(0)}/{sum(x < 0 for x in diff)}"
        )
    times = sorted(r["ms"] for r in records)
    print(
        f"\nMedian full search {median(times):.0f} ms, p95 {times[int(0.95 * len(times) + 0.99999) - 1]:.0f} ms. Model loading and generation excluded."
    )
    print("""
BM25 uses full articles. The MiniLM encoder reads titles and leads up to 128 tokens.
Each route supplies 50 candidates to reciprocal rank fusion (offset 60). A MiniLM cross-encoder
scores the first 20 using the question, title and a passage chosen by query-term coverage.
The anchored variant preserves the first three BM25 articles and fills the remaining slots
from reranked candidates. It was added after inspecting the initial results and is exploratory.
Precision, recall, F1 and MRR are question averages. Every question is searched, bypassing topic filters.
Labels never enter search. This is development-set retrieval, not an answer-quality test.
The production OpenAI/Chroma chunk index was not used. Alternative relevant sources can be missing
from labels, and many questions share articles. Validate on fresh evidence before launch.""")
    return records


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
