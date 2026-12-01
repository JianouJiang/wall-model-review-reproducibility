# When does a wall-model comparison transfer to a new prediction?

Jianou Jiang, Department of Engineering Science, University of Oxford. Research materials for the 1 December 2026 manuscript.

[Read the paper (PDF)](manuscript/main.pdf) · [Find a study by DOI](docs/contributing-reports.md) · [Read the data guide](DATA.md)

Across 59 studies, the review finds that the closer treatment changes along a curve or between observations at different stations, quantities or conditions in 97 of 148 hydrodynamic comparison groups. Using the control settings reported in the publications alone gives 96 reversals in 147 groups. These counts describe the comparisons collected for the review.

## Reproduce the results

The archived figures use Python 3.10, NumPy 1.21.5 and Matplotlib 3.5.1. From the repository root, run

```sh
python3.10 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -I code/reproduce.py --figures
```

The script recounts outcomes and attainable bounds, checks the profile-length and channel-forcing tables against the manuscript, and reproduces the search flow, agreement statistics and retrospective choices. The figures are written to [figures](figures). Omitting `--figures` runs the numerical checks alone.

## Inspect the evidence

- The [search protocol](data/search_protocol.json), [search records](data/search_records.csv) and [screening and retrieval frame](data/revision/retrieval_frame.csv) document the selection of studies.
- The [comparison editions](data/comparison_editions.csv), [published control factors](data/published_control_factors.csv) and [observations](data/published_observations.csv) connect counts to source reports and their figures or tables.
- The [group evidence patterns](data/evidence_patterns.json) support a recount of the main result and its sensitivities. Where information supplied by study authors enters the paper, the data for that calculation are aggregated. Individual correspondence is confidential.
- The [retrospective choices](data/checklist_choices.json) and [paired readings for agreement](data/agreement_clusters.json) support the checklist and extraction-agreement results. The [data guide](DATA.md) includes instructions for checking wall-profile integrals against the public research deposits.

## Rebuild the paper

The [TeX source](manuscript/main.tex), [96-entry bibliography](manuscript/references_linked.bib), tables and figures accompany the PDF. Follow the [template instructions](manuscript/class/README.md), then run

```sh
cd manuscript
SOURCE_DATE_EPOCH=1796083200 FORCE_SOURCE_DATE=1 latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

Use `sha256sum -c SHA256SUMS` from the repository root to verify the distributed files. [Rights and attribution](RIGHTS.md)

