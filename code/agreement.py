"""Agreement between two readings, with the report as the resampling unit."""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads((ROOT / path).read_text())

def kappa(matrices):
    matrices = np.asarray(matrices, dtype=float)
    size = matrices.sum(axis=(-2, -1))
    matches = matrices.trace(axis1=-2, axis2=-1)
    chance = (matrices.sum(axis=-1) * matrices.sum(axis=-2)).sum(axis=-1)
    denominator = size ** 2 - chance
    return np.divide(size * matches - chance, denominator, out=np.full_like(size, np.nan), where=denominator != 0)

def interval(values):
    return np.quantile(values[np.isfinite(values)], [.025, .975])

def verify():
    inputs = read("data/agreement_clusters.json")
    controls = read("results/revision/control_agreement.json")["all_drawn_reports"]["statistics"]["group_per_comparison"]
    outcomes = read("results/revision/outcome_agreement_v5.json")
    summaries = {"comparison_controls": controls, "comparison_outcome": outcomes["samples"]["all"]["outcome"],
                 "observation_outcome": outcomes["observation_agreement"]["populations"]["either_labelled"]}
    for name, record in inputs.items():
        clusters = record["clusters"]
        classes = sorted({value for cluster in clusters for a, b, n in cluster for value in (a, b)})
        matrices = np.zeros((len(clusters), len(classes), len(classes)), dtype=int)
        for i, cluster in enumerate(clusters):
            for a, b, frequency in cluster:
                matrices[i, classes.index(a), classes.index(b)] += frequency
        total = matrices.sum(axis=0)
        summary = summaries[name]
        np.testing.assert_equal(total.sum(), summary["n"])
        np.testing.assert_equal(total.trace(), summary.get("matches", summary.get("agree")))
        np.testing.assert_allclose(kappa(total), summary["kappa"], atol=0.00005)
        rng = np.random.default_rng(record["seed"])
        n = len(clusters)
        if name == "comparison_controls":
            # The component, factor and pair-condition draws precede the comparison draw.
            for _ in range(3):
                rng.choice(n, size=(10000, n))
            sampled = matrices[rng.choice(n, size=(10000, n))].sum(axis=1)
            np.testing.assert_allclose(interval(kappa(sampled)), summary["kappa_bootstrap_95"], atol=0.00005)
        else:
            weights = rng.multinomial(n, np.full(n, 1 / n), size=10000)
            sampled = np.einsum("rs,sij->rij", weights, matrices)
            np.testing.assert_allclose(interval(kappa(sampled)), summary["interval"], atol=1e-10)
    binary = read("data/revision/agreement_v2.json")
    work = {row["study_id"]: row for row in binary["per_work"]}
    for group, label, preceding in (("fresh_random_sample", "broad", 1), ("constitutive_pool", "constitutive", 0),
                                    ("transfer_pool", "has_transfer", 4)):
        ids = binary["sample"][group]
        stats = binary["statistics"][group][label]
        labels = np.array([[int(work[s][field][label]) for field in ("first", "second")] for s in ids])
        cells = np.zeros((len(ids), 2, 2), dtype=int)
        cells[np.arange(len(ids)), labels[:, 0], labels[:, 1]] = 1
        total = cells.sum(axis=0)
        np.testing.assert_equal(total.tolist(), [[stats["neither"], stats["second_only"]], [stats["first_only"], stats["both"]]])
        np.testing.assert_allclose(kappa(total), stats["kappa"], atol=1e-10)
        rng = np.random.default_rng(binary["seed"])
        prior_n = len(binary["sample"]["constitutive_pool"]) if group == "transfer_pool" else len(ids)
        for _ in range(preceding):
            rng.integers(prior_n, size=(10000, prior_n))
        draws = rng.integers(len(ids), size=(10000, len(ids)))
        np.testing.assert_allclose(interval(kappa(cells[draws].sum(axis=1))), stats["kappa_bootstrap_95"], atol=1e-10)
    return len(summaries) + 3

