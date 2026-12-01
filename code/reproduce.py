"""Verify the search, outcome counts, agreement and retrospective choices. Optionally redraw the figures."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import agreement
import comparison_outcomes
import flow_counts
import manuscript_checks

def read(name):
    return json.loads((ROOT / name).read_text())

def check_retrospective_choices():
    cases = {x["case"]: x for x in read("data/checklist_cases.json")["cases"]}
    first_choices = read("data/checklist_choices.json")["cases"]
    if set(cases) != {x["case"] for x in first_choices}:
        raise ValueError("The retrospective case identifiers differ.")
    for row in first_choices:
        for source, indicator in (("cause", "same_cause"), ("observable_class", "same_observable_class"), ("factor_varied_alone", "same_factor")):
            equal = row["A"][source] == row["B"][source]
            if equal != cases[row["case"]]["agreement"][indicator]:
                raise ValueError(f"Choice mismatch for {row['case']}, {source}")
    return len(cases)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figures", action="store_true", help="Regenerate the four numbered figures and Box 1.")
    args = parser.parse_args()
    results = comparison_outcomes.verify()
    manuscript_checks.verify(results)
    score_count = agreement.verify()
    cases = check_retrospective_choices()
    flow = read("results/revision/flow_counts.json")
    flow_counts.main()
    if read("results/revision/flow_counts.json") != flow:
        raise ValueError("Selection flow differs from the archived counts.")
    summary = results["all"]
    print(f"{len(results)} scenarios verified. {summary['outcomes']['depends']} of {summary['comparisons']} groups reverse.")
    print(f"{score_count} agreement endpoints and {cases} retrospective cases verified.")
    if args.figures:
        for name in ("fig1_loop", "fig2_record", "fig3_contrast", "box1_flow", "fig4_outcomes"):
            subprocess.run([sys.executable, "-I", str(HERE / "figures" / (name + ".py"))], check=True)

if __name__ == "__main__":
    main()

