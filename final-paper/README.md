# Same Rule, Different Odds: When the Start, Not the Sprinter, Breaks the Human Limit

This is the reproduction folder for the compact paper and its supplement. Place it as `final-paper/` inside the containing repository. With Python 3.13.11 and the versions in `requirements.txt`, run:

```sh
python run_all.py
```

The command runs 76 stages with all seeds and replication counts retained. It creates a new `outputs/reproduction-NNN/` folder. `execution.json` records actual stage and total wall times. Seeds, bootstrap sizes, simulation sizes and all 600 tail bootstrap fits are preserved. The ten figures regenerate as PNG, PDF and layout metadata.

The manuscript SHA-256 is recorded in `data/methods_scope.json`. `paper_number_report.csv` and `REPORT.md` classify every numeric/reference occurrence. Empirical results are compared with executed values at printed precision; definitions, metadata, narrative numbers and locators are labeled documentary. `data/occurrence_coverage.csv` records every position. External rule, hardware, published-study and sporting-history facts are in `data/external_facts.csv` and `data/external_statements.json`; they receive no numerical PASS. Bibliographic entries are external too. The ledger is pinned to the manuscript's text by hash; the manuscript itself is not part of this repository. Entry totals count occurrences, not distinct independently verified scientific claims. Execution success and manuscript agreement are separate.

## Historical third-party input

The 1999–2013 World Championships readings come from `Data/rxntime.csv` in `github.com/ofiore/Thesis`. That repository carries no license. This folder ships neither that file nor tables containing its readings, finishing times, stage or batch values. See `LICENSE-DATA.md`.

The command looks first for `../data/raw/fiore/rxntime.csv`, then `data/raw/fiore/rxntime.csv`. Prepare the parent input using `python scripts/fetch_third_party.py` from the containing repository. If absent, the default command can fetch only the pinned input with generic User-Agent `repro/1.0` from:

`https://raw.githubusercontent.com/ofiore/Thesis/3cf1db7adebb493f3a5c2e957a1b09cf0986a7cd/Data/rxntime.csv`

Commit: `3cf1db7adebb493f3a5c2e957a1b09cf0986a7cd`. Required SHA-256: `5b8d3144a5771e90019ff8283fc4f884ac70577d30193bdcb1047d69f0a607cf`.

```sh
python run_all.py --no-download
```

This forbids fetching and stops with preparation instructions if the input is absent. Hash mismatches always stop. Later stages deny network access. After rebuilding, reads are restricted to this folder, Python/dependencies and system fonts; writes stay in this folder.

Only our row links, recoded competition keys and anonymous identifiers are shipped for that source. The first stage rebuilds `data/derived/rt_fiore.csv`, `data/lanes/historical.csv` and `data/starts.csv` into ignored paths and checks their exact hashes against `data/runtime_manifest.json`. Modern independently sourced starts are in `data/public/starts.csv`. Do not distribute ignored downloads, reconstructed inputs, outputs or caches with the source.

## Analyses and checks

Operating ranges of the start fixes: `src/operating_range.py` reads the regenerated attribution grids and writes both alarm settings, error comparisons, review loads, cost weights, source rows and an independent CSV/Decimal check to `operating_range/`.

The existing analyses fit championship effects and three distribution shapes, compare the same athletes, replay rules in timetable order and at the end of each day, test lane patterns, compare finishing times, replay wind qualifying in four events, tabulate literature searches and coding, and replay hypothetical medal changes. Independent programs check the analyses, and ten equation checks compare the definitions with the code. `DATA.md` describes sources, fields, uncertainty and supplied evidence.

| Analysis | Executed source | Output |
|---|---|---|
| Cause split, rule frontier, regret, thresholds and medal shares | `src/attribution.py` | `af_attribution/` |
| Independent attribution and corrected 26-line record scope | `src/attribution_check.py`, `checks/af_attribution/` | `checks/af_attribution/` |
| Whole-championship alarms, detection and unnecessary-alarm costs | `src/alarm_validation.py` | `af_alarm/` |
| Disjoint athletes, dependence, truncation, missing readings, selection and coding | `src/statistical_checks.py` | `af_statistics/` |
| Held-out wind fits, qualifying replays and rule comparisons | `src/wind_held_out.py` | `af_wind_held_out/` |
| Source predictions, lane controls, timing reference and finishing sensitivity | `src/lane_validation.py` | `af_lane_validation/` |

Each analysis stage writes `metrics.csv`, `validation.json`, `comparison.csv` and program timings. Compressed references in `data/af_references/` are validation targets only. Calculations read our loaders, original observations and this run's fitted objects. Exact stored-precision comparison differences remain explicit FAIL cells; small residuals are not silently rounded away. Five force-coverage flags correct line aliases in the supplied target. The primary attribution analysis omitted the two indoor lines; the independent program checks all 26. Exact and Sobol medal expectations are kept distinct.

`src/evidence.py` collects the regenerated metric sets, including the operating range. `src/paper_evidence.py` executes final-text selectors and arithmetic, review-only counts, worst-case totals and Equation 10. Its metrics are joined by `src/verify_b.py`; frozen results do not supply calculations. Numba and llvmlite are pinned additional numerical dependencies.

## Figures

`data/figure_map.json` is the single numbering scheme. The eight retained figures run in `src/figures.py`. After the numerical analyses, `src/figure_values_af.py` prepares fresh inputs for the two figures on the cause split and start rules; `src/figure_attribution.py` and `src/figure_07.py` draw them as separate stages. No stored figure input or image from the original analysis runs is shipped.

| Paper figure | Subject | Script | Output stem |
|---:|---|---|---|
| 1 | Overview | `src/figure_01.py` | `figure_01` |
| 2 | Framework | `src/figure_framework.py` | `figure_framework` |
| 3 | Athletes and timeline | `src/figure_02.py` | `figure_02` |
| 4 | Research comparisons | `src/figure_03.py` | `figure_03` |
| 5 | False-start record | `src/figure_04.py` | `figure_04` |
| 6 | Start lines, lanes and force | `src/figure_05.py` | `figure_05` |
| 7 | Finishing times | `src/figure_times.py` | `figure_times` |
| 8 | What holds whatever the cause | `src/figure_attribution.py` | `figure_attribution` |
| 9 | Wind | `src/figure_06.py` | `figure_06` |
| 10 | Rules on both errors and Eugene | `src/figure_07.py` | `figure_07` |

Figure 8 uses counts per 1,000 in A, response share rho in A/B and finishing-time share tau in C. Figure 10 uses the same normal-error test model for Fix 3 and the test after an alarm. Its common-limit curve runs from 70 to 120 ms. Date-label positions in its Eugene panel are artwork coordinates; the paths and decisions use freshly replayed timetable order. Figure 9 says favorable in panel A; its historical data column names retain their original spelling.

## Interpretation and limits

The lane fit groups 100 m and women's 100 m hurdles on one start line; men's 110 m hurdles use another. Replay estimates use only earlier championships and completed races. Race order is date, scheduled local time, numeric heat and race identifier; the named round-and-heat control is retained. An unsettled review retains the original decision.

The traces use the start system's own reference. They do not establish independent physical synchronization across lanes. Broad location-shift and shape evidence cannot identify the cause. The split algebra checks what follows conditionally, not how the offset is physically divided. With zero calibration error the standardized modeled gap is 1.0; with offset uncertainty it is about 1.9.

The medal replay conditions on official order, treats published hundredths as rounded upward, retains joint bronze and excludes the appeal-decided final. The exact 0.005 s photo margin and national-record improvement are external facts. The hypothetical delays change no official result.

Wind pair intervals, clustered calibration intervals, rounding certificates and simulated truth ranges have different meanings. The 10,000-draw rules keep chosen fields fixed. Direct held-out coefficients come from the other championships. The 19 omitted rounds comprise 18 raw-or-adjusted cutoff ties and one unreproduced recorded list.

Literature coding, protocol dates, source identities and external split measurements are supplied evidence. Execution recomputes their counts and arithmetic. The 32 exact metadata links are distinct from three residual provisional flags. Capture–recapture intervals condition on independent searches, comparable capture probabilities and a closed eligible population. Chronological alarm selection is a retrospective check of already examined championships, not an untouched prospective trial.


## Start-rule sensitivities

`src/attribution.py` writes the complete error, review and regret grids, including both alarm settings. `src/operating_range.py` summarizes those regenerated tables without fitting another model. It keeps 15 starts/15 ms separate from 25 starts/10 ms and writes the dial combinations, first tested losing shares, review loads, cost crossings and source-row witnesses. `src/operating_range_check.py` checks the arithmetic independently with CSV selection and Decimal calculations. `src/af4e_paper.py` selects the matched-start count, later-line counts, setting-specific totals and regret, and converts response shares to percentages for the ledgers.

With the whole offset corrected, neither setting raises total errors in any of the 1,200 combinations. At 25/10 the alarm followed by a test passes slightly more early starts in three of the 240 dial combinations; the supplement gives the cases. Under the strict reading, first losses are the smallest tested response shares at which any combination loses, on a grid of 5 percentage points. They are not continuous crossings shared by every case. Cost crossings distinguish the fitted guard band shown as 85 ms from a literal 85 ms limit.

Fixed limits are recalculated inside attribution by `src/af_ports/attribution/fixed_limits_a.py`. The calculations use this run's reference model and field templates, with early starts in the 20 ms below each championship's right limit. Direct formulas and continuity at 85 and 100 ms are checked. The source table covers 80 to 120 ms; Figure 10 extends the guard curve to 70 ms.

The alarm stage runs four resampling schemes, including a common sign for all an athlete's starts at a line and complete donor-athlete blocks matched on start count. Each scheme uses 20,000 replays per championship. A 10,000-person bootstrap gives the intraclass-correlation interval. Both settings' record alarms and all 23 lines are enumerated. These conditional resampling rates are not population error guarantees. The Olympic day-one estimates use each start line's own first day.

## Supplement and numerical checks

`SUPPLEMENT.md` preserves the full Appendix and Table A1 of the longer paper, numerical detail removed from its body, and the operating-range dials, counterexamples and cost tables. Section and table references within preserved passages retain their original context. It includes the five-step research check, wind equivalents, the definition of the 24 outdoor start lines, the arithmetic behind the 44% and 26% thresholds, wrong flags by split, the split crossing interval, the alarm-selection championships and the regret tally.

`data/supplement_numbers.csv` and `supplement_number_report.csv` are separate from the main-paper ledger and report. Every occurrence has a metric binding or documentary classification; external facts stay separate. `data/supplement_coverage.csv` checks positions, and `data/supplement_source_map.csv` checks source fragments. The full Appendix's verbatim hash and the added-detail provenance are recorded in `data/supplement_provenance.json`.

All ten figures use the compact layout in `src/figure_compact.py`. Their combined height is 2,910 pt at 6.5 inches wide, with visible text at least 8 pt. The figure table above identifies their drawing scripts and output stems. `data/figure_map.json` supplies numbering and layout checks.

The `limit_bootstrap` stage follows championships. With seed 20261128 it attempts 2,000 fits for each of 18 championships, 36,000 in total. Athletes are resampling units where identified; unidentified starts are singletons. Nonconverged fits are omitted explicitly, and central 95% percentile endpoints use linear quantiles. The fixed Moscow-minus-Eugene contrast is separate from the selected span. These intervals condition on the fitted distribution model.

The independent bootstrap uses separate grouping and initial values, seed 9055282026 and 2,000 draws for each extreme championship. It checks endpoints within 1.5 ms after fitting. Comparison targets are read after computation; differences remain reported and never replace computed values. Stage and total timings are in `execution.json`.

The literature check recounts supplied strict, primary and upper codes and paired-coder composition. Only abstract-based rows enter the 27-study paired comparison. The coding judgments, protocol dates, rule quotations and finish-clock requirements remain external evidence. Signal-test comparisons use normal error SD 2 ms and a review half-width of 4 ms. The medal replay retains 31 finals after excluding the appeal-decided final; the guard-band passing share refers to starts up to 20 ms early.
