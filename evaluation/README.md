# CleanTech evaluation

Begin with the [recorded baseline](history.md) and [guardrail probes](preflight.md).
Run these commands from the CleanTech-Agent root with Python 3.10 or newer. Offline checks use only the standard library.

```sh
python3 -m unittest evaluation.test_eval
python3 -m evaluation.history
python3 -m evaluation.preflight
```

## Rebuild the benchmark

Keep original data, passages and generated reports in the ignored directory below. Do not commit the source archive, credentials, or real chat histories.

```sh
mkdir -p evaluation/private
cd evaluation/private
python3 ../import_cases.py CleanTech-50answers.txt cleantech_media_dataset_v3_2024-10-28.csv cases.jsonl
cd ../..
```

The converter expects the original numbered query, desired output and single-line reference IDs. It resolves the CSV's unlabeled ID column (also accepted as `Unnamed: 0`) to URLs and rejects missing IDs, malformed inputs or unexpected counts. Check that IDs point to the intended articles before accepting labels. Each question starts with provenance `unverified`. Only set `human-reviewed` after a person has checked the reference against the articles. Record reviewer and date alongside it. Keep questions sharing an article together when splitting development and test sets. Freeze the benchmark before tuning.

## Record one run, then replay it

Generation requires the backend dependencies, a populated Chroma directory, and funded OpenAI access. This command can incur API charges. Use a small subset first. Replace the sample index label with your own snapshot identifier. The runner records real tool calls, source passages, response status, timings and model settings. No passage trace is included in the public API. If generation fails, it stops and preserves the completed rows.

```sh
python3 -m evaluation.run generate evaluation/private/cases.jsonl evaluation/private/baseline.jsonl --index-version archive-v1
python3 -m evaluation.run score evaluation/private/baseline.jsonl evaluation/private/offline
```

Scoring alone uses no network. Use a new output directory for each run. Inspect `report.json` and the blinded `review.csv`. Check the reported count against the input count, especially after a partial run. Only compare matching question sets, model configurations and corpus snapshots.

- Retrieval uses the first five distinct valid article URLs across actual tool calls in encounter order. Precision divides hits by returned articles, recall by expected articles. F1 and reciprocal rank are computed per question before averaging. A missing label set gets no retrieval score. URL matching can miss alternative valid reporting.
- Citation ID validity checks whether a number exists. It cannot establish factual support. Citation presence counts answers with at least one number. Missing citations are visible separately.
- Blocked answers and errors are reported outside successful answers. Every mean has a denominator. Check coverage before interpreting a high score. The notebook used a different retrieval method, so its F1 is not a direct comparison.
- Keep the original 50-question comparison separate from new adversarial probes. Add unanswerable questions, outdated sources and multi-turn cases before making production claims.

## Independent review

Have two people independently label factual claims in the CSV before showing them model scores. Count claims supported by their cited text, flag contradictions, and record missing facts. Resolve disagreements against the original documents. Check cases where reviewers disagree with the judge. A human-reviewed reference is used only for completeness.

Optional paid evaluation sends the question, answer, numbered passages and any approved reference to AWS Bedrock. Use authorized material only. Configure AWS credentials through the standard SDK chain, select a permitted region, and set BEDROCK_JUDGE_MODEL to a Converse-compatible Claude or Amazon Nova model ID or inference profile ID. No AWS resources are created by the runner.

```sh
python3 -m pip install 'boto3>=1.34.131'
python3 -m evaluation.run score evaluation/private/baseline.jsonl evaluation/private/independent --judge "$BEDROCK_JUDGE_MODEL"
```

The optional judge accepts GPT baseline traces and a different model family. It does not see generator identity. Supported or contradicted claims require an exact quotation from a cited passage. This verifies quote existence only. Inspect the claim and quote pairs manually for correct attribution, entailment and omitted claims. Failed judge calls are recorded separately. Do not interpret missing judgements as zeros or as passes. No external judge is required for human review.

## Offline retrieval baseline

[Archive audit](archive.md) uses Python with SQLite FTS5. Pass the extracted archive directory containing both CSVs, plus the converted cases. Run from the repository root.

```sh
python3 -m evaluation.archive /path/to/archive evaluation/private/cases.jsonl evaluation/private > evaluation/archive.md
```

The private rankings contain every question, reference ID, top-five result and matching rank. Keep the 50 questions for development because results have already informed design choices. For final testing, commission fresh questions from different articles and have independent reviewers check the expected facts and source IDs. The smaller CSV is useful for regression checks after URL review, but previous notebook use makes it unsuitable as a fresh test.
