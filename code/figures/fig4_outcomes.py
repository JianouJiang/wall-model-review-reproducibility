#!/usr/bin/env python3
"""Which of two wall treatments lies closer to the reference in the controlled comparisons, and the paired choices of the
retrospective use of the five questions."""
import json
import sys
from pathlib import Path

from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))
from style import BLUE, DATA, FS, G1, G2, INK, MM, MUTE, PROJECT, RES, W, panel_heading, plt, save

H = 85.5
LOWER = 51.5
GROUP = '#e6e5e0' # band behind cases that share a source paper
LIGHT = '#a9cbf0'
# Row names in the vocabulary of wall-modelled LES (owner steer, 19 Nov 2026): what the two treatments of a pair differ in.
THEME_LABEL = dict(balance='Non-equilibrium terms', inputs='Wall-model inputs', location='Sampling height',
                   imposition='Stress imposition', law='Form of wall law', learned='Machine-learned model', parameter='Model coefficient',
                   on_off='Wall model vs no-slip', resolution='Near-wall treatment', other='Other')
# Order mirrors the primary outcomes in the text; auxiliary outcomes are combined only in this figure.
CATEGORIES = (('Indistinguishable', LIGHT), ('One closer', BLUE), ('Reversal', INK), ('Other', 'white'))
CHOICES = (('Cause', 'same_cause'), ('Quantity', 'same_observable_class'), ('Factor', 'same_factor'))


def label(ax, x, y, text, *, ha='left', color=INK, **kw):
    return ax.text(x, y, text, ha=ha, va='center', color=color, fontsize=FS, **kw)


def segments(ax, left, y, counts, scale, height=2.5):
    """One stacked bar of exclusive outcomes."""
    x = left
    for (name, colour), n in zip(CATEGORIES, counts):
        width = n * scale
        if n:
            ax.add_patch(Rectangle((x, y - height / 2), width, height, fc=colour, ec=G1 if colour == 'white' else 'none', lw=.5, zorder=2))
        x += width
    return x


def counts(row):
    return [row.get('indistinguishable',0),row.get('one_closer',0),row.get('depends',0),
            sum(row.get(k,0) for k in ('not_ranked','reference_dependent','no_outcome'))]


def segment_text(record):
    """Show both original projections beside the reconciled count whenever section 7 fails."""
    values = record['projected']
    first, second, chosen = (values[k] for k in ('first','second','adjudicated'))
    if record['mode']=='number':
        return str(chosen)
    reasons = record['reasons']
    flags = ''
    if any('kappa below' in r or 'lower limit' in r for r in reasons):
        flags += '†'
    if any('movement' in r for r in reasons):
        flags += '*'
    if 'constant sampled membership' in reasons:
        flags += 'c'
    if 'no sampled entries' in reasons:
        flags += 'u'
    if not flags:
        raise ValueError(f'Unhandled segment disagreement: {reasons}')
    if first==second==chosen:
        return f'{chosen}{flags}'
    endpoints = str(first) if first==second else f'{first}/{second}'
    return f'{chosen} [{endpoints}]{flags}'


def themes(ax, data, agreement):
    split=data['pairs_by_theme']
    order=sorted(split,key=lambda t:(t=='other',-sum(split[t].values()),t))
    totals=[sum(group) for group in zip(*(counts(x) for x in split.values()))]
    rows=[('all','All pairs',totals)]+[(t,THEME_LABEL[t],counts(split[t])) for t in order]
    columns=(82,105.5,130,151.5)
    segment_names=('indistinguishable','one_closer','depends','other')
    label(ax,50,9,'Reconciled',ha='center',color=MUTE)
    label(ax,64.5,9,'Pairs',ha='center',color=MUTE)
    for x, (name,colour) in zip(columns,CATEGORIES):
        # A coloured rule at each column head also keys the stacked bars.
        ax.add_patch(Rectangle((x-7,10.8),14,.85,fc=colour,ec=G1 if colour=='white' else 'none',lw=.45))
        label(ax,x,9,name,ha='center')
    result=[]
    for i,(theme,name,vals) in enumerate(rows):
        y=13.65+3.18*i
        support = agreement[theme]['depends']['sampled_report_count']
        display_name = name + (' (s)' if support == 1 else '')
        label(ax,36.5,y,display_name,ha='right')
        segments(ax,38.5,y,vals,22/sum(vals),height=2.25)
        label(ax,64.5,y,str(sum(vals)),ha='center')
        texts=[]
        for x,segment,count in zip(columns,segment_names,vals):
            entry=agreement[theme][segment]
            if entry['projected']['adjudicated']!=count or entry['pair_entries']!=sum(vals):
                raise ValueError(f'Figure and agreement populations differ: {theme} {segment}')
            value=segment_text(entry)
            label(ax,x,y,value,ha='center')
            texts.append(value)
        result.append(dict(row=name,displayed_row=display_name,theme=theme,counts=vals,displayed=texts))
    label(ax,1.4,48.3,'† Low κ or lower limit    * Count movement    c Constant in sample    u No sampled pair    s One sampled study',color=MUTE)
    return result


def places(ax,data,audit,extent_audit):
    # Three primary outcomes appear in the same order as the stacked bars.
    left,right=33.5,50.5
    labels=('Indistinguishable','One closer','Reversal','Other')
    vals=counts(data['outcomes'])
    for i,((_,colour),name,value) in enumerate(zip(CATEGORIES,labels,vals)):
        y=LOWER+9.1+3.35*i
        label(ax,left-1.3,y,name,ha='right')
        ax.add_patch(Rectangle((left,y-1.12),(right-left)*value/max(vals),2.24,fc=colour,ec=G1,lw=.45))
        ordered=('indistinguishable','one_closer','depends')
        names=[ordered[i]] if i<len(ordered) else ['not_ranked','reference_dependent','no_outcome']
        text=str(value)
        if any(audit.get(k,{}).get('mode')=='range' for k in names):
            lo,hi=sorted(sum(audit[k][reading] for k in names) for reading in ('first','second'))
            text=f'{value} [{lo}–{hi}]'
        label(ax,right+1.5,y,text)
    def extent_value(name):
        record = extent_audit[name]
        values = record['projected']
        result = str(values['adjudicated'])
        if record['mode'] == 'range':
            lo, hi = sorted((values['first'], values['second']))
            result += f' [{lo}–{hi}]'
        return result
    label(ax,1.4,LOWER+23.6,'Where one treatment is closer',fontweight='bold')
    label(ax,1.4,LOWER+27.7,f"Throughout {extent_value('throughout')}    Over half {extent_value('more_than_half')}")
    label(ax,1.4,LOWER+31.7,f"Part {extent_value('part')}    Unranked elsewhere {extent_value('whole_on_ranked_cells_only')}")
    return dict(outcomes=data['outcomes'], extent=data['extent'], comparisons=data['comparisons'],
                profile_reversals_only=data['changes_only_along_one_profile'], between_quantities_or_conditions=data['changes_beyond_one_profile'],
                displayed_extent={name:extent_value(name) for name in extent_audit})


def pilot(ax, cases):
    """Panel c: the 13 retrospective cases, grouped by shared source papers (grey bands), with an in-panel key."""
    groups = []
    for case in cases:
        papers = {case['later'], *case['earlier']}
        hit = [g for g in groups if g['papers'] & papers]
        groups = [g for g in groups if g not in hit]
        groups.append(dict(papers=papers.union(*(g['papers'] for g in hit)), cases=[c for g in hit for c in g['cases']] + [case]))
    groups.sort(key=lambda g: (-len(g['cases']), g['cases'][0]['case']))
    left, top, pitch_x, pitch_y = 108.6, LOWER+6.6, 3.3, 3.5
    x, columns = left, []
    for g in groups:
        for case in g['cases']:
            columns.append((x, case, len(g['cases'])))
            x += pitch_x
        x += 1.0 if len(g['cases']) > 1 else 0
    # Grey band behind each group of cases that share a source paper.
    start = 0
    for g in groups:
        n = len(g['cases'])
        if n > 1:
            x0, x1 = columns[start][0] - 1.5, columns[start + n - 1][0] + 1.5
            ax.add_patch(Rectangle((x0, top - .2), x1 - x0, 3 * pitch_y + .4, fc=GROUP, ec='none', zorder=1))
        start += n
    for i, (name, key) in enumerate(CHOICES):
        y = top + (i + .5) * pitch_y
        label(ax, left - 3.0, y, name, ha='right')
        for cx, case, _ in columns:
            matched = case['agreement'][key]
            ax.plot(cx, y, marker='o', ls='none', ms=4.0 if matched else 3.2, mfc=INK if matched else 'white', mec=INK if matched else G1, mew=.8, zorder=4)
        label(ax, columns[-1][0] + 2.6, y, str(sum(c['agreement'][key] for _, c, _ in columns)))
    y_mark = top + 3 * pitch_y + 1.2
    for cx, case, _ in columns:
        if case['group'] == 'P':
            ax.add_patch(Rectangle((cx - 1.25, y_mark - .55), 2.5, 1.1, fc=BLUE, ec='none', zorder=3))
    # Key, two lines, inside the panel.
    k0 = 95.0
    y1 = y_mark + 3.4
    ax.plot(k0 + 1.0, y1, marker='o', ls='none', ms=4.0, mfc=INK, mec=INK, mew=.8)
    label(ax, k0 + 3.0, y1, 'same first choice')
    ax.plot(k0 + 31.0, y1, marker='o', ls='none', ms=3.2, mfc='white', mec=G1, mew=.8)
    label(ax, k0 + 33.0, y1, 'different')
    y2 = y1 + 3.6
    ax.add_patch(Rectangle((k0, y2 - 1.2), 2.6, 2.4, fc=GROUP, ec='none'))
    label(ax, k0 + 3.6, y2, 'same source paper')
    ax.add_patch(Rectangle((k0 + 33.0, y2 - .55), 2.5, 1.1, fc=BLUE, ec='none'))
    label(ax, k0 + 36.6, y2, 'used for step 5')
    return dict(order=[c['case'] for _, c, _ in columns], groups=[[c['case'] for c in g['cases']] for g in groups],
                informed=[c['case'] for _, c, _ in columns if c['group'] == 'P'],
                matches={name: sum(c['agreement'][key] for _, c, _ in columns) for name, key in CHOICES})


def render(source, cases):
    data = source['bases']['all']
    pairs=sum(sum(row.values()) for row in data['pairs_by_theme'].values())
    fig = plt.figure(figsize=(W * MM, H * MM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, W), ylim=(H, 0))
    ax.axis('off')
    panel_heading(fig, 'a', f"Which treatment is closer, by what differs ({pairs} pairs)")
    panel_heading(fig, 'b', f"No other reported difference ({data['comparisons']} groups)", left=0, top=LOWER)
    panel_heading(fig, 'c', 'Same first choice in two applications', left=93.5, top=LOWER)
    ax.add_artist(Line2D([1.4, 159.0], [LOWER-.5, LOWER-.5], color=G2, lw=.55))
    a = themes(ax, data, source['pair_and_reversal_agreement']['figure_pair_segments'])
    b = places(ax, data, source['audit_projection']['all'], source['extent_agreement'])
    c = pilot(ax, cases)
    return fig, dict(pairs_by_theme=a, contrasts=b, pilot=c)


def main():
    source = json.loads((Path(PROJECT) / 'results/revision/counts_table.json').read_text())
    cases = json.loads((Path(DATA) / 'checklist_cases.json').read_text())['cases']
    fig, values = render(source,cases)
    save(fig, 'fig4_outcomes')
    (Path(RES) / 'fig4_values.json').write_text(json.dumps(values, indent=2) + '\n')


if __name__ == '__main__':
    main()
