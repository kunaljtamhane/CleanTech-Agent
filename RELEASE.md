# CleanTech Desk · Passage retrieval and evaluation v1

This release adds an offline search and evaluation pipeline alongside the live research assistant. The application still defaults to Chroma with OpenAI embeddings. Google sign-in, saved conversations, the chat interface, the generation model and the portfolio are unchanged. The release does not provision AWS resources or switch the Modal deployment.

## What changed

1. **Evidence capture and independent review** (`80e3e9c`). Both search tools can now record the actual query, article metadata and retrieved passages for each call. Tracing is opt-in and stays outside the public API. Generation and scoring run separately, so the same answers can be reviewed repeatedly. The optional Bedrock judge uses a different model family, receives numbered evidence and must supply matching quotations for supported or contradicted claims. Unverified reference answers are withheld. Failed judgements are counted separately. A blinded CSV supports human review.
2. **Archive validation and keyword baseline** (`6aab522`). The importer resolves the original article IDs to URLs, handles the unnamed ID column and checks the 50-question input. SQLite FTS5 searches titles and full article bodies using BM25. Duplicate URLs count once. The audit found 102 references to 29 distinct articles. Forty-five questions are linked through shared articles, so a random split could reuse evidence across training and testing.
3. **Local hybrid retrieval** (`afead1a`). Pinned, checksum-verified MiniLM models provide semantic retrieval and cross-encoder reranking. Each branch contributes up to 50 distinct articles. Reciprocal rank fusion combines the lists using an offset of 60. The hybrid reranker scores 20 candidates. An alternative keeps the first three BM25 results and uses the reranked list for the remaining positions.
4. **Passage indexing** (`e2e9f71`). The earlier semantic index saw only the title and opening text. The new index spans 20,447,604 body tokens across 20,111 articles. Each of 133,567 windows contains up to 192 body tokens with 32 tokens of overlap, plus up to 24 title tokens. The index stores 384-dimensional vectors and character offsets. Search uses the strongest passage per article, then deduplicates URLs. The fused mode can return neighboring passages from the same article to preserve context.

## Results and decision

The paired test used the same 50 development questions, source labels and top-five cutoff. Precision, recall, F1 and reciprocal rank are averaged over questions. Higher reciprocal rank means the first matching source tends to appear earlier.

| Method | Precision@5 | Recall@5 | F1@5 | MRR@5 |
|---|---:|---:|---:|---:|
| BM25 | 18.00% | **56.00%** | **0.2664** | 0.5170 |
| Title and lead vectors | 8.40% | 30.17% | 0.1275 | 0.3257 |
| Passage vectors | 10.80% | 37.67% | 0.1640 | 0.3923 |
| Passage rank fusion | 17.60% | 54.83% | 0.2602 | **0.5823** |
| Passage fusion with reranking | 14.80% | 46.50% | 0.2185 | 0.5300 |
| Three BM25 results plus reranked passages | 17.20% | 53.50% | 0.2537 | 0.5180 |

Passage vectors gained 7.50 percentage points of recall over lead vectors. BM25 still led on recall. Reranking reduced recall compared with rank fusion alone. The last recorded CPU run measured a 206 ms median and 255 ms p95 for passage hybrid search, excluding startup and generation.

On a separate excerpt check, 19 of 23 rows matched an article URL and reference text. Four unmatched rows were excluded. Holding rank fusion fixed, expanding one passage on either side increased complete excerpt matches from 4 to 9 of 19. Wider context also consumes more input tokens.

**Decision:** retain the production configuration. The experiments bypassed topic filters and did not test the production Chroma index, generate fresh answers or run the Bedrock judge. Finding a labeled article does not establish factual accuracy. The original notebook used GPT-4o-mini to generate and judge responses. Its 8.38/10 average should not be presented as independent verification.

## Reproduction and operations

- Start with the [evaluation guide](evaluation/README.md) and [index setup](evaluation/HYBRID.md). Supply the original archive and evaluation inputs locally. The release excludes the new private inputs, embedding files, model weights and per-question traces.
- Review the [historical baseline](evaluation/history.md), [guardrail probes](evaluation/preflight.md), [archive audit](evaluation/archive.md), [article comparison](evaluation/comparison.md) and [passage comparison](evaluation/passages.md).
- The release passed 24 tests with the full local index, including concurrent retrieval, URL deduplication, corruption detection, passage boundaries and source offsets. The coverage audit verified all source tokens and stored offsets. The 13 separate guardrail probes exposed seven expected-behavior mismatches. Those remain open.
- For staging, mount the versioned index read-only, set HYBRID_DIR to its root and select RETRIEVAL_MODE. Options are chroma (default), bm25, hybrid, anchored, passage, passage_rrf, passage_hybrid and passage_anchored. Start with passage_rrf for a test of wider evidence. The agent still requires funded OpenAI access to generate answers.
- To roll back a staging switch, restore RETRIEVAL_MODE=chroma, the existing CHROMA_DIR and credentials, then restart the backend. The original index remains separate. Before promoting a change, evaluate fresh questions with independent reviewers and check latency and memory on the deployment host.
