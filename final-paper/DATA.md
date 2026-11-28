# Data dictionary and provenance

All shipped athlete fields contain existing anonymous dataset identifiers. Historical third-party readings are deliberately absent from the source folder and are reconstructed before analysis. No identifying result media are redistributed. The per-file SHA-256s in `data/manifest.json` identify the exact numeric release. Every CSV is read by the reproduction command or documented below as a supplied coding table. Empty fields are missing observations, not zeros. Public competition dates describe events, not analysis-run dates. Seeds are fixed integers.

| Input family | Origin and scope |
|---|---|
| `starts.csv` | Anonymous normalized public championship start release. Includes missing readings and recorded false-start labels; legal modeling requires 0.100–0.300 seconds and excludes false starts/non-starts. |
| `derived/rt_athletes.csv`, `derived/races.csv` | Anonymous modern public results, finishing times, and race metadata. Historical Olympic code 2020 denotes the competition held in 2021. |
| `derived/rt_fiore.csv`, `lanes/historical.csv` | Published historical results and supplied heat-batch reconstruction. Some historical race identifiers are reconstructed batches, not official heat IDs. Deduplication prefers modern public results. |
| `derived/rt_waveform.csv`, `lanes/rt_waveform_lanes.csv` | Derived official published start-record measurements: Ready Time and force-rise onset/detection positions. The recorded Ready Time definition is not published; image-reading uncertainty is not included in race bootstrap intervals. |
| `derived/foreperiods.csv`, `hold_annotations.csv` | Supplied measurements/annotations of public broadcast audio. The original recordings are not included. The command redoes the timing arithmetic and paired selection, not the annotation task. |
| `lanes/official_results.csv`, `lanes/official_rules.csv` | Anonymous published ranks, qualification flags, and advancement rules used for the conditional finishing-time replay. |
| `wind/marks.csv`, `wind/race_metadata.csv` | Public result times, winds, heat metadata, and Q/q flags. The primary wind replay retains only cohorts exactly reproduced on raw time and without boundary ties. |
| `wind/scoring.csv` | Three supplied displayed result-score anchors. These are not a reconstruction of the complete official ranking tables. |
| `fiore2025_params.csv`, `haugen_design.csv` | Supplied published generalized-gamma parameters and simulation-design coding. Parameter/design extraction is a human literature input; quadrature, limits, and simulation are recalculated. |
| `literature/*.csv`, `literature/classifications.json` | Supplied structured 40-study audit and finding classifications, identified by anonymous study IDs and DOI. Exposed-study and rule-direction totals are recalculated; search completeness and coding judgments are not established by execution. |
| `paper_numbers.csv` | Complete positional number/reference ledger for the audited paper snapshot. It contains no prose identifying athletes. The ledger binds occurrences to regenerated metrics, definitions, or explicit external/unbound limits. |

The paper snapshot SHA-256 is recorded in `data/methods_scope.json`. The public package deliberately carries no draft, internal author/reviewer labels, or machine paths.

## Columns

### `data/derived/foreperiods.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| attempt | Start attempt number. |
| attempt_status | Recorded valid/recalled attempt label. |
| foreperiod_s | Measured hold/foreperiod in seconds. |
| qc_flag | Supplied quality-control coding. |
| uncertainty_s | Supplied timing uncertainty in seconds. |

### `data/derived/races.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| comp | Competition type: WCH, OG, or WIC. |
| year | Nominal championship year. |
| event | Event label; distance in meters, H indicates hurdles. |
| sex | M or W. |
| round | PR, R1, R2, SF, F, or other published round label. |
| heat | Heat identifier within round. |
| date | Competition race date. |
| sched_start_local | Published local scheduled start time. |
| timing | Published timing-system category; observational metadata. |

### `data/derived/rt_athletes.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| comp | Competition type: WCH, OG, or WIC. |
| year | Nominal championship year. |
| event | Event label; distance in meters, H indicates hurdles. |
| sex | M or W. |
| round | PR, R1, R2, SF, F, or other published round label. |
| heat | Heat identifier within round. |
| lane | Physical lane number. |
| athlete | Existing anonymous athlete identifier; empty when unavailable. |
| rt_s | Reaction time in seconds. |
| result | Published finishing-time text in seconds or status text. |
| status | Published result/start status. |
| athlete_id | Existing anonymous canonical athlete identifier. |

### `data/derived/rt_fiore.csv`

| Column | Meaning |
|---|---|
| Year | Supplied source-schema Year. Historical labels are retained for normalization. |
| Stage | Supplied source-schema Stage. Historical labels are retained for normalization. |
| TotalTime | Supplied source-schema TotalTime. Historical labels are retained for normalization. |
| ReactionTime | Supplied source-schema ReactionTime. Historical labels are retained for normalization. |
| Gender | Supplied source-schema Gender. Historical labels are retained for normalization. |
| Batch | Supplied source-schema Batch. Historical labels are retained for normalization. |
| Event | Supplied source-schema Event. Historical labels are retained for normalization. |
| comp | Competition type: WCH, OG, or WIC. |
| year | Nominal championship year. |
| event | Event label; distance in meters, H indicates hurdles. |
| sex | M or W. |
| round_guess | Supplied source-schema round guess. Historical labels are retained for normalization. |
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| athlete | Existing anonymous athlete identifier; empty when unavailable. |
| lane | Physical lane number. |

### `data/derived/rt_waveform.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| comp | Competition type: WCH, OG, or WIC. |
| year | Nominal championship year. |
| event | Event label; distance in meters, H indicates hurdles. |
| sex | M or W. |
| round | PR, R1, R2, SF, F, or other published round label. |
| heat | Heat identifier within round. |
| wf_attempt | Published start attempt number. |
| wf_ready_time_s | Recorded Ready Time in seconds. |
| wf_ok | Published record passed the supplied validity screen. |

### `data/fiore2025_params.csv`

| Column | Meaning |
|---|---|
| set | Supplied published-model set; see the numerical model implementation. |
| primary | Supplied published-model primary; see the numerical model implementation. |
| n | Supplied published-model n; see the numerical model implementation. |
| beta0 | Supplied published-model beta0; see the numerical model implementation. |
| gamma0 | Supplied published-model gamma0; see the numerical model implementation. |
| nu | Supplied published-model nu; see the numerical model implementation. |
| tau_v | Supplied published-model tau v; see the numerical model implementation. |
| tau_h | Supplied published-model tau h; see the numerical model implementation. |
| pub_p_lt080 | Supplied published-model pub p lt080; see the numerical model implementation. |
| pub_p_lt090 | Supplied published-model pub p lt090; see the numerical model implementation. |
| pub_p_lt100 | Supplied published-model pub p lt100; see the numerical model implementation. |
| pub_barrier_1e2_s | Supplied published-model pub barrier 1e2 s in seconds. |
| pub_barrier_1e3_s | Supplied published-model pub barrier 1e3 s in seconds. |
| pub_barrier_1e4_s | Supplied published-model pub barrier 1e4 s in seconds. |
| source | Published parameter/design provenance descriptor. |

### `data/haugen_design.csv`

| Column | Meaning |
|---|---|
| subgroup | Supplied simulation-design subgroup. |
| primary | Supplied simulation-design primary. |
| n_champs | Supplied simulation-design n champs. |
| heats_per_champ | Supplied simulation-design heats per champ. |
| starts_per_heat | Supplied simulation-design starts per heat. |
| starts_per_athlete | Supplied simulation-design starts per athlete. |
| hold_mean_s | Supplied simulation-design hold mean s in seconds. |
| hold_lo_s | Supplied simulation-design hold lo s in seconds. |
| hold_hi_s | Supplied simulation-design hold hi s in seconds. |
| truncate | Supplied simulation-design truncate. |
| sd_hold_between_s | Supplied simulation-design sd hold between s in seconds. |
| sd_hold_within_s | Supplied simulation-design sd hold within s in seconds. |
| source | Published parameter/design provenance descriptor. |

### `data/hold_annotations.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| attempt | Start attempt number. |
| attempt_status | Recorded valid/recalled attempt label. |
| t_set_on | Annotated broadcast set-onset timestamp in seconds. |
| t_gun | Annotated broadcast gun timestamp in seconds. |
| clean | Supplied annotation quality flag: 1 is clean. |

### `data/lanes/historical.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| comp | Competition type: WCH, OG, or WIC. |
| year | Nominal championship year. |
| event | Event label; distance in meters, H indicates hurdles. |
| sex | M or W. |
| round | PR, R1, R2, SF, F, or other published round label. |
| heat | Heat identifier within round. |
| lane | Physical lane number. |
| rt_s | Reaction time in seconds. |
| result | Published finishing-time text in seconds or status text. |
| status | Published result/start status. |
| athlete_id | Existing anonymous canonical athlete identifier. |

### `data/lanes/official_results.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| athlete_id | Existing anonymous canonical athlete identifier. |
| lane | Physical lane number. |
| official_rank | Published rank, including published tie resolution. |
| official_order | Published ordering of rows. |
| official_mark | Published finishing mark. |
| qualification | Published Q/q qualification flag. |

### `data/lanes/official_rules.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| rule | Published advancement-rule text. |

### `data/lanes/rt_waveform_lanes.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| lane | Physical lane number. |
| json_status | Derived start-record availability/status. |
| onset_5pct_s | Derived force-rise onset after trigger in seconds. |
| red_minus_onset_ms | Recorded detection line minus derived onset in milliseconds. |

### `data/literature/findings.csv`

| Column | Meaning |
|---|---|
| finding_id | Anonymous literature-finding key. |
| study_id | Anonymous literature-study key. |
| doi | Published article DOI. |
| primary_type | Coded finding family. |
| reported_direction | Coded direction of a published finding. |
| finding_category | Supplied assessability/noise-floor category. |
| n_recoverable_assessable_subcontrasts | Count of recoverable numerical subcontrasts. |
| subcontrast_classes | Supplied classification of recoverable contrasts. |
| nominal_F95_ms | Championship-noise 95% half-width in milliseconds. |

### `data/literature/inventory.csv`

| Column | Meaning |
|---|---|
| study_id | Anonymous literature-study key. |
| year | Nominal championship year. |
| doi | Published article DOI. |
| exposed | Supplied judgment of exposure to championship comparisons. |
| strict_exposed | Supplied strict exposure judgment. |
| upper_bound_exposed | Supplied inclusive exposure judgment. |
| n_findings | Number of coded findings in a study. |
| n_exposed_findings | Number of exposed findings. |
| design_classes | Supplied literature-design classification. |

### `data/literature/rule_changes.csv`

| Column | Meaning |
|---|---|
| finding_id | Anonymous literature-finding key. |
| study_id | Anonymous literature-study key. |
| doi | Published article DOI. |
| reported_direction | Coded direction of a published finding. |

### `data/literature/studies.csv`

| Column | Meaning |
|---|---|
| study_id | Anonymous literature-study key. |
| n_exposed_findings | Number of exposed findings. |
| n_assessable_findings | Number with an assessable numerical contrast. |

### `data/paper_numbers.csv`

| Column | Meaning |
|---|---|
| id | Occurrence-ledger id. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| line | Occurrence-ledger line. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| section | Occurrence-ledger section. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| kind | Occurrence-ledger kind. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| token | Occurrence-ledger token. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| expected | Occurrence-ledger expected. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| metrics | Occurrence-ledger metrics. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| tolerance | Occurrence-ledger tolerance. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| scope | Occurrence-ledger scope. Positions refer to the audited paper; metrics bind to `metrics.csv`. |
| note | Occurrence-ledger note. Positions refer to the audited paper; metrics bind to `metrics.csv`. |

### `data/starts.csv`

| Column | Meaning |
|---|---|
| championship | Competition type plus nominal year. |
| sex | M or W. |
| event | Event label; distance in meters, H indicates hurdles. |
| event_type | flat, hurdles, or 200m model stratum. |
| round | PR, R1, R2, SF, F, or other published round label. |
| heat | Heat identifier within round. |
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| athlete | Existing anonymous athlete identifier; empty when unavailable. |
| date | Competition race date. |
| rt | Recorded reaction time in seconds; empty when unreported. |
| ruling | valid or recorded FS label. |
| start_id | Anonymous unique normalized start identifier. |
| lane | Physical lane number. |

### `data/wind/marks.csv`

| Column | Meaning |
|---|---|
| mark_id | Anonymous unique result-mark key. |
| athlete_id | Existing anonymous canonical athlete identifier. |
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| comp | Competition type: WCH, OG, or WIC. |
| year | Nominal championship year. |
| event | Event label; distance in meters, H indicates hurdles. |
| sex | M or W. |
| round | PR, R1, R2, SF, F, or other published round label. |
| heat | Heat identifier within round. |
| lane | Physical lane number. |
| result | Published finishing-time text in seconds or status text. |
| place | Published finishing place. |
| wind | Published wind in meters/second, positive for tailwind. |
| status | Published result/start status. |
| qual | Q automatic, q time qualifier, or empty. |
| record | Published record annotation. |

### `data/wind/race_metadata.csv`

| Column | Meaning |
|---|---|
| race_id | Anonymous race/heat or reconstructed historical batch key. |
| comp | Competition type: WCH, OG, or WIC. |
| year | Nominal championship year. |
| event | Event label; distance in meters, H indicates hurdles. |
| sex | M or W. |
| round | PR, R1, R2, SF, F, or other published round label. |
| heat | Heat identifier within round. |
| wind | Published wind in meters/second, positive for tailwind. |
| pdf_wind | Wind recovered from the published result PDF in meters/second. |
| date | Competition race date. |
| timing | Published timing-system category; observational metadata. |

### `data/wind/scoring.csv`

| Column | Meaning |
|---|---|
| time_s | Supplied source-schema time s. Historical labels are retained for normalization. |
| wind_mps | Supplied source-schema wind mps. Historical labels are retained for normalization. |
| displayed_points | Supplied source-schema displayed points. Historical labels are retained for normalization. |


## Prospective replay

The replay requires no new identifying data: it reads the same anonymous start records and freshly regenerated field composition, offsets, reference fits and shared calibration-error draws. No section-folder result table is read at runtime. The initial alarm is evaluated only after a completed race; each race uses one preceding snapshot. Histories come only from championships that ended earlier. The prospective model integrates the same extrapolated reference distribution; successful review is a benchmark.

### `data/external_facts.csv`

`line` is the paper line; `kind` distinguishes citation and historical facts; `token` is the reference identifier or printed number; `reason` explains why original external evidence is outside numerical regeneration. No names or manuscript prose are included.

### Replay outputs and review defaults

`prospective/timeline.csv` records the limit and uncertainty interval in force before each race. `alarms.csv` records the first alarm per line and championship. `day1_frozen_decisions.csv` holds each day-one estimate fixed for later dates; it is not the continuously updated timeline. `table_C.csv` separates history-nine, 12 and 18 championship cohorts. `wrong_flags_zero_review_success` retains the moved point limit within unresolved reviews, following the supplied producer; `wrong_flags_current_fallback` instead retains the original 100 ms decision only inside those review intervals. Both use the same bootstrap limits and freshly fitted distributions. `checks/record_lines.py` independently recounts affected starts and alarms using rounded millisecond data and outward integer uncertainty bands; requested decisions and alarm dates/counts are checked against the primary replay.

## Single-paper ledger and equation checks

`data/paper_numbers.csv` binds each numeric/reference occurrence by paper line, character start/end, expected precision and metric key. It has no variant column. `data/external_facts.csv` lists citation/history tokens outside regeneration; `external_statements.json` supplies documentary scope and sources. `audit_scope.json` quotes only sentences requiring qualification. `figure_map.json` maps the single paper's ten figure numbers to scripts and output stems. `equations.json` stores printed constants checked against executed code. Ten equations, including guard/calibration, all three wind formulas and the cause-split identity, receive ten definition checks. The finishing-minus-reaction identity checks algebra, not physical identification.

The framework and nine plots use the final compact figure layout. Displayed values come from fresh models and local anonymous records. Integer recorded limits round half upward; `equations/day_one_rounding.csv` retains the continuous-to-recorded difference.

## Common nine-championship comparison

`comparison/model_scoreboard.csv` aggregates every rule over the identical history-nine population. Fixed-rule model rows read the freshly regenerated field-aware policy integrals; the day-one row reads the online bootstrap replay. All/no-review endpoints use the current 100 ms decision when review cannot settle the case. `prospective/table_C.csv` also retains the moved-limit endpoint as a distinct diagnostic. Early-start passing under an unsettled review uses 100 ms clipped to that review interval, independently checked with uniform-distribution integrals.

`comparison/record_by_policy.csv` and `affected_readings.csv` replay guard, day-one and exact fitted-point-offset calibration on observed starts. There is no observed signal-test replay because no such test was recorded. `alarm_grid.csv` crosses the three minimum-start settings with three minimum-shift settings, retaining the exact median interval and completed-race update rule. `eugene_step_paths.csv` places each cutoff update directly after its completed race and stops at the last observed start on that line; `eugene_decisions.csv` contains anonymous fields read by the enlarged fixes figure. `comparison/figure_values.csv` rounds fresh values to publication precision. The layout comes from the accepted figure release; no frozen comparison or path table is used as a runtime input.

## Calibration uncertainty check

`calibration_check/probabilities.csv` and `gap_comparison.csv` apply the existing calibration probability engine to the same reference distribution and all 18 offsets, first with the original 5,000 shared offset-error draws and then with those errors exactly zero. No fit or figure algorithm changes. The common-reference standardized odds become equal when the offset errors vanish; field counts are a separate quantity.

## Conditional medal replay

`src/medals.py` reads only the existing `data/wind/marks.csv` columns `race_id`, `comp`, `year`, `event`, `sex`, `round`, `lane`, `result`, `place`, and `status`. All required columns are present. The 31 straight finals exclude the appeal-decided final and retain the joint bronze category. Results are treated as rounded upward from `(result - 0.01, result]`, with latent times conditioned on official place order. Unordered joint places are exchangeable. A fixed scrambled Sobol sequence supplies 262,144 draws per final; exact support bounds and two-variable integrals replace sampling where applicable.

`medals/finals.csv` is the anonymous analysis input subset. `per_final.csv` records winner, ordered-medal and medal-set probabilities for three slopes; `summary.csv` sums probabilities and counts finals crossing the 0.5 threshold. The sensitivity count ranges are scenarios, not confidence intervals for expected counts. `facts.json` independently reads the two Olympic lanes, the 200 m winning time and regenerated start-line difference. `sanity_gaps.csv` retains the appeal diagnostic separately: a negative time gap from an appeal is not a comparable bronze-to-next-finisher timing margin. `checks/medals.py` uses standard-library CSV selection, normalized exponential spacings and pairwise category inversions, without importing primary replay helpers. Its 200,000 independent draws per final check all 93 final-by-slope rows; quadrature resolves the exact half-probability case. `medals/independent/validation.json` records the comparison.

## Later-five alarm-grid subset

`comparison/post_eugene_by_line.csv` has all 99 setting-by-championship-by-line cells for the five championships after 2022, including lines without an alarm. It records the first alarm date/race and the observed new legal flags, cleared flags and reviews. `post_eugene_by_championship.csv` aggregates the 45 setting-by-championship cells. Histories still include all championships that ended earlier; only reporting is restricted to the later five. No model or alarm setting is refitted. The existing separate nine-setting check independently reconstructs all 99 line cells.

The report also computes the first-day checkpoint’s index and its calendar-day distance to the hurdles final from `live/table_eugene_detail.csv` and dated `data/starts.csv` records. These verify the repeated opening facts without adding a fit or changing the running-median calculation.

## Added scale, finishing, wind and search data

The finishing and scale analyses use existing files; no finishing-time column was missing. `wind/marks.csv` supplies anonymous athlete/race IDs, event, sex, round, lane, place, result time and qualification; `starts.csv` supplies reaction readings and dates; `wind/race_metadata.csv` supplies winds. Joins use race and lane because athlete identifiers have separate namespaces. One ambiguous finishing identity is excluded from athlete-control analyses and retained in an anonymous exclusion table. `finishing/equation_rows.csv` exports finishing, reaction and their difference in milliseconds. Model-control variance is derived from the fitted fixed-effect design; the all-variation denominator includes it alongside championship, athlete, race and residual variance.

`data/literature/search_flow.csv` has anonymous `record_id` and Boolean `title_screen`, `abstract_screen`, `included` fields. Its 3,135 rows retain the supplied 147-title, 56-abstract and 36-included flow without redistributing author/title metadata. `search_audit.csv` has anonymous study `id`, year, championship count, design classes, exposed/strict/upper/within flags, evidence basis, citation count and supplied `in_original_40` status (`yes`, `likely-match`, `no`). `second_coding.csv` has anonymous `id`, championship count, design, exposure and evidence basis. IDs join the two 36-study tables. `search_queries.csv` records eight supplied query rows and four index names. `SEARCH.md` describes scope; execution does not perform a live search.

`data/literature/protocol-2026-09/audit_protocol.md` is the supplied original protocol, including dated deviations. `audit_screening.csv` preserves all 558 source rows (participant-name mentions in free text are replaced with a neutral omission marker): `decision` selects 40 includes; `stage1`, `reason`, sources, hit count and evidence notes document screening. `audit_studies.csv` is a finding-level table: `study_id` groups findings; `in_primary=yes` gives 40 primary studies, while 12 additional studies belong only to sensitivities. Design, exposure, verification and evidence fields are supplied judgments. Bibliographic author names are publication metadata, not participant identities. The reproduced 558 and 40 are counts, not independent validation of search completeness or prior registration.

`data/wind/figure_final_pairs.csv` stores only display order and anonymous incoming/outgoing mark IDs for the five 100 m final-place comparisons. The figure script verifies these against the freshly regenerated replay and computes all times from local results. `figure_parameters.json` contains layout settings, the stated confidence level and an explicitly external 5 ms photo-finish annotation. This annotation cannot be inferred from rounded hundredths.

`wind_all/` exports round eligibility, per-event counts, changed-place pairs and exact rounding certificates. Time intervals are the preceding 0.01 seconds and true wind is in (published − 0.10, published] m/s, with a common true wind in each heat. `end_of_day/` exports both line and whole-championship calendar-prefix decisions, alarms, record changes and modeled all/no-review endpoints. Its independent check reconstructs medians and binomial intervals from prior dates only. `extension_metrics.csv` binds the new results to the positional ledger.

The main positional ledger audits the final wording. The earlier wording has an archival ledger in the delivery record, not a second paper variant. The exact-offset overview calibration dots are the common reference CDF at 100 ms; uncertainty summaries stay separate.

## Historical data not redistributed

`Data/rxntime.csv` from `github.com/ofiore/Thesis` carries no licence. Following the containing repository's data policy, neither that file nor its source-valued derived tables are shipped here. Third-party material keeps its own terms. The pinned commit is `3cf1db7adebb493f3a5c2e957a1b09cf0986a7cd`; SHA-256 is `5b8d3144a5771e90019ff8283fc4f884ac70577d30193bdcb1047d69f0a607cf`.

Run the parent repository's `python scripts/fetch_third_party.py` from its root, or allow this folder's `python run_all.py` to download the single missing CSV. The first-stage search order is the parent-relative `../data/raw/fiore/rxntime.csv`, then local `data/raw/fiore/rxntime.csv`. `--no-download` stops with instructions if neither exists. Present files are verified before use; an incorrect first-location hash stops rather than falling back.

| Shipped replacement | Columns and meaning |
|---|---|
| `data/keys/fiore_rows.csv` | `fiore_row` is the one-based data-row link; `championship`, `event`, `sex`, `round` are our categorical recodes; `race_id`, `athlete_id`, `lane` are our derived keys. No reaction, result, stage, batch, matching diagnostics or names occur. |
| `data/keys/fiore_starts.csv` | `fiore_row` links the selected source row; `start_id` is our immutable anonymous start identifier. Row order preserves the historical portion of the analysis table. It contains no source measurements or labels. |
| `data/public/starts.csv` | The 4,813 independently sourced modern rows, in their original byte order. Every row matches the modern official-result table by race, lane and reaction time. No 1999–2013 championship row occurs. |
| `data/runtime_manifest.json` | Paths, row counts, sizes and SHA-256s for the three absent reconstructed inputs; no readings or source rows. |

`src/rebuild_inputs.py` reads the verified raw file and these own-column keys, restores the legacy numeric formatting and placeholder conventions, and checks the three reconstructed byte streams before writing. The full 2,805-row `data/derived/rt_fiore.csv`, 1,647-row `data/lanes/historical.csv`, and 6,452-row `data/starts.csv` (including 1,639 historical rows) are ignored and not redistributed. Empty readings, zero placeholders and negative recorded times retain the earlier pipeline's exact handling. The reconstructed headers contain source field names because the analysis needs their schema; those schemas are not source values.

All later analyses read the same byte-identical inputs as the previous scientific release. The published parameter-transcription table `fiore2025_params.csv` is a separate literature input, not copied rows from `rxntime.csv`. Other public-result rows and research coding remain independently sourced as documented above. The manifest distinguishes expected runtime files from shipped files; verify the shipped tree without requiring the runtime files to exist.

`data/literature/search_overlap_links.csv` has 32 one-to-one metadata links: anonymous `search_id`, the original primary-study ordinal `original_study_row`, and Boolean `doi_match`, `study_id_match`, `title_year_match` evidence flags. Primary-study ordinals follow first occurrence of each included study in the supplied original table. Title-only links were checked for the same publication year. The command tabulates the exact-link lower bound, rather than promoting supplied likely-match tags to confirmed identities. Three residual provisional flags are counted separately after the 32 confirmed links; the flags remain supplied identification judgments.

## Medal margins and start-line comparison outputs

No new source observations are shipped for these analyses. `src/medal_margins.py` uses the existing `data/wind/marks.csv` fields race_id, comp, year, event, sex, round, status, result, place and lane. It exports 31 finals, 93 medal-category boundaries, finishers, counts and metrics. Published hundredths are converted exactly to integer milliseconds. The last-medal boundary lies after every joint bronze recipient.

`src/line_shifts.py` uses championship, event, sex, round, race_id, ruling and rt from the runtime-rebuilt `data/starts.csv`. Legal 100–300 ms starts at the modern outdoor and indoor championships produce 26 rows; `outdoor24.csv` selects the eight outdoor championships and their three starts. Each row contains shift_ms, 95% whole-race bootstrap endpoints, matched/unmatched start counts, race and cell counts, reference-pool sizes, and strict beyond5/beyond10 indicators. Outdoor peers are the other seven outdoor championships; indoor peers are the other indoor championship. The women's 100 m hurdles and 100 m share one line. Unmatched event/sex/round cells are listed separately. No reference values or result tables from other analysis runs are packaged as inputs.

The independent program `checks/new_analyses.py` reconstructs the medal boundaries with integers and all 26 point shifts with exact rational arithmetic. `figure_times_values.csv` records 128 displayed or plotted values, their relative output paths, selectors and calculations. The current paper distances use the published final-split speeds described below; older 10 m/s scenario metrics remain explicitly labeled. The 0.005 s photo-finish margin remains supplied external evidence; printed hundredths cannot regenerate it.

## Updated numerical checks and supplied external split facts

`data/external/finish_splits_2017.csv` contains 16 anonymous published rows, eight per sex: mark_id links to the existing own marks, official_place, lane, reaction_s, ten interval columns (`0_10_s` through `90_100_s`) and report_finish_s. These are external measurements transcribed from Table 2.1 of references 25 and 26, physical PDF page 17. `split_sources.json` gives citations, page/table and original report hashes. The reports and identifying media are not shipped. Reaction time is already in the first interval and must not be added again. The run checks exact row sums and all 16 final marks. Mean speed is 10 m divided by the mean final split; the mean of individual reciprocal speeds is also reported. The same printed one-decimal speed and whole-centimetre distances result under either averaging convention.

`wind_rounding/` exports 32 exact pair certificates, all candidate rank-support bounds, per-round guaranteed reassignment lower bounds and metrics. Wind uses the preceding tenth, time the preceding hundredth, with one true wind per heat. `research_randomization/` exports all 60,000 A/B labelings, pooled Welch p values, exact championship randomization p values and six design summaries. Complementary assignments are represented once when group sizes are equal; exact multiplicity two cancels in each tail probability. Every reference includes all 18 championships.

`capture_recapture/` exports the residual supplied flags (not confirmed identities), overlap-32 and overlap-34 sensitivity estimates, Lincoln–Petersen and Chapman points, and population/coverage confidence endpoints. The intervals invert both exact hypergeometric tails at .025 over integer eligible populations. The model assumes independent searches with comparable capture probabilities in a closed population; shared indexes/seeds and uncertain identities are limitations outside these intervals.

`checks/updated_analyses.py` checks 16 exact split sums, both speeds, all four confidence intervals using integer combinations, all 60,000 pooled p values against the separate legacy implementation, 12 direct start-level Welch tests, 10,000 exact one-versus-one randomization p values, and all 32 wind pair envelopes using Decimal arithmetic. The code does not re-establish published observations or coding judgments.


## Wind calibration, rules and new start analyses

No new observations are shipped; validation targets are supplied only for checks, never as calculation inputs. `data/wind/marks.csv` and `race_metadata.csv` supply anonymous athlete/mark/race identifiers, event, championship, sex, round, finishing times, wind and official Q/q labels. Athlete-controlled wind analyses exclude the one identifier with conflicting same-round heats globally, but keep unusually slow OK finishes. Every different-round pair of the same athlete/event/sex/championship is retained. The 100 m prediction evaluates both winds at the pair's common mean time; predictor and observed difference are centered within event/sex/round-transition cells. Calibration intervals use athlete-clustered CR1 covariance and a t critical value; direct wind fits remove athlete/championship/event/sex and event/sex/round effects. Count orientation is positive when observed and predicted time changes have the same sign.

`wind_extended/` contains pairs, direct coefficients and sensitivities; bounded selections when a variant creates a cutoff tie; championship and event counts; descriptive still-air gaps; fixed selected fields for seven rules; two truth models with 10,000 joint draws, count distributions and Monte Carlo errors; wind/start fixed-effect slopes and before/after crossed-ML offsets; and independent validation plus new ledger metrics. The runtime-only starts table supplies legal readings for both `near_limit/` and `start_selection/`; neither output is shipped as source data.

`near_limit/` uses exact decimal strict thresholds and conservative exact 95% risk-ratio bounds from two simultaneous 97.5% Clopper-Pearson intervals for Eugene versus pooled other championships. The optional median comparison instead uses simultaneous bounds for all 18 proportions. These shares are conditional on recorded legal readings, do not infer unseen sub-100 ms starts, and do not account for race or athlete dependence. `start_selection/` retains the isolated pre-Eugene CSV, selection grid, locked choice, chronological histories, all nine test grids, alarms, review readings and every decision as runtime outputs only. The training input contains historical measurements, so it belongs inside the ignored outputs tree and must not be redistributed with the source.

Figure 9 regenerates its 749-pair bin membership, eight means and descriptive t intervals from those outputs; the separate saved calibration interval clusters by athlete. These descriptive bin error bars and clustered slope intervals have different meanings. The new independent check enumerates raw pair identities, recomputes clustered calibration algebra, checks exact legal counts and fixed policy fields, reconciles 10,000-draw means, and verifies the separately implemented default alarm replay. The new wind offset sensitivity uses only the identical eight-meet complete-wind sample and does not replace the primary 18-meet offsets.


`data/methods_scope.json` contains the current manuscript hash, its Section 2.8 sentence and its Table A1 comparison row in the supplement; earlier manuscript statement pins retain their original hash under an explicit archive key. It supplies documentary scope, not observations or independently verified protocol dates. The derived-statement stage uses freshly generated by-event wind counts, corrected favourable-pair counts, unrounded rule simulation means and the nine-setting alarm grid. It checks 5 + 3 = 8 of 13, the whole-percent equivalence of 273/410 and two-thirds, the lowest mean among the four automatic-preserving Table 3 rows, four declared analysis groups with executed outputs, and the middle start-count/shift settings read directly from the default-alarm source.

The disjoint wind exclusion check uses `wind_all/rounds.csv`: excluded rounds without either raw or adjusted boundary ties. Raw-list mismatch counts alone overlap the tie exclusions and are not the appendix's remaining one round.


## Matched-shape, band, counted-share and recorded-split evidence

All four stages read the same runtime-rebuilt `data/starts.csv` and anonymous identities. `shape_evidence/` stores same-event/round matched starts, per-athlete comparisons, percentile shifts, subgroup means, disjoint speed-ranking/comparison histories, centered legal readings, common support cuts and 1,999 whole-race permutations within event/sex/round strata. Matching averages within each reference championship before averaging championships equally. Subgroup estimates average each athlete's differences first. Percentile and subgroup intervals use 20,000 whole-athlete bootstrap draws.

`band_evidence/bands.csv` uses valid 100–300 ms readings, exact rational half-open band membership and conservative exact share-ratio intervals from two simultaneous 97.5% Clopper-Pearson intervals. `count_evidence/` subtracts each donor championship's fitted offset and counts below 100 ms minus the target offset, excluding the target's starts. It exports the male/first-round/flat reference group and all legal starts, their bootstrap intervals, donor support diagnostics and correlations, plus composition-matched policy substitutions. Linked athletes are resampled as clusters; unlinked historical starts are singleton clusters, and linked-athlete-only sensitivities are exported. Fitted offsets stay fixed in that bootstrap.

`split_evidence/field_probabilities.csv` records each included field slot's model probability for 90–100 ms. `probabilities.csv` holds both fitted-offset and zero-offset expected counts and the probabilities of exactly four at the target championship and none at the other eleven. Sex-specific reference distributions and actual event/round composition remain fixed in both calculations. The command evaluates the Poisson expression and an exact independent-start Poisson-binomial calculation.

`data/evidence_targets.json` contains aggregate reference values for executed comparison checks. The calculations read the repository's own observations and generated model outputs; reference values are used by the check after calculation. New per-start tables and all reconstructed historical measurements are generated inside the ignored output tree.

The Table A1 larger-than check compares the freshly fitted shifted-lognormal and shifted-Wald probability ratios to the printed reference 48, using strict inequalities. `derived_statements/validation.json` records both unrounded values and `metrics.csv` exports the two gaps and comparison reference.

Replay order is date, scheduled local time from `data/derived/races.csv`, numeric heat and race ID. Primary code and independent readers load that schedule separately. The named round-and-heat control retains the earlier order for executed comparisons. Timetable numbering includes the scheduled Olympic heat without start rows; that heat supplies no invented readings.

`wording_checks/` checks that all sixteen shape-comparison championships have offsets strictly between the two extreme championships, using the regenerated offsets and centered comparison rows. It also checks the one-in-a-thousand quantile definition, the median over thirteen changed final places and the dashed Figure 7 lines at -20 and +20 ms. These are source/definition checks; they introduce no new fit or observation.

## Review analyses

The one command now runs six additional stages after the existing analyses: `src/attribution.py` (cause split, rule frontier and medals); `src/attribution_check.py` (independent calculations under checks/); `src/alarm_validation.py` (whole-championship alarm calibration and costs); `src/statistical_checks.py` (disjoint athletes, dependence, truncation, missing readings, selection and coding); `src/wind_held_out.py` (held-out wind fits and replays); and `src/lane_validation.py` (source predictions, controls and finishing-time sensitivity). Each creates metrics.csv, validation.json, comparison.csv and per-program timings. src/evidence.py collects all six metric sets. Every seed and replication count is preserved. Numba and llvmlite are additional pinned dependencies, already present in the numerical environment.

The source ports read this repository's loaders/data and this run's fitted objects. No stored output of the original analysis runs is used to calculate an analysis. Compressed values under data/af_references are validation targets only. Stored-precision differences remain explicit FAIL rows in comparison.csv, separate from successful numerical execution; last-bit residuals are not hidden by a tolerance.

The short manuscript ledger is pinned to SHA-256 bad2a3ba2bc8e5a3d84813b6b38199b41641e83d5c1090ccef622e9588ceed7e. The one command has 75 stages, ten figures and ten equation checks, and records its measured wall time in execution.json. execution.json records actual runtime.

The primary alarm result uses source-line-centered pooled races without an additional target-mixture recentering; the recentered calculation remains a sensitivity. The refined direct-normal evaluator supplies the primary attribution frontier. The later Purpose-only refinement is retained separately. The statistical port reads runtime-rebuilt starts.csv in the same source order, rather than retaining another copy of historical third-party values.

The independent attribution check also reconciles source scope. The primary analysis's record table omits two indoor lines because its event-line labels do not match the supplied line-shift labels. That stored table remains reproducible. checks/af_attribution/work/corrected-record-counts.csv includes all 26 lines and retains label-only FS as unchanged. The overlapping numerical decisions agree. Exact and Sobol medal calculations agree to the report's four decimals; their full difference is retained.

The statistical stage now imports the canonical src/lmm.py backend through a small compatibility shim; its former frozen numerical body is AST-identical to that canonical module. A year-range label is metadata, not a numeric metric. Force-coverage membership normalizes the 200 m and indoor line aliases before joining: all eleven measured cells are correctly marked. The five changed Boolean flags remain explicit differences against the original analysis; no slope, interval, seed or replication count changes.

The alarm guard uses the same reproduction-folder perimeter as the repository guard, so the normal repository shutdown receipt is allowed. Both guards deny network access.


## Final figure inputs and manuscript evidence

`figure_values_af.py` reads only this run's attribution frontier, sensitivity, crossing, threshold and medal-share outputs, the existing comparison scoreboard, reference CDF and offsets, and the timetable replay. `figure_attribution.py` draws paper Figure 8; `figure_07.py` draws paper Figure 10 with `figure_eugene.py`. Wind is paper Figure 9. Their CSV exports preserve the figure release's field names and source-row selectors. Date-label coordinates are presentation settings only.

The Figure 8 A curve is 1,000 times [F0(100-alpha) minus F0(100-rho*alpha)]. Its dashed typical reference is the median full under-100 probability across championships, not the residual band. Medal share tau multiplies each parent lane slope. The strict response limit is 100+alpha(1-rho). Every printed signal-test result now uses the same normal-error model. The earlier bounded-accuracy installation calculation remains only as an unprinted historical sensitivity.

`data/paper_evidence.json` supplies selectors and arithmetic operators for the executed `paper_evidence/metrics.csv`, not frozen answers. `data/occurrence_coverage.csv` records every final-text numeric/reference position. The external ledger includes complete rule identifiers, the 2024 finish zero control, source hardware facts, cited findings and sporting history. The rule-check hash identifies documentary provenance; the text or identifying files of other analyses are not packaged.

The source calculation retains all seeds, draws and checks. No replication count is reduced for runtime. The corrected force-coverage normalization marks all eleven measured start-line cells; the five differences against the producing reference are Boolean coverage corrections, not changed slope estimates. Review-only sends three recorded flags and one legal reading to review, while adding no permanent legal flag. The separate Gaussian and bounded-accuracy block-test models must not be conflated.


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
