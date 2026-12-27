"""Convert the original notebook inputs to a reviewable benchmark."""
import csv
import json
import re
import sys
from pathlib import Path


def convert(text, rows):
    index = {}
    for row in rows:
        key = row["Unnamed: 0"] if "Unnamed: 0" in row else row[""]
        if key in index:
            raise ValueError(f"Duplicate article ID {key}")
        index[key] = row["url"].strip()
    markers = list(re.finditer(r"(?mi)^\s*\**(\d+)\.\s*Query:\**\s*", text))
    if not markers:
        raise ValueError("No numbered queries found")
    cases = []
    for i, marker in enumerate(markers):
        block = text[marker.end():markers[i+1].start() if i+1 < len(markers) else None]
        q, rest = re.split(r"\**Desired Output:\**", block, maxsplit=1, flags=re.I)
        ref, ids = re.split(r"\**Referenced Articles?(?: IDs?)?:\**", rest, maxsplit=1, flags=re.I)
        line = ids.strip().splitlines()[0].strip("* ")
        line = re.sub(r"\s+\([^()0-9]*\)$", "", line)
        if not re.fullmatch(r"[\d,;\s\[\]]+", line):
            raise ValueError(f"Check references for query {marker[1]}")
        keys = re.findall(r"\d+", line)
        urls = [index[k] for k in keys]
        if not q.strip() or not ref.strip() or not urls or not all(
                u.startswith(("http://", "https://")) for u in urls):
            raise ValueError(f"Incomplete case {marker[1]}")
        cases.append(dict(id=marker[1], question=q.strip(), reference=ref.strip(),
                          provenance="unverified", expected_urls=urls, article_ids=keys))
    if len({r["id"] for r in cases}) != len(cases):
        raise ValueError("Duplicate question IDs")
    return cases


if __name__ == "__main__":
    csv.field_size_limit(10_000_000)
    with open(sys.argv[2], encoding="utf-8-sig", newline="") as f:
        cases = convert(Path(sys.argv[1]).read_text(encoding="utf-8-sig"), csv.DictReader(f))
    if len(cases) != 50:
        raise ValueError(f"Expected 50 cases, got {len(cases)}")
    with open(sys.argv[3], "x", encoding="utf-8") as out:
        for case in cases:
            print(json.dumps(case, ensure_ascii=False), file=out)
