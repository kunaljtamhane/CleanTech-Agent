"""Extract recorded numbers without executing the notebook or calling providers."""
from pathlib import Path
import json
import re

nb = Path(__file__).resolve().parents[1] / "notebooks/CSC_583_NLP_Final_Project.ipynb"
cells = json.loads(nb.read_text())["cells"]

def output(label):
    matches = ["".join("".join(o.get("text", [])) for o in cell.get("outputs", []))
               for cell in cells if label in "".join(cell["source"]) and cell["cell_type"] == "code"]
    if len(matches) != 1:
        raise ValueError(f"Expected one cell for {label}")
    return matches[0]

def extract(text, pattern):
    return re.search(pattern, text).group(1)

retrieval = output("STEP 2C: Running Retrieval Evaluation")
generation = output("STEP 3C: Calculating ROUGE-L")
judge = output("STEP 3D: LLM as Judge Evaluation")
mapping = output("STEP 2A: Creating Article ID Mapping")
print("# Historical baseline\n")
print("Extracted from the saved notebook outputs. No new inference was performed.\n")
print("| Measure | Recorded value |\n|---|---:|")
for label, text, pattern in [
    ("Questions",retrieval,r"Total Queries:\s+(\d+)"),
    ("Distinct reference IDs",mapping,r"references (\d+) unique"),
    ("Precision",retrieval,r"Average Precision:\s+([\d.]+)"),
    ("Recall",retrieval,r"Average Recall:\s+([\d.]+)"),
    ("Retrieval F1",retrieval,r"Average F1 Score:\s+([\d.]+)"),
    ("Queries with F1 below 0.2",retrieval,r"Poor Retrieval .*?:\s+(\d+)"),
    ("ROUGE-L F1",generation,r"Average F1:\s+([\d.]+)"),
    ("BLEU",generation,r"Average Score:\s+([\d.]+)"),
    ("BERTScore F1",generation.split("BERTScore:")[-1],r"Average F1:\s+([\d.]+)"),
    ("Same-model judge out of 10",judge,r"Average Score:\s+([\d.]+)"),
]:
    print(f"| {label} | {extract(text,pattern)} |")
print("""
The original GPT-4o-mini judge saw the question, reference and answer without retrieved passages.
The notebook also evaluated a separate retrieval call. The reference authorship and independence
of the test split remain unverified. These scores cannot establish how many claims the sources support.

The portfolio case study lists a different run (retrieval F1 0.1983, BERTScore 0.863).
Retain both as historical records until their datasets, prompts and run versions can be matched.
""".rstrip())
