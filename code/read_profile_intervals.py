"""Read uninterrupted advantages from Fowler (JFM 974, A51), Krank (arXiv:1705.08813v2) and Zhou (JFM 1002, A3), with optional Krank and Wall step and periodic-hill figures and Boxho periodic-hill figures.

Supply the three source PDFs in that order. Only reduced interval measurements are
written. The optional source-extraction environment requires PyMuPDF and NumPy.
"""
import argparse
import hashlib
import json
from pathlib import Path

import fitz
import numpy as np

from read_zhou_profiles import profile, read_station


FOWLER = {
    # PDF page, DNS path in each panel, and x coordinates at the frame boundaries.
    7: (18, [19, 42, 65, 88, 111, 134]),
    23: (31, [19, 43, 67, 91, 115, 139]),
    19: (27, [25, 52, 73, 94, 115]),
    25: (32, [114, 142, 164, 186, 208]),
}
PERIOD_LIMITS = [(0, x) for x in (18, 6, 3, 1.8, .9, .45)]
RAMP_LIMITS = [(-.5, x) for x in (3, 5, 5, 12, 12)]
ROWS = {7: [6, 7, 7, 7, 8, 8], 23: [30, 31, 32, 32, 33, 33],
        19: [5, 5, 5, 5, 6], 25: [9, 9, 9, 9, 10]}


def vertices(drawings, indices, frame, limits):
    """Join only touching path fragments; preserve the order of vertical edges."""
    pieces = []
    for k in indices:
        items = drawings[k]['items']
        assert all(i[0] == 'l' for i in items)
        assert all(a[2] == b[1] for a, b in zip(items, items[1:]))
        piece = [i[1] for i in items] + [items[-1][2]]
        if piece[-1].x < piece[0].x:
            piece.reverse()
        pieces.append(piece)
    pieces.sort(key=lambda p: p[0].x)
    assert all(a[-1] == b[0] for a, b in zip(pieces, pieces[1:]))
    points = [pt for piece in pieces for pt in piece[:-1]] + [pieces[-1][-1]]
    x, y = np.array([(p.x, p.y) for p in points]).T
    assert np.all(np.diff(x) >= 0)
    x = limits[0] + (x-frame.x0) * ((limits[1]-limits[0])/frame.width)
    return x, y


def measure(curves, width, limits):
    """Use the two centre-line ordinates at a repeated abscissa as endpoint readings."""
    readings = {}
    for side in ('first', 'last'):
        prepared = []
        for x, y in curves:
            keep = np.r_[True, np.diff(x) > 0] if side == 'first' else np.r_[np.diff(x) > 0, True]
            x, y = x[keep], y[keep]
            lo, hi = max(x[0], limits[0]), min(x[-1], limits[1])
            inner = (x > lo) & (x < hi)
            prepared.append((np.r_[lo,x[inner],hi], np.r_[np.interp(lo,x,y),y[inner],np.interp(hi,x,y)]))
        domain, stretches, _ = read_station(*prepared, width)
        readings[side] = stretches
    return domain, readings


def read_fowler(pdf):
    observations = {}
    with fitz.open(pdf) as document:
        for fig, (page, starts) in FOWLER.items():
            p = document[page-1]
            assert f'Figure {fig}.' in p.get_text()
            ds = p.get_drawings()
            periodic = fig in (7, 23)
            reference = ('Weng et al. (2016) DNS' if periodic else
                         'Plotted ramp DNS, attributed to Jung & Kim (2017) in section 4 and Weng et al. (2016) in the captions of Figs. 19 and 25')
            for i, ref in enumerate(starts):
                frame = next(d['rect'] for d in reversed(ds[:ref])
                             if d['items'][0][0]=='re' and d['rect'].width > 60)
                limits = (PERIOD_LIMITS if periodic else RAMP_LIMITS)[i]
                # The printed ordinate bounds are +/-8 in units of 10^-4, or
                # 0 to 2.5 / 0.5 to 1.5 for the accelerating channels.
                ordinate_range = 16 if periodic else 2.5 if i<2 else 1
                mts = ref+1
                eq = ref+3 if fig==25 else ref+2
                pairs = [(1, eq, 'EQWM')]
                if fig in (23,25):
                    pairs.append((2, ref+2 if fig==25 else ref+3, 'EQMTS'))
                assert ds[mts]['dashes']=='[] 0' and ds[mts]['color']==(0.,0.,0.)
                assert ds[eq]['color'][0] > .45 and ds[eq]['color'][0] < .55
                assert ds[ref]['dashes'] != '[] 0' and ds[ref]['color']==(0.,0.,0.)
                for arm, other, name in pairs:
                    if name=='EQMTS':
                        assert ds[other]['color']==(0.,0.,0.) and ds[other]['dashes']!=ds[ref]['dashes']
                    widths = [ds[k]['width'] for k in (mts,other)]
                    assert abs(widths[0]-widths[1]) < .001
                    curves = [vertices(ds,[k],frame,limits) for k in (mts,other,ref)]
                    support, endpoints = measure(curves,max(widths),limits)
                    cid = 'N357-K01' if periodic else 'N357-K02'
                    key = f'{cid}/r{ROWS[fig][i]}/a{arm}@c{i+1}'
                    parameter = (.001,.003,.006,.01,.02,.04)[i] if periodic else (.1,1,3,5,10)[i]
                    observations[key] = dict(figure=fig, panel='abcdef'[i], page=page,
                        treatments=['MTS',name], reference=reference,
                        observable='periodic streamwise wall stress' if periodic else 'skin-friction coefficient',
                        condition=('forcing angular frequency in wall units' if periodic else 'acceleration ramp time T*')+f' = {parameter:g}',
                        axis='time in forcing wall units' if periodic else 't*',
                        path_indices=[mts,other,ref], frame_x=[frame.x0,frame.x1], axis_limits=limits,
                        stroke_pt=round(max(widths),6),
                        ordinate=('periodic wall stress / U_cl^2 in units of 10^-4' if periodic else 'C_f / C_f,i'),
                        stroke_ordinate=round(max(widths)*ordinate_range/frame.height,7),
                        reference_supported_interval=support, endpoint_readings=endpoints)
    return observations


def read_krank(pdf):
    with fitz.open(pdf) as document:
        assert '1705.08813v2' in document[0].get_text()
        page = document[24]
        assert 'shallower pressure' in page.get_text()
        ds = page.get_drawings()
    observations = {}
    pressure_walls = []
    for wall, quantity, box, green, cyan, dns in [
            ('lower', 'skin-friction', 3, 51, 57, 36),
            ('lower', 'pressure', 60, 128, 140, 107),
            ('upper', 'pressure', 60, 125, 137, 95)]:
        paths = [list(range(k,k+n)) for k,n in ((green,3),(cyan,3),(dns,12))]
        assert ds[green]['color']==(0.,.5,0.) and ds[cyan]['color']==(0.,.75,.75)
        assert ds[dns]['color']==(0.,0.,0.) and ds[dns]['dashes']!='[] 0'
        assert ds[cyan]['width']==ds[green]['width']
        frame = ds[box]['rect']
        width = ds[green]['width']
        curves = [vertices(ds,idx,frame,(0,9)) for idx in paths]
        support, endpoints = measure(curves,width,(0,9))
        pressure = quantity == 'pressure'
        record = dict(figure=14, panel='right' if pressure else 'left',
            page=25, treatments=['ph10595_stretch2','ph10595_stretch2_NWM'], reference='KKW DNS',
            observable='pressure coefficient on both walls' if pressure else 'lower-wall skin-friction coefficient',
            condition='periodic hill, Re_H = 10595, stretch2 mesh 32 x 16 x 16, k = 4',
            axis='x1/H', frame_x=[frame.x0,frame.x1], axis_limits=[0,9])
        branch = dict(path_indices=paths, stroke_pt=round(width,6),
            stroke_ordinate=round(width*(1.4 if pressure else .05)/frame.height,7),
            reference_supported_interval=support, endpoint_readings=endpoints)
        if pressure:
            pressure_walls.append(dict(wall=wall, source_row='r2' if wall=='lower' else 'r3', **branch))
            key = 'N025-K01/r2/a1@c1'
            observations[key] = dict(record, length_observation=key, stations=pressure_walls)
        else:
            observations['N025-K01/r1/a1@c1'] = dict(record, **branch)
    return observations


def read_krank_wall(pdf):
    """Read Fig. 10 at the reference symbols on each wall, in their native drawing order."""
    with fitz.open(pdf) as document:
        assert '1505.05786v1' in document[0].get_text()
        page = document[15]
        assert 'curves correspond to the top wall' in page.get_text()
        drawings = page.get_drawings()
    frame = drawings[154]['rect']
    # Every black disk has four cubic arcs. Its top and right extrema give the
    # centre without including the thickness of a stroke. A restart in x marks
    # the second traversal of the hill. The caption assigns the shallow series.
    dots = []
    for idx in range(158, 295):
        d = drawings[idx]
        assert d['fill'] == (0., 0., 0.) and [item[0] for item in d['items']] == ['c'] * 4
        arc = d['items'][0]
        dots.append((arc[-1].x, arc[1].y))
    dots = np.array(dots)
    restart, = np.flatnonzero(np.diff(dots[:, 0]) < 0) + 1
    upper, lower = np.split(dots, [restart])
    assert np.ptp(upper[:, 1]) < np.ptp(lower[:, 1])
    key = 'N611-K01/r4/a1@c1'
    stations = []
    for wall, row, markers, start, red, green in (
            ('lower', 'r4', lower, 158 + int(restart), 300, 296),
            ('upper', 'r5', upper, 158, 299, 295)):
        assert drawings[red]['color'] == (1., 0., 0.) and drawings[green]['color'][1] > .89
        stroke = drawings[red]['width']
        assert stroke == drawings[green]['width']
        x = (markers[:, 0] - frame.x0) * 9 / frame.width
        assert np.all(np.diff(x) >= 0)
        values = []
        for path in (red, green):
            knots, y = vertices(drawings, [path], frame, (0, 9))
            assert np.all(np.diff(knots) > 0) and knots[0] <= x[0] < x[-1] <= knots[-1]
            values.append(np.interp(x, knots, y))
        advantage = np.abs(values[1] - markers[:, 1]) - np.abs(values[0] - markers[:, 1])
        positions, first = np.unique(x, return_index=True)
        edges = np.r_[positions[0], (positions[1:] + positions[:-1]) / 2, positions[-1]]
        stretches = {}
        for arm, wins in [('0', advantage > stroke), ('j', advantage < -stroke)]:
            # A few lower-wall symbols share a printed abscissa. All agree on direction.
            assert np.array_equal(wins, wins[first][np.searchsorted(positions, x)])
            changes = np.diff(np.r_[False, wins[first], False].astype(int))
            stretches[arm] = [[edges[a], edges[b]] for a, b in
                              zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1))]
        stations.append(dict(wall=wall, source_row=row, treatment_paths=[red, green],
            reference_marker_paths=[start, start + len(x) - 1], stroke_pt=round(stroke, 6),
            reference_supported_interval=[x[0], x[-1]], endpoint_readings=dict(first=stretches, last=stretches),
            reference_stations=x.tolist(), enriched_advantage_pt=advantage.tolist()))
    return {key:dict(figure=10, panel='right', page=16, treatments=['PhF', 'PhFNWM'],
        reference='Highly resolved LES of Fröhlich et al., black symbols on each wall',
        observable='pressure coefficient on both walls', condition='periodic hill, Re_H = 10595, fine mesh 96 x 48 x 48',
        axis='x1/H', frame_x=[frame.x0, frame.x1], axis_limits=[0, 9], length_observation=key, stations=stations,
        measurement='At each station subtract the absolute PhF error from the absolute PhFNWM error in PDF points. '
                    'The midpoint to the neighbouring station on the same wall bounds each interval. '
                    'The first and last reference stations bound each wall. Both endpoint readings agree.')}


def read_hill_energy(pdf):
    """Fig. 11: measure horizontal prediction errors at common wall-normal heights."""
    with fitz.open(pdf) as document:
        page = document[16]
        assert '1505.05786v1' in document[0].get_text() and '10k/u' in page.get_text()
        ds = page.get_drawings()
    zero, three = [ds[k]['rect'].y0 for k in (1596, 1608)]
    scale = (zero - three) / 3
    assert abs((zero - ds[1600]['rect'].y0) / scale - 1) < .001
    dots = []
    for path in ds[1630:2060]:
        assert path['fill'] == (0., 0., 0.) and [i[0] for i in path['items']] == ['c'] * 4
        arc = path['items'][0]
        dots.append(((zero - arc[1].y) / scale, arc[-1].x))
    dots = np.asarray(dots)
    # Each sequence starts near the hill surface and ends at the upper wall.
    cuts = np.flatnonzero(np.diff(dots[:, 0]) < 0) + 1
    series = np.split(dots, cuts)
    locations = (.05, .5, 1, 2, 3, 4, 5, 6, 7, 8)
    assert len(series) == len(locations)
    stations = []
    start = 1630
    for i, markers in enumerate(series):
        red, green = 2080 + i, 2060 + i
        assert ds[red]['color'] == (1., 0., 0.) and ds[green]['color'] == ds[2105]['color']
        stroke = ds[red]['width']
        assert stroke == ds[green]['width'] and stroke > 0
        arms = [profile(ds[k], zero, scale) for k in (red, green)]
        h, ref = markers.T
        keep = (h >= max(x[0] for x, _ in arms)) & (h <= min(x[-1] for x, _ in arms))
        h, ref = h[keep], ref[keep]
        assert np.all(np.diff(h) > 0) and len(h) > 1
        errors = [abs(np.interp(h, x, y) - ref) for x, y in arms]
        advantage = errors[1] - errors[0]
        edges = np.r_[h[0], (h[:-1] + h[1:]) / 2, h[-1]]
        intervals = {}
        for arm, wins in [('0', advantage > stroke), ('j', advantage < -stroke)]:
            changes = np.diff(np.r_[False, wins, False].astype(int))
            intervals[arm] = [[edges[a], edges[b]] for a, b in
                              zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1))]
        stations.append(dict(x1_over_H=locations[i], treatment_paths=[red, green],
            reference_marker_paths=[start, start + len(markers) - 1], common_symbols=len(h),
            stroke_pt=round(stroke, 6), reference_supported_interval=[h[0], h[-1]],
            endpoint_readings=dict(first=intervals, last=intervals)))
        start += len(markers)
    return {'N611-K01/r9/a1@c1': dict(figure=11, panel='fourth', page=17,
        treatments=['PhF', 'PhFNWM'], reference='Fröhlich et al. highly resolved LES, black symbols',
        observable='turbulent kinetic energy', condition='periodic hill, Re_H = 10595, fine mesh 96 x 48 x 48',
        axis='x2/H', tick_y_0_and_3=[zero, three], stations=stations,
        supersedes_unmeasured='N611-K01/r9/1',
        measurement='At a reference height common to both predictions, compare horizontal absolute errors '
                    'at one treatment stroke. Use midpoints between adjacent reference heights within each '
                    'station, bounded by the first and last common symbols.')}


def step_station(drawings, marker_range, paths, axis, tick_zero, units_per_point):
    """Measure one reference at one station in the printed coordinate system."""
    start, stop = marker_range
    symbols = drawings[start:stop]
    assert all(p['fill'] == (0., 0., 0.) or p['color'] == (0., 0., 0.) for p in symbols)
    markers = np.array([[(p['rect'].x0+p['rect'].x1)/2, (p['rect'].y0+p['rect'].y1)/2] for p in symbols])
    assert drawings[paths[0]]['color'] == (0., 0., 1.) and drawings[paths[1]]['color'][1] > .89
    stroke = drawings[paths[0]]['width']
    assert abs(stroke-.60) < 1e-5 and stroke == drawings[paths[1]]['width']
    curves = []
    for idx in paths:
        items = drawings[idx]['items']
        vertices = [items[0][1], *[item[-1] for item in items]]
        points = np.array([[v.x, v.y] for v in vertices])
        curves.append(points[np.argsort(points[:,axis], kind='stable')])
    markers = markers[np.argsort(markers[:,axis], kind='stable')]
    inside = (markers[:,axis] >= max(t[0,axis] for t in curves)) & (markers[:,axis] <= min(t[-1,axis] for t in curves))
    x, ref = markers[inside,axis], markers[inside,1-axis]
    assert len(x) >= 2 and np.all(np.diff(x) >= 0)
    errors = [np.abs(np.interp(x, path[:,axis], path[:,1-axis]) - ref) for path in curves]
    advantage = errors[1] - errors[0]
    # Replicate symbols at one abscissa must agree on the resolved direction.
    direction = np.where(advantage>stroke,1,np.where(advantage< -stroke,-1,0))
    assert np.all(np.diff(direction)[np.diff(x)==0] == 0)
    edges = (np.r_[x[0], (x[:-1]+x[1:])/2, x[-1]] - tick_zero) * units_per_point
    intervals = {}
    for arm, win in (('0', advantage > stroke), ('j', advantage < -stroke)):
        transitions = np.diff(np.r_[False, win, False].astype(int))
        intervals[arm] = sorted(sorted((edges[a],edges[b])) for a,b in
                                zip(np.flatnonzero(transitions==1),np.flatnonzero(transitions==-1)))
    return dict(treatment_paths=paths, reference_marker_paths=[int(start),int(stop)-1],
                stroke_pt=round(stroke,6), common_symbols=len(x),
                reference_supported_interval=sorted((edges[0],edges[-1])),
                endpoint_readings=dict(first=intervals,last=intervals))


def read_step(pdf):
    """Krank & Wall, Figs. 14 and 15. Each reference has its own denominator."""
    with fitz.open(pdf) as document:
        assert '1505.05786v1' in document[0].get_text()
        assert 'BFS LMK DNS' in document[19].get_text() and 'BFS J&D EXP' in document[20].get_text()
        friction, stresses = (document[i].get_drawings() for i in (19,20))
    condition = 'backward-facing step, Re_h = 5000, four elements per step height'
    base = dict(treatments=['BFS WM3','BFS NWM'], condition=condition)
    x0,x25 = (friction[i]['rect'].x0 for i in (9,19))
    references = {}
    for name, markers in [('Jovic and Driver experiment',(39,57)),('Le et al. DNS',(57,96))]:
        references[name] = [step_station(friction, markers, [297,96], 0, x0, 25/(x25-x0))]
    result = {'N611-K03/r2/a1@c1': dict(base,figure=14,panel='left',page=20,axis='x1/h',observable='skin friction',
              reference='Jovic and Driver experiment and Le et al. DNS, assessed on separate supports',
              reference_stations=references,supersedes_unmeasured='N611-K03/r2/1')}
    panels = [
        ('r5','second','rms streamwise velocity',599,584,[925,956,995,1034,1073,1112],[699,730,769,808,847,886]),
        ('r6','third','rms wall-normal velocity',1186,1171,[1512,1543,1582,1621,1660,1699],[1286,1317,1356,1395,1434,1473]),
        ('r7','fourth','Reynolds shear stress',1773,1758,[2099,2130,2169,2208,2247,2286],[1873,1904,1943,1982,2021,2060])]
    for row,panel,quantity,start,tick,blue,green in panels:
        zero,one = (stresses[i]['rect'].y0 for i in (tick,tick+2))
        ys = np.array([r['rect'].y0 for r in stresses[start:start+100]])
        splits = np.r_[start, start+np.flatnonzero(np.diff(ys)>1)+1, start+100]
        assert list(np.diff(splits)) == [16,16,17,17,17,17]
        stations = [step_station(stresses,(a,b),[blue[i],green[i]],1,zero,1/(one-zero))
                    for i,(a,b) in enumerate(zip(splits,splits[1:]))]
        result[f'N611-K03/{row}/a1@c1'] = dict(base,figure=15,panel=panel,page=21,axis='x2/h',observable=quantity,
            reference='Jovic and Driver experiment',stations=stations,supersedes_unmeasured=f'N611-K03/{row}/1')
    return result



def read_boxho(pdf, edition='journal'):
    """Fig. 6a,b: a single streamwise shear comparison on two distinct walls."""
    # For each wall: x/h = 0 and 9 grid lines, learned, Reichardt and reference paths.
    pages = {'journal': (17, [(24, 52, 133, 129, 128), (241, 268, 372, 368, 367)]),
             'repository': (18, [(2, 20, 147, 39, 38), (487, 505, 616, 528, 527)])}
    index, panels = pages[edition]
    with fitz.open(pdf) as doc:
        page = doc[index]
        assert 'Argo-DG' in page.get_text() and 'green diamonds' in page.get_text()
        ds = page.get_drawings()
    stations = []
    for wall, row, panel, limits, paths in zip(('lower', 'upper'), ('r1', 'r2'), 'ab',
            [(-.005, .03), (.005, .0095)], panels):
        left, right, green, cyan, black = paths
        ticks = [ds[k]['rect'] for k in (left, right)]
        frame = fitz.Rect(ticks[0].x0, ticks[0].y0, ticks[1].x0, ticks[0].y1)
        indices = [green, cyan, black]
        assert all(abs(a-b) < .003 for a, b in zip(ds[green]['color'], (0, .5, 0)))
        assert all(abs(a-b) < .003 for a, b in zip(ds[cyan]['color'], (0, .75, .75)))
        assert ds[black]['color'] == (0., 0., 0.) and ds[green]['width'] == ds[cyan]['width']
        width = ds[green]['width']
        curves = [vertices(ds, [k], frame, (0, 9)) for k in indices]
        support, endpoints = measure(curves, width, (0, 9))
        stations.append(dict(wall=wall, source_row=row, panel=panel, path_indices=indices,
            x_ticks_0_and_9=[frame.x0, frame.x1], y_ticks_min_and_max=[frame.y1, frame.y0],
            ordinate_limits=limits, stroke_pt=round(width, 6),
            stroke_ordinate=width*(limits[1]-limits[0])/frame.height,
            reference_supported_interval=support, endpoint_readings=endpoints))
    key = 'N497-K01/r1/a1@c1'
    return {key: dict(figure=6, panel='a,b', page=index + 1, edition=edition,
        treatments=['DD-A-512-p4', 'Rcht-A-512-p4'], reference='Argo-DG wall-resolved LES on the same wall',
        observable='normalised mean streamwise wall shear on both walls',
        condition='periodic hill, Re_b = 10595, Mach 0.1, aligned stress, p = 4',
        axis='x/h', length_observation=key, stations=stations)}


def read_wavy(pdf):
    """Zhou Fig. 35. Heights use each panel's 0 and 0.5 ticks; the lower endpoint follows the wall."""
    with fitz.open(pdf) as document:
        page = document[36]
        assert 'Figure 35.' in page.get_text()
        ds = page.get_drawings()
    observations = {}
    for panel, start in enumerate((4,66,128,192)):
        # Major left-axis ticks are longer than minor ticks. Find the 0.5
        # tick at the frame top and the zero tick five spacings below it.
        box = ds[start+12]['rect']
        ticks = sorted({round(path['rect'].y0,4) for path in ds[start+13:start+64]
                        if path['rect'].height < .001 and 3 < path['rect'].width < 4
                        and abs(path['rect'].x0-box.x0)<.02 and box.y0-.02 <= path['rect'].y0 <= box.y1+.02})
        assert len(ticks)==7 and abs(ticks[0]-box.y0)<.02
        scale = (ticks[5]-ticks[0])/.5
        row = panel//2+1
        record = observations.setdefault(f'P25-K08/r{row}/a1@c1',dict(figure=35, panel=('a,b' if row==1 else 'c,d'),
            page=37, treatments=['FEL wall stress and eddy viscosity','WW-DSM'], reference='WRLES',
            condition='3-D wavy channel, alpha = 0.1, chi = 0.2',axis='y/(2 delta)',
            observable='mean '+('streamwise' if row==1 else 'vertical')+' velocity', stations=[]))
        for station in range(4):
            indices = [start+4+station,start+8+station,start+station]
            assert [tuple(round(c,2) for c in ds[k]['color']) for k in indices] == [(.18,.18,1),(0,.67,.33),(.82,0,0)]
            width = ds[indices[0]]['width']
            curves=[]
            for k in indices:
                lines=ds[k]['items']
                assert all(line[0]=='l' for line in lines) and all(a[2]==b[1] for a,b in zip(lines,lines[1:]))
                points=[line[1] for line in lines]+[lines[-1][2]]
                h=np.array([(ticks[5]-pt.y)/scale for pt in points])
                u=np.array([pt.x for pt in points])
                if h[-1]<h[0]: h,u=h[::-1],u[::-1]
                assert np.all(np.diff(h)>=0)
                curves.append((h,u))
            support, endpoints=measure(curves,width,(-.12,.5))
            record['stations'].append(dict(panel='abcd'[panel], x_over_two_delta=station*.2, z_over_two_delta=(0,.25)[panel%2],
                path_indices=indices, tick_y_0_and_half=[ticks[5],ticks[0]], stroke_pt=round(width,6),
                reference_supported_interval=support,endpoint_readings=endpoints))
    return observations


def extract(fowler, krank, zhou, krank_wall=None, boxho=None):
    readers = [('Fowler et al., JFM 974, A51, doi:10.1017/jfm.2023.585', fowler, read_fowler),
               ('Krank et al., arXiv:1705.08813v2, Fig. 14', krank, read_krank),
               ('Zhou et al., JFM 1002, A3, doi:10.1017/jfm.2024.1127', zhou, read_wavy)]
    if krank_wall is not None:
        name = 'Krank and Wall, arXiv:1505.05786v1, Figs. 10, 11, 14 and 15'
        readers.extend([(name, krank_wall, read_krank_wall), (name, krank_wall, read_hill_energy), (name, krank_wall, read_step)])
    if boxho is not None:
        readers.append(('Boxho et al., doi:10.1007/s10494-025-00641-y, Fig. 6', boxho, read_boxho))
    sources, observations = {}, {}
    for name, pdf, reader in readers:
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        sources[digest] = name
        observations.update({k:dict(v,edition_sha256=digest) for k,v in reader(pdf).items()})
    return dict(sources=sources, method='Linear interpolation of the native vector paths. A direction requires a difference in absolute errors exceeding one treatment stroke. For the same runs and quantity, sum the lengths on which both predictions and the corresponding reference are present. Each uninterrupted interval stays on one station or wall. For hill pressure, the two source rows identify separate walls of the same pressure field. Phase and periodic-hill endpoints are not joined. The two readings use the first or last plotted ordinate where a PDF abscissa repeats.', observations=observations)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('fowler','krank','zhou','output'):
        p.add_argument(name,type=Path)
    p.add_argument('--krank-wall', type=Path, help='arXiv:1505.05786v1, Figs. 10, 11, 14 and 15 reference symbols')
    p.add_argument('--boxho', type=Path, help='journal edition, Fig. 6 on page 1174')
    args = p.parse_args()
    args.output.write_text(json.dumps(extract(args.fowler,args.krank,args.zhou,args.krank_wall,args.boxho), indent=1,ensure_ascii=False)+'\n')
