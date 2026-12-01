"""Recount comparison outcomes and the bounds obtained by resolving uncertain positions."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CATEGORIES = ("indistinguishable", "one_closer", "depends", "not_ranked", "reference_dependent", "no_outcome")
LABELS = {"0", "j", "region", "indistinguishable", "reference-dependent", "not_ranked"}

def pair_outcome(labels):
    values = set(labels)
    if not values <= LABELS:
        raise ValueError(f"Unrecognised observational label {values - LABELS}")
    if not values:
        return "no_outcome"
    if "region" in values or {"0", "j"} <= values:
        return "depends"
    if {"0", "j"} & values:
        return "one_closer"
    if values == {"indistinguishable"}:
        return "indistinguishable"
    return "reference_dependent" if "reference-dependent" in values else "not_ranked"

def group_outcome(outcomes):
    assigned = set(outcomes) - {"no_outcome"}
    if not assigned:
        return "no_outcome"
    if "depends" in assigned:
        return "depends"
    if "one_closer" in assigned:
        return "one_closer"
    if assigned == {"indistinguishable"}:
        return "indistinguishable"
    return "reference_dependent" if "reference_dependent" in assigned else "not_ranked"

def pair_options(labels):
    """A position with an unresolved preference can keep its label or favour either arm."""
    fixed = {v for v in labels if v not in ("reference-dependent", "not_ranked")}
    unresolved = [v for v in labels if v in ("reference-dependent", "not_ranked")]
    options = {pair_outcome(labels)}
    if unresolved:
        options.update(pair_outcome(fixed | {arm}) for arm in ("0", "j"))
    if len(unresolved) > 1:
        options.add(pair_outcome(fixed | {"0", "j"}))
    return options

def count_patterns(patterns):
    counts = dict.fromkeys(CATEGORIES, 0)
    bounds = {name: [0, 0] for name in CATEGORIES}
    for record in patterns:
        pairs, frequency = record["pairs"], record["groups"]
        if not pairs or not isinstance(frequency, int) or frequency < 1:
            raise ValueError("Expected at least one pair and a positive group frequency.")
        counts[group_outcome(pair_outcome(labels) for labels in pairs)] += frequency
        attainable = {"no_outcome"}
        for labels in pairs:
            attainable = {group_outcome((left, right)) for left in attainable for right in pair_options(labels)}
        for name in attainable:
            bounds[name][0] += frequency if len(attainable) == 1 else 0
            bounds[name][1] += frequency
    return {"comparisons": sum(counts.values()), "outcomes": counts, "bounds": bounds}

def published_patterns():
    pairs = defaultdict(dict)
    with (DATA / "published_controls.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            group = (row["comparison"], row["control_group"])
            pairs[group].setdefault(row["arm"], [])
    with (DATA / "published_observations.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            labels = pairs[row["comparison"], row["control_group"]][row["arm"]]
            if row["label"]:
                labels.append(row["label"])
    return [{"pairs": list(arms.values()), "groups": 1} for arms in pairs.values()]

def verify():
    patterns = json.loads((DATA / "evidence_patterns.json").read_text())
    expected = json.loads((ROOT / "results/comparison_counts.json").read_text())
    if patterns.keys() != expected.keys():
        raise ValueError("The input and output scenarios differ.")
    computed = {name: count_patterns(rows) for name, rows in patterns.items()}
    for name, fields in expected.items():
        if any(computed[name][key] != value for key, value in fields.items()):
            raise ValueError(f"Comparison counts or attainable bounds differ for {name}.")
    if count_patterns(published_patterns()) != computed["published_controls"]:
        raise ValueError("Identified publication-only readings disagree with the aggregate.")
    return computed

