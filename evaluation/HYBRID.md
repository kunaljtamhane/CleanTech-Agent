# Article retrieval experiment

[Recorded comparison](comparison.md) · [Benchmark preparation](README.md)

The original agent uses Chroma with OpenAI embeddings. Each of the new modes returns LangChain documents to the same retrieval and summarization tools. The search stage runs locally. The agent and summarizer still call OpenAI when answering.

## Reproduce locally

From the repository root, use Python 3.12+ with SQLite FTS5 and the converted cases. The recorded run used Python 3.14 on Apple Silicon, numpy 2.5.3, onnxruntime 1.30.0, tokenizers 0.23.2 and langchain-core 1.6.5. The model downloads are pinned by revision and SHA-256. The first two commands below prepare a fresh index directory. Skip them for the existing local index.

```sh
python3 backend/fetch_models.py evaluation/private
python3 backend/hybrid.py /path/to/cleantech_media_dataset_v3_2024-10-28.csv evaluation/private
python3 -m evaluation.compare evaluation/private evaluation/private/cases.jsonl evaluation/private/comparison-v2.json
HYBRID_DIR="$PWD/evaluation/private" python3 -m unittest evaluation.test_eval evaluation.test_hybrid
```

## Backend settings

Set RETRIEVAL_MODE before starting the process. Both FastAPI and the evaluation runner use the same factory.

| Mode | Behavior |
|---|---|
| chroma | Existing default. Uses CHROMA_DIR and OpenAI embeddings. |
| bm25 | SQLite FTS5 over full article bodies and titles. |
| hybrid | Fuse keyword and MiniLM ranks, then rerank 20 candidates with a cross-encoder. |
| anchored | Preserve three keyword hits and fill remaining slots from the reranked list. |

For the three new modes, HYBRID_DIR must point to an immutable directory containing articles.db and, for neural modes, models/encoder and models/reranker. Each model directory has model.onnx and tokenizer.json. Only mount these index artifacts in staging. Keep case files, traces and rankings private. Never replace the database while readers are connected. Build a new version and switch paths after validation. To roll back, set RETRIEVAL_MODE=chroma and restart with the original Chroma volume.

For Modal, use a separate staging app and mount the versioned artifacts in a private volume. Verify the pinned quantized graphs and FTS5 on the target CPU before promoting. Docker users should mount the directory read-only. RETRIEVER_K defaults to 5 and supports 1–20 for these modes. No new mode changes the input guardrails.

## Interpretation

BM25 won this comparison. Keep it as the lexical baseline. Do not replace production Chroma on the basis of this run. The encoder only reads titles and article leads. Information deep in long articles can be missed. Try passage embeddings with article-level consolidation next, and compare using a fresh test set. Ranking a reference URL does not prove the returned passage supports the generated answer.

## Passage-level MiniLM index

[See the paired results](passages.md). The original article index stays in place. Use the environment with the dependencies above. Build from the cleaned article database, then audit the recorded character offsets and compare against the article baseline.

```sh
export HYBRID_DIR="$PWD/evaluation/private"
python3 -m backend.passages "$HYBRID_DIR"
python3 -m evaluation.check_windows "$HYBRID_DIR"
python3 -m unittest evaluation.test_eval evaluation.test_hybrid evaluation.test_passages
python3 -m evaluation.passage_compare "$HYBRID_DIR" "$HYBRID_DIR/cases.jsonl" \
  /path/to/archive/cleantech_rag_evaluation_data_2024-09-20.csv \
  "$HYBRID_DIR/passage-comparison.json"
```

Each article is tokenized once without truncation. The encoder receives up to 24 title tokens followed by 192 body tokens with a 32-token overlap. The saved excerpt indexes refer to the cleaned body in articles.db. They are zero-based character offsets, exclusive at the end. Each article receives its best passage score. This can favor long articles with many opportunities to match. URL deduplication happens before fusion.

| RETRIEVAL_MODE | Evidence passed to the agent |
|---|---|
| passage | Best-matching passage for each of the highest-scoring articles |
| passage_rrf | Fuse the two rankings without a reranker. Include the previous and next windows from the same article where available (up to 512 body tokens). |
| passage_hybrid | Best passage per candidate after lexical and semantic fusion, then cross-encoder reranking |
| passage_anchored | Same passage selection, preserving three BM25 results before filling remaining slots |

The query encoder still uses the previous 128-token limit for comparability. Citation metadata retains the title, date, URL and domain. Local traces also retain passage numbers and offsets. The index uses the pinned ONNX graphs and a memory-mapped matrix with 384 float32 components per passage. Search scores are request-local.

The build checkpoints every 256 articles in passages/part-*.npz. Restart an interrupted build with the same command and inputs. Use a fresh directory if changing the model, archive or window settings. For staging mount the original articles.db and models, plus passages/manifest.json, passages/locations.bin and passages/vectors.bin. Checkpoints and benchmark inputs are unnecessary at runtime. Never overwrite an index serving requests. Leave the deployment on chroma until target-host testing and answer evaluation are complete.
