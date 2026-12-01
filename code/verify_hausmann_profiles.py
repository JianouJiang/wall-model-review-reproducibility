#!/usr/bin/env python3
"""Distance of the N = 1 and N = 2 wall conditions of Hausmann and van Wachem (periodic hill, Re_H = 10,595) from the
explicitly volume-filtered DNS, from the authors' public deposit (Zenodo record 16745456, CC BY 4.0).

Usage: python3 -I verify_hausmann_profiles.py SoftwareDataWallBoundary.zip
The deposit's README defines the files: filt = explicitly volume-filtered DNS, firstorder = eq. (3.8) with N = 1,
secondorder = eq. (3.8) with N = 2, secondordertangential = eq. (3.9); columns y, u, v; directories 140, 105 and 070
for sigma/H = 0.14, 0.105 and 0.07. Following the authors' PlotProfilesPeriodicHill.py, the filtered DNS is already
divided by the bulk velocity and the LES columns are divided by u_b = 1.0595. For each filter width and each of the nine
stations, the LES profile and the filtered DNS are compared on the LES points inside the common range of y (the
filtered DNS linearly interpolated): root of the mean squared difference and largest absolute difference, in units of
u_b, for each wall condition, and the same between N = 1 and N = 2. The measure is ours; the authors do not use it.
Output: results/revision/hausmann_profiles.json. Needs numpy.
"""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SHA = "80d48b5582b30144c4af4953f6a3bc6b19b5741803ef433bb4de902991c5b522"
UB = 1.0595
WIDTHS = {"140": 0.14, "105": 0.105, "070": 0.07}
STATIONS = ["005", "100", "200", "300", "400", "500", "600", "700", "800"]


def load(z, name):
    return np.loadtxt(io.BytesIO(z.read("PlottingData/PeriodicHill/" + name)))


def dist(y, a, yr, r):
    m = (y >= yr.min()) & (y <= yr.max())
    d = a[m] - np.interp(y[m], yr, r)
    return float(np.sqrt(np.mean(d ** 2))), float(np.max(np.abs(d))), int(m.sum())


def shares(y, a0, aj, yr, r):
    """Share of the common range of y in which each arm is closer to the filtered DNS, at the deposit's own precision
    (every value is a printed number with sixteen or more digits, so no line width enters); each LES point stands for
    the interval between the midpoints to its neighbours."""
    m = (y >= yr.min()) & (y <= yr.max())
    y, a0, aj = y[m], a0[m], aj[m]
    ref = np.interp(y, yr, r)
    d = np.abs(aj - ref) - np.abs(a0 - ref)
    edges = np.concatenate([[y[0]], 0.5 * (y[1:] + y[:-1]), [y[-1]]])
    w = np.diff(edges)
    total = float(w.sum())
    return dict(share_arm0=round(float(w[d > 0].sum() / total), 3), share_armj=round(float(w[d < 0].sum() / total), 3),
                whole_arm0=bool((d > 0).all()), whole_armj=bool((d < 0).all()))


def main():
    raw = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise SystemExit("archive differs from the deposited SoftwareDataWallBoundary.zip")
    z = zipfile.ZipFile(io.BytesIO(raw))
    out = {"source": "Hausmann and van Wachem, Zenodo record 16745456 (doi 10.5281/zenodo.16745456), CC BY 4.0",
           "archive_sha256": SHA, "bulk_velocity_used_for_LES_columns": UB, "units": "u_b", "by_filter_width": {}}
    for key, sig in WIDTHS.items():
        rows = []
        for st in STATIONS:
            f = load(z, f"{key}/filt_{st}.txt")
            n1 = load(z, f"{key}/firstorder_{st}.txt")
            n2 = load(z, f"{key}/secondorder_{st}.txt")
            r1 = dist(n1[:, 0], n1[:, 1] / UB, f[:, 0], f[:, 1])
            r2 = dist(n2[:, 0], n2[:, 1] / UB, f[:, 0], f[:, 1])
            same_y = np.allclose(n1[:, 0], n2[:, 0])
            d12 = n2[:, 1] / UB - np.interp(n2[:, 0], n1[:, 0], n1[:, 1] / UB)
            n3 = load(z, f"{key}/secondordertangential_{st}.txt")
            local = {}
            for col, q in ((1, "u"), (2, "v")):
                local[q] = {"arm1_N2": shares(n1[:, 0], n1[:, col] / UB, np.interp(n1[:, 0], n2[:, 0], n2[:, col] / UB), f[:, 0], f[:, col]),
                            "arm2_N2_tangential": shares(n1[:, 0], n1[:, col] / UB, np.interp(n1[:, 0], n3[:, 0], n3[:, col] / UB), f[:, 0], f[:, col])}
            rows.append(dict(local_closeness_arm0_is_N1=local, station_x_over_H=int(st) / 100, rms_N1=round(r1[0], 4), max_N1=round(r1[1], 4),
                             rms_N2=round(r2[0], 4), max_N2=round(r2[1], 4), points=r1[2],
                             rms_N2_minus_N1=round(float(np.sqrt(np.mean(d12 ** 2))), 4),
                             max_N2_minus_N1=round(float(np.max(np.abs(d12))), 4), same_les_points=bool(same_y),
                             wall_value_filtered_dns=round(float(f[0, 1]), 4),
                             wall_value_N1=round(float(n1[0, 1] / UB), 4), wall_value_N2=round(float(n2[0, 1] / UB), 4)))
        mean = lambda k: round(float(np.mean([r[k] for r in rows])), 4)
        out["by_filter_width"][key] = dict(sigma_over_H=sig, stations=rows,
                                           mean_over_stations=dict(rms_N1=mean("rms_N1"), rms_N2=mean("rms_N2"),
                                                                   rms_N2_minus_N1=mean("rms_N2_minus_N1")),
                                           stations_where_N2_closer=sum(r["rms_N2"] < r["rms_N1"] for r in rows))
    (ROOT / "results/revision/hausmann_profiles.json").write_text(json.dumps(out, indent=1) + "\n")
    for k, v in out["by_filter_width"].items():
        print(k, v["mean_over_stations"], "N2 closer at", v["stations_where_N2_closer"], "of 9")


if __name__ == "__main__":
    main()
