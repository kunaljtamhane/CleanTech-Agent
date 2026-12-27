# Historical baseline

Extracted from the saved notebook outputs. No new inference was performed.

| Measure | Recorded value |
|---|---:|
| Questions | 50 |
| Distinct reference IDs | 29 |
| Precision | 0.1280 |
| Recall | 0.4267 |
| Retrieval F1 | 0.1926 |
| Queries with F1 below 0.2 | 22 |
| ROUGE-L F1 | 0.1732 |
| BLEU | 0.0204 |
| BERTScore F1 | 0.8524 |
| Same-model judge out of 10 | 8.38 |

The original GPT-4o-mini judge saw the question, reference and answer without retrieved passages.
The notebook also evaluated a separate retrieval call. The reference authorship and independence
of the test split remain unverified. These scores cannot establish how many claims the sources support.

The portfolio case study lists a different run (retrieval F1 0.1983, BERTScore 0.863).
Retain both as historical records until their datasets, prompts and run versions can be matched.
