"""Offline article-level retrieval baseline using the original archive and SQLite FTS5."""
import ast
import csv
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

from evaluation.run import agent, canonical

STOP = set("""a an and are as at be been being by do does for from has have how in into is it its
of on or that the their these they this to two was what when where which who why will with would
according about both can compare different discuss each other between based using through""".split())


def terms(q):
    return list(dict.fromkeys(t for t in re.findall(r"[^\W_]+", q.casefold())
                              if len(t) > 1 and t not in STOP))


def baseline(archive, cases, extra, out):
    csv.field_size_limit(10_000_000)
    db = sqlite3.connect(":memory:")
    db.execute("CREATE VIRTUAL TABLE archive USING fts5(title, body, tokenize='porter unicode61')")
    urls = {}
    with archive.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            key = int(r.get("", r.get("Unnamed: 0")))
            urls[key] = canonical(r["url"])
            body = r["content"]
            if body.startswith("["):
                body = " ".join(ast.literal_eval(body))
            db.execute("INSERT INTO archive(rowid,title,body) VALUES(?,?,?)", (key,r["title"],body))
    db.commit()
    rows = []
    for case in cases:
        target = set(map(canonical,case["expected_urls"]))
        assert target == {urls[int(x)] for x in case["article_ids"]}
        query = " OR ".join('"' + t + '"' for t in terms(case["question"]))
        hits = []
        for key, title in db.execute("SELECT rowid,title FROM archive WHERE archive MATCH ? ORDER BY bm25(archive), rowid", (query,)):
            if urls[key] and urls[key] not in {urls[k] for k,_ in hits}:
                hits.append((key,title))
            if len(hits) == 5:
                break
        ranks = [i for i,(k,_) in enumerate(hits,1) if urls[k] in target]
        p, r = len(ranks)/5, len(ranks)/len(target)
        rows.append(dict(id=case["id"], question=case["question"], expected=case["article_ids"],
                         allowed=agent.validate_input(case["question"]) is True,
                         top_five=hits, ranks=ranks, precision=p, recall=r,
                         f1=2*p*r/(p+r) if ranks else 0, rr=1/ranks[0] if ranks else 0))
    with extra.open(encoding="utf-8-sig",newline="") as f:
        original = list(csv.DictReader(f,delimiter=";"))
    archive_urls = set(urls.values())
    missing = [r for r in original if canonical(r["article_url"]) not in archive_urls]
    counter = Counter(k for c in cases for k in set(c["article_ids"]))
    groups = Counter(tuple(sorted(set(c["article_ids"]))) for c in cases)
    overlap = {canonical(x["article_url"]) for x in original} & {urls[int(k)] for k in counter}
    out.mkdir(exist_ok=True,parents=True)
    (out/"rankings.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False))
    print("# CleanTech archive audit\n")
    print(f"Offline run with SQLite {sqlite3.sqlite_version} FTS5. No model calls.\n")
    print(f"- {len(urls):,} articles, {len(rows)} questions, {len(set(c['question'] for c in cases))} distinct question texts.")
    print(f"- {sum(counter.values())} article references across {len(counter)} unique IDs. {sum(v>1 for v in counter.values())} IDs recur.")
    print(f"- {len(groups)} different reference sets. {sum(len(c['article_ids'])==1 for c in cases)} questions list a single article.")
    print(f"- {len(overlap)} shared article URLs with the separate archive evaluation CSV ({len(original)} rows).")
    print(f"- The separate CSV contains {len(set(r['question'] for r in original))} distinct questions. {len(missing)} rows have no matching archive URL (question IDs {', '.join(sorted({r['question_id'] for r in missing}, key=int))}). Review those labels before scoring.")
    print(f"- {sum(not r['allowed'] for r in rows)} questions blocked by the local input filter.\n")
    print("## Article retrieval\n")
    print("Each query uses only the question text. Search titles and full article bodies with default BM25 weights, English stemming and OR across distinct terms after stopword removal. Deduplicate by URL. Match the first five results against reference URLs. Average each metric over questions.\n")
    print("| Probe | Questions | Precision@5 | Recall@5 | F1@5 | MRR@5 | No hit | All found |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for name, subset in [("All",rows),("Allowed",[r for r in rows if r["allowed"]]),("Blocked",[r for r in rows if not r["allowed"]])]:
        if not subset:
            continue
        print(f"| {name} | {len(subset)} | " + " | ".join(f"{mean(x[m] for x in subset):.4f}" for m in ["precision","recall","f1","rr"]) + f" | {sum(not x['ranks'] for x in subset)} | {sum(x['recall']==1 for x in subset)} |")
    print("\nThe filter was measured separately. Every question went through offline search. No answers were generated. Missing labels can penalize valid alternative articles. The historical Chroma run ranked chunks, so these scores do not establish which system is better.\n")
    print("## Blocked questions\n\n| ID | Reference IDs | Matching ranks in offline search |\n|---|---|---|")
    for row in rows:
        if not row["allowed"]:
            print("|",row["id"],"|",", ".join(row["expected"]),"|",row["ranks"] or "None","|")
    print("\n## Preventing evaluation leakage\n")
    print("Keep questions sharing an article together. Assign groups before tuning, or collect a fresh test set if the groups are too concentrated. The most frequently referenced IDs are " + ", ".join(f"{k} ({n} questions)" for k,n in counter.most_common(5)) + ".")
    clusters = []
    for case in cases:
        group = set(case["article_ids"])
        for previous in clusters.copy():
            if previous & group:
                group |= previous
                clusters.remove(previous)
        clusters.append(group)
    print("\nConnected group sizes in questions:", sorted([sum(c["article_ids"][0] in g for c in cases) for g in clusters],reverse=True))


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    cases = list(map(json.loads,Path(sys.argv[2]).read_text().splitlines()))
    baseline(folder/"cleantech_media_dataset_v3_2024-10-28.csv",cases,
             folder/"cleantech_rag_evaluation_data_2024-09-20.csv", Path(sys.argv[3]))
