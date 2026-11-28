# Same Rule, Different Odds: When the Start, Not the Sprinter, Breaks the Human Limit

This folder contains the offline reproduction for the final paper. It is self-contained when placed as `final-paper/` inside the containing repository. Run the command from this folder using Python 3.13.11 and the package versions in `requirements.txt`:

```sh
python run_all.py
```

The historical input is obtained separately as described below. With that verified file present, no network is needed. The command creates a new `outputs/reproduction-NNN/` directory and takes about seven to eight minutes in the pinned environment. Allow longer on a slower computer. It runs 64 stages, including all analyses, 600 tail bootstrap fits, nine figures, 17 independent check programs and nine checks covering the nine equations, including the guard calculation and all wind formulas. After rebuilding, runtime reads are restricted to this folder, Python and its dependencies, and system fonts; writes stay in this folder.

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
| Same-sprinter wind calibration, direct effects and corrected favourable count | `src/wind_pairs.py` | `wind_extended/pairs/` |
| Scaled wind replays, championship replication and still-air gaps | `src/wind_variants.py`, `src/wind_repetition.py`, `src/wind_stakes.py` | `wind_extended/variants/`, `repetition/`, `stakes/` |
| Fixed-field wind rules and 10,000 joint simulated truths | `src/wind_rules.py` | `wind_extended/rules/` |
| Within-championship wind association and crossed-model offset sensitivity | `src/wind_starts.py` | `wind_extended/start_wind/` |
| Exact observed near-limit shares and conservative risk-ratio intervals | `src/near_limit.py` | `near_limit/` |
| Select alarm settings through 2022, then lock and replay five later championships | `src/start_split.py`, `src/start_select.py`, `src/start_test.py` | `start_selection/` |
| Independent raw counts, calibration covariance, policy fields and replay checks | `src/wind_start_checks.py` | `wind_extended/validation.json`, `metrics.csv` |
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
| 8 | Wind: same-sprinter calibration, changed places, sensitivity and ranking | `src/figure_06.py` | `figure_06` |
| 9 | Fixes on the same nine championships | `src/figure_07.py` | `figure_07` |

The lane analysis groups 100 m and women's 100 m hurdles on one start line; men's 110 m hurdles use a separate line. Start-by-start estimates use only earlier championships and completed races. Races follow date, scheduled local start time from `data/derived/races.csv`, numeric heat and race identifier. Timetable race numbers count the scheduled race without start rows too. `round_heat_control` is the explicitly named earlier-order control. An unsettled review retains the original 100 ms outcome inside the review interval. The end-of-day check reports both settled and unsettled review endpoints, rather than conflating that change with review success.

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

## Wind-rule and chronological-selection details

All new wind and start analyses use the same local observations already documented here. No output table from another analysis is an input. Figure 8 is redrawn as four panels by `src/figure_06.py`: eight equal-count means of the freshly regenerated 100 m pairs with descriptive pair-level t intervals; the existing five semifinal comparisons; changed final places across five wind scales with a separate own-estimate level; and the unchanged ranking-score example. Its plotted slope and interval come from the freshly fitted athlete-clustered regression, not a fit to the eight means. Values, source-row bin membership and display receipts are saved beside the figure.

The wind simulation seed is **20261127058**. Each of 10,000 joint draws uses one uniform effect multiplier from 0.5 to 1.5 across all rounds, or independent normal coefficients for the three fitted event families shared across each family's rounds. Both truth models use the same latent time and heat-wind draws. Each heat shares a normal wind error with SD 0.2 m/s conditioned to the preceding tenth [-0.1,0]; each run has a uniform time in its preceding hundredth. The fitted coefficient signs are not truncated. The rule fields are chosen on the printed record and held fixed while scoring each simulated truth. Joint total means, Monte Carlo standard errors and 90% draw ranges are saved; these are model scenarios rather than confidence intervals about real lost places.

The loss is the number of the best k eligible non-automatic candidates absent from the selected field, equivalently the minimum replacements needed to restore that top k. It is not the literal number of all selected athletes slower than any excluded one; that separate diagnostic is exported. A margin rule exchanges the slowest adjusted selected time qualifier for the fastest adjusted excluded candidate only when their improvement strictly exceeds the margin. The ceiling can replace automatic qualifiers and is not an implementable time-place-only rule. A shared heat wind is used for rounding certificates; a certificate establishes the swap's improvement, not unique optimal membership in every latent truth.

The alarm selection is a retrospective chronological check. The splitter inspects only championship identifiers and excludes later records before the selector loads outcome fields. It chooses among nine settings by zero legal flags, most Eugene readings cleared, largest threshold, then most starts, and locks the choice before the test stage loads the five later meets. Earlier completed test meets can contribute histories for later meets. The published record had already been examined in earlier analysis, so this separation does not make it a previously untouched prospective test. The separate replay implementation is checked against every default-control decision.


`src/derived_statements.py` executes the manuscript's combined-event, approximate two-thirds, unrounded wind-rule minimum, four-declared-analysis and middle-alarm-grid checks. Outputs are `derived_statements/metrics.csv` and `validation.json`. The minimum compares the four Table 4 rows that retain automatic qualifiers and excludes the ceiling. The methods enumeration checks the four labels in Section 2.8 against their executed output groups; it does not independently establish when plans were written. `data/methods_scope.json` pins the current manuscript hash, the Section 2.8 sentence and the Table A1 comparison cell; earlier statement pins remain under an explicit archive key. No new statistical fit or figure is introduced.

The derived checks also verify that the one unreproduced wind round is the remaining exclusion after the 18 cutoff-tie rounds, since raw-list mismatch labels overlap those ties.


## Distribution and near-limit evidence

Four evidence stages run from the reconstructed local starts and the command's fitted championship offsets. `src/shape_evidence.py` exports matched percentile shifts, own-history subgroup shifts, disjoint-history speed thirds, centered common-support shape comparisons and race-permutation tests. `src/band_evidence.py` counts legal starts in successive 10 ms bands and computes exact share-ratio intervals. `src/count_evidence.py` counts average-scale shares at fast championships, resamples athlete clusters with 20,000 draws and reconstructs the policy totals by sex/event/round cells. `src/split_evidence.py` calculates the probability of the recorded four-and-zero split under fitted and zero championship offsets, using both Poisson and independent-start Poisson-binomial calculations.

Their output folders are `shape_evidence/`, `band_evidence/`, `count_evidence/` and `split_evidence/`. Each writes `metrics.csv` and `validation.json`; the latter compares every supplied aggregate target with the freshly calculated value. `data/evidence_targets.json` supplies these reference-check values. The bootstrap and permutation seeds are fixed in the source. The earlier statistical stages and their outputs remain in the command, including finishing regressions and other sensitivity variants.

Figure 7 uses the title “A delay at the start is a delay at the finish.” and the single small-print sentence “Replays hold each run fixed and change no official result.” Its data panels, dimensions and source line retain their verified layout. The other eight main figures retain their existing scripts and designs. The saved earlier documentary statement checks retain their own text pins.

The derived-statement stage also checks that both alternative distribution-shape gaps are strictly larger than the printed 48-fold reference in Table A1, using fresh unrounded `model/shape_summary.csv` ratios.

The wording/source check stage verifies the sixteen intermediate championship offsets against the shape comparison group, the fitted quantile definition, the final-place median gap and the dashed Figure 7 markers. Its results are mandatory in verification.
