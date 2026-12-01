"""Read horizontal distances in Zhou et al., JFM, doi:10.1017/jfm.2024.1127, Fig. 37.

Run with a local public article PDF and an output path. The arXiv v1 equivalent
is Fig. 34. Requires PyMuPDF and NumPy only for re-extraction of the vectors.
Station numbers follow the paths from left to right in each panel.
"""
import argparse
import hashlib
import json
from pathlib import Path

import fitz
import numpy as np


EDITIONS = {
    'journal': (38, [4, 81, 158, 233], [72, 149, 224, 299], 'Fig. 37'),
    'arxiv_v1': (33, [6, 96, 186, 273], [74, 164, 252, 339], 'Fig. 34'),
}
COLOURS = [(0, 0, 0), (.82, 0, 0), (0, .67, .33), (.18, .18, 1)]
QUANTITIES = ['mean streamwise velocity', 'mean vertical velocity',
              'primary Reynolds shear stress', 'turbulent kinetic energy']


def knots(v, f, target):
    """Interior intersections of a piecewise linear function with a horizontal line."""
    f = f - target
    i = np.where(f[:-1] * f[1:] < 0)[0]
    return v[i] + (v[i+1] - v[i]) * (-f[i]) / (f[i+1] - f[i])


def profile(path, origin, scale):
    items = path['items']
    assert all(line[0] == 'l' for line in items)
    assert all(a[2] == b[1] for a, b in zip(items, items[1:]))
    points = [line[1] for line in items] + [items[-1][2]]
    h = (origin - np.array([pt.y for pt in points])) / scale
    x = np.array([pt.x for pt in points])
    if h[0] > h[-1]:
        h, x = h[::-1], x[::-1]
    assert np.all(np.diff(h) > 0)
    return h, x


def read_station(fel, ww, reference, stroke):
    curves = [fel, ww, reference]
    lo = max(h[0] for h, x in curves)
    hi = min(h[-1] for h, x in curves)
    assert hi > lo
    v = np.unique([lo, hi, *[h for hs, _ in curves for h in hs if lo < h < hi]])

    def offsets(h):
        x, y, z = [np.interp(h, heights, positions) for heights, positions in curves]
        return x - z, y - z

    a, b = offsets(v)
    # Split at the cusps of both absolute values before finding threshold crossings.
    v = np.unique(np.r_[v, knots(v, a, 0), knots(v, b, 0)])
    a, b = offsets(v)
    margin = abs(a) - abs(b)
    v = np.unique(np.r_[v, knots(v, margin, -stroke), knots(v, margin, stroke)])
    a, b = offsets((v[1:] + v[:-1]) / 2)
    margin = abs(a) - abs(b)
    signed = np.where(margin < -stroke, -1, np.where(margin > stroke, 1, 0))
    ends = np.r_[0, np.where(signed[:-1] != signed[1:])[0]+1, len(signed)]
    stretches = {'0': [], 'j': []}
    for i, j in zip(ends[:-1], ends[1:]):
        if signed[i]:
            stretches['0' if signed[i] < 0 else 'j'].append([round(v[i], 8), round(v[j], 8)])
    return [round(lo, 8), round(hi, 8)], stretches, offsets


def extract(pdf, edition):
    page, starts, ticks, figure = EDITIONS[edition]
    with fitz.open(pdf) as document:
        paths = document[page].get_drawings()
        caption = document[page].get_text()
    assert 'WRLES' in caption and 'FEL' in caption and 'WW' in caption
    panels = []
    for number, (start, tick) in enumerate(zip(starts, ticks)):
        # The long ticks on the left hand axis are y/h = 0, 1, 2, 3.
        origin = paths[tick]['items'][0][1].y
        scale = (origin - paths[tick+6]['items'][0][1].y) / 3
        assert abs((origin - paths[tick+2]['items'][0][1].y)/scale - 1) < .001
        width = paths[start]['width']
        groups = {colour: [] for colour in COLOURS}
        for path in paths[start:start+48]:
            if path['width'] == width and len(path['items']) > 9:
                colour = tuple(round(c, 2) for c in path['color'])
                groups[colour].append(profile(path, origin, scale))
        assert all(len(v) == 9 for v in groups.values())
        unfiltered, fel, ww, filtered = groups.values()
        refs, probes = [], {}
        for name, curves in [('WRLES', unfiltered), ('filtered WRLES', filtered)]:
            support, stretches = {}, {'0': {}, 'j': {}}
            for i, triple in enumerate(zip(fel, ww, curves), 1):
                limits, ranges, offsets = read_station(*triple, width)
                station = str(i)
                support[station] = limits
                for arm in stretches:
                    stretches[arm][station] = ranges[arm]
                if i == 2 and number in (0, 2):
                    heights = [.80, 1.15] if number == 0 else [.63, .88]
                    assert limits[0] < min(heights) < max(heights) < limits[1]
                    a, b = offsets(heights)
                    probes[name] = dict(zip(map(str, heights), np.round(abs(a)-abs(b), 4)))
            refs.append(dict(name=name, ranking_support=support, stretches=stretches))
        panels.append(dict(panel='abcd'[number], quantity=QUANTITIES[number], threshold_pdf_points=round(width, 6),
                           by_reference=refs, station_two_margin_pdf_points=probes))
    return dict(doi='10.1017/jfm.2024.1127', edition=edition, figure=figure, page=page+1,
                pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(), comparison='P25-K03', arm=1,
                condition='c9', runs='FEL (arm 0), WW–DSM (arm 1), unit-slope periodic hill, Re_h = 10595, 148 × 16 × 31 mesh.',
                axis='y/h, linear. Stations numbered left to right; margin is the horizontal distance of FEL minus that of WW–DSM from the same reference, in PDF points. Both references are drawn without bars.',
                panels=panels)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('edition', choices=EDITIONS)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(extract(args.pdf, args.edition), indent=1, ensure_ascii=False)+'\n')
