"""Compare the public calculations to the numbers actually printed in the tables."""
import csv
import json
import re
from collections import Counter
from pathlib import Path

from comparison_outcomes import CATEGORIES

ROOT = Path(__file__).resolve().parents[1]

def displayed_ranges(line):
    data = line.split("&")[1:]
    result = []
    for cell in data:
        clean = re.sub(r"\$\^\{b\}\$", "", cell).strip().rstrip("\\").strip()
        match = re.fullmatch(r"(\d+)(?:--(\d+))?", clean)
        if not match:
            raise ValueError(f"Unexpected table value {cell}")
        result.append((int(match[1]), int(match[2] or match[1])))
    return result

def verify(results):
    tex = (ROOT / "manuscript/counts_table.tex").read_text().splitlines()
    rows = {"All included groups": "all", "Six controls documented": "documented", "Stricter control screen": "stricter",
            "Within the main flow scope": "primary_scope", "Studies of compressible flow": "compressible",
            "Published control information alone": "published_controls", "Published views of significance": "published_significance",
            "Including communicated views": "all_significance", "Smaller profile symbol": "smaller_symbol",
            "Fitted coefficient errors": "fitted_named", "Friction at simulated coefficients": "coordinate_and_sweep"}
    for label, scenario in rows.items():
        line, = [line for line in tex if line.startswith(label + " &")]
        for category, (lo, hi) in zip(CATEGORIES, displayed_ranges(line)):
            if not lo <= results[scenario]["outcomes"][category] <= hi:
                raise ValueError(f"{scenario} falls outside the printed count for {category}.")
    uncertain, = [line for line in tex if line.startswith("Allow for unresolved rankings &")]
    if displayed_ranges(uncertain) != [tuple(results["all"]["bounds"][c]) for c in CATEGORIES]:
        raise ValueError("Attainable bounds disagree with the printed table.")
    length_rows = [line for line in tex if line.startswith("One interval ")]
    if len(length_rows) != 3:
        raise ValueError("Expected three profile-length thresholds.")
    for cutoff, line in zip(("0.05", "0.10", "0.20"), length_rows):
        values = [results["length_" + cutoff + "_" + bound]["outcomes"] for bound in ("certain", "possible")]
        if displayed_ranges(line) != [(min(v[c] for v in values), max(v[c] for v in values)) for c in CATEGORIES]:
            raise ValueError(f"Printed profile-length bounds differ at {cutoff}.")
    source = (ROOT / "manuscript/synthesis_numbers.tex").read_text()
    macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(\d+)\}", source))
    forcing = json.loads((ROOT / "results/channel_forcing.json").read_text())
    with (ROOT / "data/published_channel_observations.csv").open(newline="") as f:
        observations = list(csv.DictReader(f))
    counts = Counter(o["drive"] for o in observations if o["family"] in {"mean_stress_quantity", "mean_friction_quantity"})
    if dict(counts) != forcing["publication_only"]["reported"]["by_drive"]:
        raise ValueError("Mean-shear observations disagree with the published-drive table.")
    for basis, rows_by_source in forcing.items():
        confirmed = basis == "author_informed"
        levels = (("reported", "MeanExamined", "ConfirmedFlow" if confirmed else "MeanFlow"),
                  ("including_friction_inferred_from_profile_coordinates", "CoordinateMeans", "ConfirmedCoordinateFlow" if confirmed else "CoordinateFlow"),
                  ("including_coordinate_baselines_and_simulated_sweeps", "CoordinateSweepMeans", "ConfirmedSweepFlow" if confirmed else "SweepFlow"))
        for level, total_macro, rate_macro in levels:
            record = rows_by_source[level]
            if sum(record["by_drive"].values()) != record["total"] or record["total"] != int(macros[total_macro]):
                raise ValueError(f"Channel denominator differs for {level}.")
            if record["by_drive"]["constant_flow_rate"] != int(macros[rate_macro]):
                raise ValueError(f"Constant-flow-rate count differs for {level}.")

