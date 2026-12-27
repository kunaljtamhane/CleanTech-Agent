# CleanTech archive audit

Offline run with SQLite 3.50.4 FTS5. No model calls.

- 20,111 articles, 50 questions, 50 distinct question texts.
- 102 article references across 29 unique IDs. 25 IDs recur.
- 35 different reference sets. 12 questions list a single article.
- 0 shared article URLs with the separate archive evaluation CSV (23 rows).
- The separate CSV contains 21 distinct questions. 4 rows have no matching archive URL (question IDs 1, 2, 3, 21). Review those labels before scoring.
- 6 questions blocked by the local input filter.

## Article retrieval

Each query uses only the question text. Search titles and full article bodies with default BM25 weights, English stemming and OR across distinct terms after stopword removal. Deduplicate by URL. Match the first five results against reference URLs. Average each metric over questions.

| Probe | Questions | Precision@5 | Recall@5 | F1@5 | MRR@5 | No hit | All found |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 50 | 0.1800 | 0.5600 | 0.2664 | 0.5170 | 14 | 21 |
| Allowed | 44 | 0.1773 | 0.5341 | 0.2606 | 0.5034 | 13 | 17 |
| Blocked | 6 | 0.2000 | 0.7500 | 0.3095 | 0.6167 | 1 | 4 |

The filter was measured separately. Every question went through offline search. No answers were generated. Missing labels can penalize valid alternative articles. The historical Chroma run ranked chunks, so these scores do not establish which system is better.

## Blocked questions

| ID | Reference IDs | Matching ranks in offline search |
|---|---|---|
| 10 | 95125 | [1] |
| 14 | 41550 | [1] |
| 15 | 41549 | [2] |
| 27 | 95125, 63662 | [5] |
| 47 | 41550, 95114 | [1, 4] |
| 50 | 95116, 95122, 41549, 103176, 47487 | None |

## Preventing evaluation leakage

Keep questions sharing an article together. Assign groups before tuning, or collect a fresh test set if the groups are too concentrated. The most frequently referenced IDs are 47487 (10 questions), 47488 (8 questions), 95122 (7 questions), 103176 (6 questions), 95114 (6 questions).

Connected group sizes in questions: [45, 2, 2, 1]
