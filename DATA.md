# Data and calculation guide

## Trace a published comparison

Look up its DOI in the [study index](docs/contributing-reports.md). Each comparison has a study identifier, a parent comparison, one or more treatment pairs and a flow or numerical condition. The [edition index](data/comparison_editions.csv) identifies the edition used in the extraction. The [report register](data/revision/source_dispositions.json) also covers assessed reports outside the comparison set.

The [control factor table](data/published_control_factors.csv) records grid, outer closure, numerics, forcing, Reynolds number and domain for each pair and condition. The [controls used in the publication-only count](data/published_controls.csv) group together the admissible conditions within a comparison. The [observational readings](data/published_observations.csv) locate the plotted or tabulated evidence for each hydrodynamic quantity. A physical observation used by more than one group can appear within each applicable group. A blank label means the observation supplied no outcome. The `public_deposit` flag identifies a reading taken from publicly deposited numerical data.

## Recount the comparison groups

An observation labelled `0` favours the baseline treatment and `j` favours its paired alternative. A `region` reading means both treatments are closer over different parts of the same displayed quantity. The other observational labels are `indistinguishable`, `reference-dependent` and `not_ranked`. The [outcome code](code/comparison_outcomes.py) applies the manuscript's precedence first within treatment pairs, then within comparison groups. The overall group reverses when at least one *pair* favours both treatments on its eligible evidence.

The [evidence patterns](data/evidence_patterns.json) group comparison groups with identical directional evidence. Each record gives the labels within each pair and the number of groups with that pattern. A pair with no assigned label appears as an empty list. A second unresolved position is retained when it can affect the attainable bounds. An aggregate scenario carries no study or correspondent identifiers. For the published-control scenario, the code independently calculates the same result from the identified observation and control tables.

The `length_` scenarios apply minimum lengths of 5%, 10% and 20% to the longest continuous advantage on one station or wall. `certain` and `possible` use lower and upper interval estimates. The primary calculation retains the original preference where the interval length is undecided. The `length_unranked_` scenarios assign those observations an unranked label. See the table caption in the [paper](manuscript/main.pdf) for the denominator and scalar exceptions. The [reduced vector readings](data/revision/vector_profile_intervals.json) give figure, panel, edition hash and interval measurements for the corresponding published profiles.

The 20% sensitivity gives 60 reversing groups when undecided lengths retain the original ranking and 50 when they are omitted. An earlier version gave 61 in the first calculation. For backward-facing-step friction, the experimental and DNS references in Fig. 14 have different supports. Fig. 15 gives six separate stations for each stress component. A single station spans less than 18% of their combined support. The main result remains 97 of 148. [Krank and Wall, Figs. 14–15](https://arxiv.org/pdf/1505.05786v1#page=20)

The [channel readings](data/published_channel_observations.csv) distinguish mean friction or stress from bulk-normalized coefficients and fluctuations. The [forcing results](results/channel_forcing.json) give totals at each evidence level in the paper. Only the published-source table identifies individual observations. The reported counts, point estimates and uncertainty ranges can be checked against the [TeX tables](manuscript/counts_table.tex).

## Agreement and retrospective choices

The [agreement input](data/agreement_clusters.json) stores counts of paired first and second labels within each sampled report. Repeated observations within a report share a resampling unit. The [agreement code](code/agreement.py) reconstructs Cohen’s kappa and its 95% percentile interval from 10,000 bootstrap draws. The [report-level readings](data/revision/agreement_v2.json) supply three binary endpoints. Two separate sets of [checklist choices](data/checklist_choices.json) determine whether each of the 13 applications agreed on cause, observable and varied factor.

## Compare against the original measurements

The natural-convection archive provides DNS and wall-treatment profiles on four walls. From the repository root, run `python -I code/verify_he_profiles.py` to retrieve the public archive and print the full- and trimmed-support errors. A local copy of `NaturalConvection.zip` can be passed as an argument. Add `--closure sst` for the second closure. The program verifies the archive's SHA-256 before calculating the integrals. [He et al. data deposit](https://doi.org/10.5286/edata/979)

For the periodic-hill comparison, download `SoftwareDataWallBoundary.zip` and run `python -I code/verify_hausmann_profiles.py /path/to/SoftwareDataWallBoundary.zip`. The program checks the deposit hash and computes errors for three filter widths at nine stations. [Hausmann and van Wachem data deposit](https://doi.org/10.5281/zenodo.16745456)

The [vector-profile extraction script](code/read_profile_intervals.py) can also read the published PDF editions identified in the [vector measurement file](data/revision/vector_profile_intervals.json). Install PyMuPDF for that optional operation and run `python code/read_profile_intervals.py --help` for the required order of the editions. The main count and figure replay use the archived coding tables and run offline.

