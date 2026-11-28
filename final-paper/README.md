# Same Rule, Different Odds: When the Start, Not the Sprinter, Breaks the Human Limit

This is the reproduction folder for the compact paper and its supplement. Place it as `final-paper/` inside the containing repository. With Python 3.13.11 and the versions in `requirements.txt`, run:

```sh
python run_all.py
```

The command runs 75 stages with all seeds and replication counts retained. It creates a new `outputs/reproduction-NNN/` folder. `execution.json` records actual stage and total wall times. Seeds, bootstrap sizes, simulation sizes and all 600 tail bootstrap fits are preserved. The ten figures regenerate as PNG, PDF and layout metadata.

The paper ledger is pinned to the final short manuscript SHA-256 `bad2a3ba2bc8e5a3d84813b6b38199b41641e83d5c1090ccef622e9588ceed7e`. `paper_number_report.csv` and `REPORT.md` classify every numeric/reference occurrence. Empirical results are compared with executed values at printed precision; definitions, metadata, narrative numbers and locators are labeled documentary. `data/occurrence_coverage.csv` records every position. External rule, hardware, published-study and sporting-history facts are in `data/external_facts.csv` and `data/external_statements.json`; they receive no numerical PASS. Bibliographic entries are external too. The ledger is pinned to the manuscript's text by hash; the manuscript itself is not part of this repository. Entry totals count occurrences, not distinct independently verified scientific claims. Execution success and manuscript agreement are separate.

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

The existing analyses fit championship effects and three distribution shapes, compare the same athletes, replay rules in timetable order and at the end of each day, test lane patterns, compare finishing times, replay wind qualifying in four events, tabulate literature searches and coding, and replay hypothetical medal changes. There are 19 independent check programs and ten equation checks. `DATA.md` describes sources, fields, uncertainty and supplied evidence.

| Review analysis | Executed source | Output |
|---|---|---|
| Cause split, rule frontier, regret, thresholds and medal shares | `src/attribution.py` | `af_attribution/` |
| Independent attribution and corrected 26-line record scope | `src/attribution_check.py`, `checks/af_attribution/` | `checks/af_attribution/` |
| Whole-championship alarms, detection and unnecessary-alarm costs | `src/alarm_validation.py` | `af_alarm/` |
| Disjoint athletes, dependence, truncation, missing readings, selection and coding | `src/statistical_checks.py` | `af_statistics/` |
| Held-out wind fits, qualifying replays and rule comparisons | `src/wind_held_out.py` | `af_wind_held_out/` |
| Source predictions, lane controls, timing reference and finishing sensitivity | `src/lane_validation.py` | `af_lane_validation/` |

Each review stage writes `metrics.csv`, `validation.json`, `comparison.csv` and program timings. Compressed references in `data/af_references/` are validation targets only. Calculations read our loaders, original observations and this run's fitted objects. Exact stored-precision comparison differences remain explicit FAIL cells; small residuals are not silently rounded away. Five force-coverage flags correct line aliases in the supplied target. The primary attribution analysis omitted the two indoor lines; the independent program checks all 26. Exact and Sobol medal expectations are kept distinct.

`src/evidence.py` collects the old and six new metric sets. `src/paper_evidence.py` executes final-text selectors and arithmetic, review-only counts, worst-case totals and Equation 10. Its metrics are joined by `src/verify_b.py`; frozen results do not supply calculations. Numba and llvmlite are pinned additional numerical dependencies.

## Figures

`data/figure_map.json` is the single numbering scheme. The eight retained figures run in `src/figures.py`. After the review analyses, `src/figure_values_af.py` prepares fresh inputs for the two review figures; `src/figure_attribution.py` and `src/figure_07.py` draw them as separate stages. No stored figure input or image from the original analysis runs is shipped.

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


## Final review additions

The final ledger is pinned to the final short manuscript, whose hash is recorded in the data files. Fixed limits are recalculated by `src/af_ports/attribution/fixed_limits_a.py` inside the attribution stage. They use the run's reference model and field templates, keep true early starts in the 20 ms below each championship's right limit, and independently check the direct formulas and continuity at 85 and 100 ms. The full source table covers 80 to 120 ms, including 94, 95 and 115 ms; the graphic extends the retained guard curve down to 70 ms. The deleted 95 ms sentence has no final ledger entry.

The alarm stage also runs two athlete-preserving generators in `src/af_ports/alarm/dependence/`: a common random sign for all an athlete's starts at a line, and complete donor-athlete blocks matched on start count. Each retains 20,000 replays per championship and the original seeds. The exact two-scheme baseline reuses the existing prefix arrays instead of recalculating them; strict subtract-then-add floating arithmetic and every baseline null count are checked. A 10,000-person bootstrap gives the intraclass-correlation interval. All 23 lines, the 17 with absolute full shift below 10 ms, and both settings' record alarms are enumerated. These are conditional resampling rates, not population error guarantees.

`src/af3_support.py` compares every numerical target from the fixed-limit and dependence handoffs at stored precision, separately from successful execution. Compressed references under `data/af3_references/` are check targets only. `src/af3_paper.py` exports source-selected percentages, ranges, margins 100 minus the four readings, common-test results and documentary wind-method checks. Every printed Fix 3 value now uses the verified rule with normal error SD 2 ms and a review half-width of 4 ms; no printed value is pinned to the older installation calculation. The one command still has 75 stages and ten figures and records its measured wall time in execution.json. All ten figures use the compact layout; their drawing scripts and numerical outputs are listed above.

The final Olympic day-one range uses each start line's own first day, not the whole-championship estimate. The executed alarm records R022548, R022825 and R022945 give 12.0, 17.0 and 11.5 ms fast. Their signed medians agree with the independently calculated timetable replay. The rounded range is about 12 to 17 ms. Section 11 and the Appendix describe the two alarm settings and four resampling schemes; Table 2 compares the start rules and specifies test-error standard deviation and correctly settled reviews.

## Compact paper and supplement

This pin identifies the final short manuscript. The scientific analyses, seeds, simulation sizes and independent checks are retained. The command runs 75 stages. The complete cold parent-layout run took 1385.230 seconds (23.09 minutes), with all 75 stages passing and zero network attempts. Its extreme-limit bootstrap stage took 172.531 seconds (2.88 minutes), including the independent check. Six wording replacements to the manuscript followed; the final ledger and supplement were re-pinned and their evidence and verification stages rerun on those completed scientific outputs.

All ten figures use the compact layout in src/figure_compact.py, applied to this run's plot artists and values. The combined image height is 2,910 pt at 6.5 inches wide; visible text is at least 8 pt. Figure 7 uses the final compact figure layout with separated labels; the other figures use the final compact figure layout. Source footers and the three approved redundant subtitles are removed. The figure-map table above still identifies each data/drawing script; both figure_style.py and figure_af_style.py apply the shared compact layout at saving.

SUPPLEMENT.md preserves the entire Appendix and Table A1 of the long manuscript verbatim, then every removed numeric body sentence or table row, in paper order under its original section. Original section/table references remain historical. In the short paper the former five-fix overview table is removed, old Tables 3/4/5 become 2/3/4, and Table A1 is in the supplement only. The supplement build tool lives outside the release and takes the long and short texts; its input hashes and exact Appendix slice are recorded in data/supplement_provenance.json.

Every supplement numeric occurrence records its metric or documentary classification, expected value, tolerance, scope and original source ID. data/supplement_numbers.csv and supplement_number_report.csv are separate from the main-paper ledger/report. Positions and source fragments are checked by the command; the Appendix bytes are checked against their recorded source hash. External facts remain separate and receive no numerical PASS.

The short-text check recounts strict/primary/upper study codes and the paired coder makeup from inventory.csv, search_audit.csv and second_coding.csv. Only basis=abstract rows enter the 27-study paired comparison; title-only rows are excluded. Unclassified designs add to the primary count for the upper bound, not to the strict count. The study-design judgments themselves remain supplied evidence. Tokyo's illustrative 0.130 s adds the printed integer 30 ms line shift to 0.100 s. The abstract's alarm ranges are selected separately for the printed and frozen settings from the four-scheme outputs.

The retained pin is the final short manuscript. The supplement is rebuilt against that final text.

## Extreme-limit bootstrap and final short-text checks

The limit_bootstrap stage runs immediately after championships. src/limit_bootstrap.py runs the primary 18-championship resampling in src/limit_ci_ports/, seed 20261128, with 2,000 attempted fits per championship (36,000 total), without a timing-based reduction. Athletes are the resampling units where identified; unidentified starts are singleton units. Both original starting vectors are regenerated and CSV-round-tripped before the fits. Nonconverged fits are omitted explicitly, and central 95% percentile endpoints use linear quantiles. The fixed Moscow-minus-Eugene contrast (D001) is separate from the selected 18-championship span (D002). These intervals condition on the fitted distribution model.

The independent.py driver uses its own athlete grouping, initial values, seed 9055282026 and 2,000 draws for each extreme championship. It reads the primary intervals only after its own fits, to check endpoint agreement within 1.5 ms. Primary outputs, omitted-fit counts, timing and the independent check are in limit_bootstrap/. Compressed data/limit_ci_reference.json.gz contains summary comparison targets only, read after computation. Every stored-precision difference is reported; the stage rejects differences above 1e-9 ms and never substitutes reference values. The final cold bootstrap stage took 172.531 seconds, including the independent check; the complete cold command took 1385.230 seconds. execution.json records every stage.

src/af4b_checks.py checks all five detector medians individually (negative means ahead of the 5%-of-peak push mark), the three frozen 15-start/15-ms rule rows and both review endpoints, their printed early-start percentages against the 25/10 setting, alarms at later lines, and the joint three-winner probability. The final-text and supplement ledgers remain separate. The final supplement retains the full earlier Appendix byte for byte and 101 removed numeric body units plus the two expressly requested retained sentences (legal-band counts and the wind-round count), all with original source IDs and audited numeric or documentary classifications. Rule quotations, Technical Rules 16.7 and 19.19, and finish-clock requirements remain external evidence.

The final wording pin follows a complete cold run on its immediate predecessor, then a fresh execution of evidence, paper_evidence and verify on this exact final pin. Analysis code, observation inputs, seeds, replication counts and figure scripts are byte-identical to the cold-tested source. Only manuscript/supplement bindings, their hashes and documentation changed. The final ledger covers 1,827 entries (857 empirical); the supplement covers 1,184 (660 empirical). External facts remain separate. The 31 medal finals are those retained after the one appeal exclusion, and the guard-band passing share refers to starts up to 20 ms early.
