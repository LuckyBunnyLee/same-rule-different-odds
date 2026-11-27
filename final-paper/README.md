# Same Rule, Different Odds: When the Start, Not the Sprinter, Breaks the Human Limit

This folder contains the offline reproduction for the final paper. It is self-contained when placed as `final-paper/` inside the containing repository. Run the command from this folder using Python 3.13.11 and the package versions in `requirements.txt`:

```sh
python run_all.py
```

The historical input is obtained separately as described below. With that verified file present, no network is needed. The command creates a new `outputs/reproduction-NNN/` directory and takes about six to seven minutes in the pinned environment. Allow longer on a slower computer. It runs 46 stages, including all analyses, 600 tail bootstrap fits, nine figures, 15 independent check programs and nine checks covering the nine equations, including the guard calculation and all wind formulas. After rebuilding, runtime reads are restricted to this folder, Python and its dependencies, and system fonts; writes stay in this folder.

`REPORT.md` and `paper_number_report.csv` in the output directory list the single paper's numeric and reference occurrences, regenerated values, precision, PASS/FAIL and evidence. Execution success is separate from agreement with the manuscript. There is one paper ledger and one figure numbering scheme; the earlier two-variant machinery has been removed. Locators, definitions and metadata are labeled separately from empirical estimates. External facts have their own ledger and receive no numerical PASS/FAIL. `data/audit_scope.json` preserves sentences requiring a rounding or source-scope qualification.


## Historical third-party input

The 1999–2013 World Championships readings come from `Data/rxntime.csv` in `github.com/ofiore/Thesis`. That repository carries no licence, so this folder redistributes neither the file nor tables containing its readings, finishing times, stage or batch values. Third-party material keeps its own terms; see `LICENSE-DATA.md`.

Before the analyses, the command looks for `../data/raw/fiore/rxntime.csv` (the parent repository location when this folder is named `final-paper/`), then `data/raw/fiore/rxntime.csv` inside this folder. To prepare it through the parent repository, run `python scripts/fetch_third_party.py` from that repository's root. Otherwise `python run_all.py` downloads only this one missing file, with the generic User-Agent `repro/1.0`, from:

`https://raw.githubusercontent.com/ofiore/Thesis/3cf1db7adebb493f3a5c2e957a1b09cf0986a7cd/Data/rxntime.csv`

Pinned commit: `3cf1db7adebb493f3a5c2e957a1b09cf0986a7cd`.
Required SHA-256: `5b8d3144a5771e90019ff8283fc4f884ac70577d30193bdcb1047d69f0a607cf`.

`python run_all.py --no-download` forbids fetching and stops immediately with preparation instructions if the file is absent. A hash mismatch always stops; the command never silently switches to another file. All later stages deny network access. The first stage alone may read the designated parent file and make the one pinned request when needed.

The shipped keys contain only our row links, recoded competition keys and anonymous identifiers. `data/public/starts.csv` contains the independently sourced modern starts. The first stage rebuilds `data/derived/rt_fiore.csv`, `data/lanes/historical.csv` and `data/starts.csv` into git-ignored paths and checks every byte against `data/runtime_manifest.json`. The 2,805-row third-party-derived table is rebuilt in full, including later years. The rebuilt historical tables match the registered analysis baseline. Do not package ignored downloads, reconstructed inputs, outputs or caches as part of the source folder.

The command fits championship effects and three distribution shapes; compares the same athletes; replays alarms start by start and with updates at the end of each day; tests start-line and lane differences; compares finishing times; replays qualifying after wind adjustment in four events; and replays hypothetical medal changes under a lane delay. It also tabulates two literature searches and the blind second coding. These are comparisons and conditional scenarios, not corrections to official decisions or evidence that every shift is a physical signal delay.

| Analysis | Executed source | Main output folder |
|---|---|---|
| Championship model, distributions and limits | `src/championships.py` | `model/` |
| Variance shares, sex-specific limits and scale counts | `src/scales.py` | `scales/` |
| Same athletes and research comparisons | `src/athletes_*.py`, `src/figure_data.py` | `athletes/` |
| Literature searches and blind coding | `src/literature.py`, `src/search_audit.py` | `literature/`, `search/` |
| Start-by-start and end-of-day rules | `src/prospective.py`, `src/end_of_day.py` | `prospective/`, `end_of_day/` |
| Five fixes on the same nine championships | `src/common_nine.py`, `src/impact.py` | `comparison/`, `impact/` |
| Start lines, lanes and signal evidence | `src/lanes.py`, `src/live.py`, `src/force.py` | `lanes/`, `live/`, `model/` |
| Finishing times and comparisons between championships | `src/finishing.py` | `finishing/` |
| Wind qualifying in four events | `src/wind_all.py` | `wind_all/` |
| Exact printed medal margins | `src/medal_margins.py` | `medal_margins/` |
| Outdoor and indoor matched-cell start-line shifts | `src/line_shifts.py` | `line_shifts/` |
| Independent integer-boundary and rational-shift recount | `checks/new_analyses.py` | `new_analyses/` |
| Wind rounding with one wind per heat | `src/wind_rounding.py` | `wind_rounding/` |
| Pooled and exact championship-level random-label tests | `src/research_randomization.py` | `research_randomization/` |
| Confirmed overlap, provisional flags and capture–recapture | `src/capture_recapture.py` | `capture_recapture/` |
| Speeds and distances from external published splits | `src/finishing_speeds.py` | `finishing_speeds/` |
| Independent checks of the updated analyses | `checks/updated_analyses.py` | `updated_checks/` |
| Conditional medal replay | `src/medals.py` | `medals/` |
| Robustness table and calibration check | `src/robustness.py`, `src/calibration_check.py` | `robustness/`, `calibration_check/` |

Nine figures regenerate as PNG, PDF and layout metadata in the output's `figures/` folder. Stable filenames map to the paper numbers in `data/figure_map.json`.

| Figure | Subject | Script | Output stem |
|---:|---|---|---|
| 1 | Overview | `src/figure_01.py` | `figure_01` |
| 2 | Framework | `src/figure_framework.py` | `figure_framework` |
| 3 | Athletes and timeline | `src/figure_02.py` | `figure_02` |
| 4 | Research comparisons | `src/figure_03.py` | `figure_03` |
| 5 | False-start record | `src/figure_04.py` | `figure_04` |
| 6 | Start lines, lanes and force | `src/figure_05.py` | `figure_05` |
| 7 | Finishing times | `src/figure_times.py` | `figure_times` |
| 8 | Wind | `src/figure_06.py` | `figure_06` |
| 9 | Fixes on the same nine championships | `src/figure_07.py` | `figure_07` |

The lane analysis groups 100 m and women's 100 m hurdles on one start line; men's 110 m hurdles use a separate line. Start-by-start estimates use only earlier championships and completed races. Race order within a day is assumed because published results do not record time of day. An unsettled review retains the original 100 ms outcome inside the review interval. The end-of-day check reports both settled and unsettled review endpoints, rather than conflating that change with review success.

The finishing-time model controls for athlete and race, and the championship-transfer interval uses a leave-one-championship-out jackknife. Subtracting reaction from finishing time checks the shared-delay algebra; it cannot establish which part of an observed shift is in the signal. The medal replay treats printed hundredths as rounded upward and conditions on official order, retaining joint bronze categories and excluding the appeal-decided final. Its 31 finals and all required columns already occur in the anonymous finishing table. An independent exponential-spacing simulation checks the primary sorted-uniform/Sobol calculation.

The all-event wind replay retains only rounds where raw-time selection reproduces the recorded list and no boundary tie occurs. Rational bounds certify changes across all permitted rounding values; an independent decimal calculation checks them. The original 100 m analysis remains separately labeled. A wind range across an entire round and wind exposure of individual time places are different counts.

Literature coding is supplied evidence. Execution tabulates 558 original screening decisions, 40 primary studies, the later 3,135-record search and both coding tables; it does not repeat the searches or independently establish the original screening judgments. The later overlap convention is 27 yes plus seven supplied likely matches. A separate exact metadata check against the original primary studies confirms 32 links; unresolved identities remain a source limitation. Absence from a search does not establish that a journal is absent from an index. The original protocol's stated date and sequence are documentary history.

`DATA.md` describes every new data file and column. `data/manifest.json` pins shipped and reconstructed input hashes; the three reconstructed files are intentionally absent from the shipped tree. Supplied annotations, published model parameters, score anchors, rule identifiers, study findings and sporting-history details remain external evidence. Their tabulations and arithmetic are reproducible. Zero calibration error gives a standardized modeled odds gap of 1.0; retaining offset uncertainty gives about 1.9.

The overview calibration dots use the exact-offset plug-in probability, matching the released figure; the uncertainty-propagated calibration medians remain separately available in `model/probabilities.csv`. Figure 7 uses 24 signed outdoor start-line shifts in eight championship rows, calculated by the new line-shift stage, alongside the existing finishing and medal replays. `src/figure_times_values.py` exports the 128 numerical provenance records. Its displayed medal probabilities retain the repository's independently calculated replay values; rounding gives the same displayed percentages as the released artwork.

The final ledger uses the corrected 31 ms alternative-shape span and an at-least-32 lower bound from `data/literature/search_overlap_links.csv`. After removing the 32 confirmed links, the table has three residual provisional title-match flags (IDs 15, 29 and 33). Their count regenerates; their identities remain supplied judgments.

The exact medal-margin recount uses the three category boundaries: first/second, second/third, and the last bronze recipient/first nonmedalist. Joint bronze is retained and the appeal-decided final is excluded. Integer milliseconds avoid floating-point ambiguity at inclusive 20, 30 and 50 ms thresholds. The line-shift comparison gives each other championship equal weight within an exact event/sex/round cell, then weights cell differences by the target starts. Unmatched cells are excluded; whole races are resampled 10,000 times with a fixed seed. The 24 outdoor rows use only outdoor references. Absolute point thresholds are strict and applied before rounding. The independent check uses integer boundaries and rational arithmetic for all 26 point shifts.

The wind guarantee now uses true wind in (printed − 0.10, printed] m/s, shared by everyone in a heat, and true time in (printed − 0.01, printed] seconds. Exact polynomial envelopes and shared-heat differences certify pair reversals and conservative whole-field reassignment lower bounds. All permitted pairing choices are checked. The guarantee is 28 of 32 places overall and 10 of 13 into finals.

The invented-rule diagnostic uses the same 60,000 random labelings for pooled Welch tests and a two-sided exact randomization test of equal-weight championship means. The reference permutes A/B/unused labels over all 18 championships, so one-versus-one comparisons use the full championship background. The 40/36 search coverage calculation uses the 32 confirmed links and inverts exact hypergeometric tails for the population interval. Independence, a closed eligible population and comparable capture probabilities are assumptions; shared indexes and citation seeds can violate them. The supplied provisional flags are not counted as confirmed overlaps.

Distances at the finish use the anonymous 16-row external transcription in `data/external/finish_splits_2017.csv`, cited in `split_sources.json`. The command checks each row's split sum and published finish against the own marks table, then divides 10 m by the sex-specific mean final split. The plotted men's distance axis uses its explicitly rounded 1.12 cm/ms scale. The older declared 10 m/s scenario metrics are retained with their original labels, and do not supply the current paper's distance claims. Framework equation labels follow the nine-equation numbering; the policy drawing follows the order of the five fixes.
