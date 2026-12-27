# Passage retrieval experiment

133,567 passages from 20,111 articles. Each search returns five distinct article URLs. 50 questions were run through both indexes on the same CPU.

| Ranking | Precision | Recall | F1 | MRR | Any hit | All found |
|---|---:|---:|---:|---:|---:|---:|
| bm25 | 0.1800 | 0.5600 | 0.2664 | 0.5170 | 36 | 21 |
| lead vector | 0.0840 | 0.3017 | 0.1275 | 0.3257 | 20 | 11 |
| lead rrf | 0.1480 | 0.4683 | 0.2192 | 0.4883 | 30 | 18 |
| lead hybrid | 0.1440 | 0.4650 | 0.2137 | 0.4923 | 31 | 17 |
| lead anchored | 0.1520 | 0.4800 | 0.2255 | 0.4940 | 31 | 18 |
| passages vector | 0.1080 | 0.3767 | 0.1640 | 0.3923 | 26 | 12 |
| passages rrf | 0.1760 | 0.5483 | 0.2602 | 0.5823 | 36 | 20 |
| passages hybrid | 0.1480 | 0.4650 | 0.2185 | 0.5300 | 32 | 16 |
| passages anchored | 0.1720 | 0.5350 | 0.2537 | 0.5180 | 36 | 19 |

## Paired comparison

- Vector returned more expected articles for 7 questions, tied for 42 and returned fewer for 1.
- Hybrid returned more expected articles for 4 questions, tied for 43 and returned fewer for 3.
- Anchored returned more expected articles for 5 questions, tied for 45 and returned fewer for 0.

## Evidence check on the separate reference CSV

19 of 23 rows had a matching article URL and reference excerpt in the archive. These span 18 distinct questions. Unmatched rows are excluded.

- Lead hybrid found the right article in 15 rows and returned the complete reference excerpt in 9.
- Passages hybrid found the right article in 14 rows and returned the complete reference excerpt in 5.

Matching ignores spaces, punctuation and case. A paraphrase or partial excerpt can still be useful. This check does not judge factual accuracy.

Exploratory context test: passage fusion without reranking found the correct article in 14 rows. With the same rankings, exact excerpt matches went from 4 using a single passage to 9 including one neighbor on each side. The wider text increases the generation input budget.

## Search cost and method

- Lead hybrid median 217 ms, p95 264 ms.
- Passages hybrid median 206 ms, p95 255 ms.

Timings include keyword search, query embedding, fusion, passage selection and reranking. They exclude model startup and answer generation. The lead baseline embeds the title and opening 128 tokens combined. Its reranker sees a keyword-selected excerpt. The passage version embeds every 192-token window with a 32-token overlap and up to 24 title tokens. The highest cosine similarity determines each article’s score and excerpt.

Both systems use the same MiniLM models, BM25 article index, 50 candidates per branch and rank fusion offset of 60. RRF denotes reciprocal rank fusion. Hybrid reranks the first 20 fused results. Anchored keeps the top three keyword results and fills remaining slots from the reranked list.

Question-level means use the supplied article labels. Many labels overlap across questions. Treat these results as development evidence. The production Chroma index, topic filters and chat model were excluded.
