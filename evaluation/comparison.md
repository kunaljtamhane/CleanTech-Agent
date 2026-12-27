# CleanTech retrieval comparison

50 questions · 20,111 articles · top 5 distinct URLs · offline CPU run

| Method | Precision | Recall | F1 | MRR | Any hit | All found |
|---|---:|---:|---:|---:|---:|---:|
| BM25 | 0.1800 | 0.5600 | 0.2664 | 0.5170 | 36 | 21 |
| MiniLM | 0.0840 | 0.3017 | 0.1275 | 0.3257 | 20 | 11 |
| Rank fusion | 0.1480 | 0.4683 | 0.2192 | 0.4883 | 30 | 18 |
| Fusion + reranker | 0.1440 | 0.4650 | 0.2137 | 0.4923 | 31 | 17 |
| BM25 top three + reranked remainder | 0.1520 | 0.4800 | 0.2255 | 0.4940 | 31 | 18 |

Hybrid wins, ties and losses by number of correct articles in the first five:

- Hybrid vs bm25 (W/T/L): 2/38/10
- Hybrid vs vector (W/T/L): 14/35/1
- Hybrid vs rrf (W/T/L): 5/40/5
- Hybrid vs anchored (W/T/L): 4/40/6

Median full search 209 ms, p95 223 ms. Model loading and generation excluded.

BM25 uses full articles. The MiniLM encoder reads titles and leads up to 128 tokens.
Each route supplies 50 candidates to reciprocal rank fusion (offset 60). A MiniLM cross-encoder
scores the first 20 using the question, title and a passage chosen by query-term coverage.
The anchored variant preserves the first three BM25 articles and fills the remaining slots
from reranked candidates. It was added after inspecting the initial results and is exploratory.
Precision, recall, F1 and MRR are question averages. Every question is searched, bypassing topic filters.
Labels never enter search. This is development-set retrieval, not an answer-quality test.
The production OpenAI/Chroma chunk index was not used. Alternative relevant sources can be missing
from labels, and many questions share articles. Validate on fresh evidence before launch.
