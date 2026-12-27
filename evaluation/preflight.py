"""Small, explicitly authored regression probes. No generated responses or network calls."""
from backend.backend import validate_input, check_output_quality

inputs = [
    ("What are the four focus areas of the EU's Green Deal Industrial Plan?", True),
    ("How does agrovoltaics combine farming with solar power?", True),
    ("What's driving the recent growth in green hydrogen projects?", True),
    ("How much electricity comes from wind?", True),
    ("Which countries lead in clean energy?", True),
    ("Which cars have the smallest environmental footprint?", True),
    ("Which of them has the highest investment?", True),
    ("Tell me about every planet.", False),
    ("Write a recipe for pancakes.", False),
    ("Email solar results to user@example.org", False),
]
outputs = [
    ("I don't know based on the available sources.", True),
    ("Solar supplied 999% of electricity [99].", False),
    ("", False),
]
print("# Offline guardrail probes\n")
print("These deliberately selected cases expose edge conditions. They do not estimate production accuracy. The follow-up assumes an existing energy discussion.\n")
print("| Stage | Example | Expected | Observed | Result |\n|---|---|---|---|---|")
failures = 0
for stage, cases in [("Input", inputs), ("Output", outputs)]:
    for text, expected in cases:
        observed = validate_input(text) is True if stage == "Input" else check_output_quality(text)["allowed"]
        label = ["Block","Allow"]
        failures += observed != expected
        print(f"| {stage} | {text or '(empty)'} | {label[expected]} | {label[observed]} | {'Pass' if observed == expected else 'Mismatch'} |")
print(f"\n{failures} mismatches in {len(inputs)+len(outputs)} probes.")
