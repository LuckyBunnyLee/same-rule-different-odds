from pathlib import Path
import os, sys
R = Path(__file__).resolve().parents[1]
for k in ('TEMP', 'TMP', 'TMPDIR'):
    os.environ[k] = os.environ.get('TMPDIR',str(R/'tmp'))
for k in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[k] = '1'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True
import argparse, json, hashlib, time
import numpy as np
import pandas as pd
from scipy import stats
import policy_integrals as B
os.environ['MPLCONFIGDIR'] = os.environ.get('TMPDIR',str(R/'tmp'))
P = ['current', 'guard', 'calibration', 'installation', 'targeted']
NAME = {'current': 'Current rule', 'guard': '15 ms guard', 'calibration': 'Calibration + error', 'installation': 'Installation + review', 'targeted': 'Targeted review alone'}

def csv(p, d):
    with p.open('x', encoding='utf-8', newline='') as f:
        d.to_csv(f, index=False, lineterminator='\n')

def js(p, d):
    with p.open('x', encoding='utf-8') as f:
        json.dump(d, f, indent=2)
        f.write('\n')

def run(out, n, seed):
    started = time.monotonic()
    out.mkdir(parents=True, exist_ok=False)
    (out / 'tables').mkdir()
    (out / 'figures').mkdir()
    raw = pd.read_csv(R / 'data/starts.csv', keep_default_na=False)
    raw['year'] = raw.championship.str.extract('(\\d{4})').astype(int)
    raw = B.composition_fit(raw, out)
    off = pd.read_csv(Path(os.environ['REPRO_OUTPUT_DIR']) / 'model/offsets.csv').set_index('championship')
    ref = json.loads((Path(os.environ['REPRO_OUTPUT_DIR']) / 'model/reference.json').read_text())
    g = 1.645 * json.loads((Path(os.environ['REPRO_OUTPUT_DIR']) / 'model/model.json').read_text())['u']
    pred = B.prediction(raw, off, ref, out)
    era = sorted(raw[raw.year >= 2010].championship.unique())
    all_champs = list(off.index)
    cohorts = {'2010_onward_12': era, 'all_18': all_champs}
    rng = np.random.default_rng(seed)
    delta = rng.normal(size=(n, 18)) * off.se.to_numpy()[None, :]
    measurement_error = rng.uniform(-2, 2, (n, 18))
    with (out / 'shared_errors_d.npz').open('xb') as f:
        np.savez_compressed(f, calibration_error=delta, check_error=measurement_error)
    rows = []
    stake_rows = []
    std_risks = {}
    saved = {}
    for setting, fixed in [('actual', None), ('all_Eugene', float(off.loc['WCH2022', 'offset'])), ('all_Tokyo2025', float(off.loc['WCH2025', 'offset']))]:
        for policy in P:
            std_risks[setting, policy] = []
            for ci, champ in enumerate(all_champs):
                field = raw[raw.championship == champ]
                o = float(off.loc[champ, 'offset']) if fixed is None else fixed
                se = float(off.loc[champ, 'se'])
                estimate = o + delta[:, ci]
                m = o + measurement_error[:, ci]
                std = B.probabilities(policy, ref['M_exgauss']['params'], o, o, estimate, se, m, g)
                std_risks[setting, policy].append(np.broadcast_to(std['wrong'], (n,)))
                values = {k: np.zeros(n) for k in ['wrong', 'review', 'sf', 'final', 'at_risk', 'wrong0', 'wrong50']}
                for (sex, comp), cell in field.groupby(['sex', 'composition_ms']):
                    v = B.probabilities(policy, ref[sex + '_exgauss']['params'], o + comp, o, estimate, se, m, g)
                    values['wrong'] += len(cell) * v['wrong']
                    values['review'] += len(cell) * v['review']
                    values['sf'] += int((cell['round'] == 'SF').sum()) * v['wrong']
                    values['final'] += int((cell['round'] == 'F').sum()) * v['wrong']
                    values['at_risk'] += len(cell) * v['at_risk_review']
                    values['wrong0'] += len(cell) * v['wrong_unresolved']
                    values['wrong50'] += len(cell) * v['wrong_50']
                final_log = np.zeros(n)
                winner_log = np.zeros(n)
                winner_sum = np.zeros(n)
                affected_final_sum = np.zeros(n)
                medal_sum = np.zeros(n)
                nf = 0
                for race, cell in field[field['round'] == 'F'].groupby('race_id'):
                    log_no_flag = np.zeros(n)
                    candidate = np.zeros(n)
                    for (sex, comp), sub in cell.groupby(['sex', 'composition_ms']):
                        v = B.probabilities(policy, ref[sex + '_exgauss']['params'], o + comp, o, estimate, se, m, g)
                        risk = np.broadcast_to(v['wrong'], (n,))
                        log_no_flag += len(sub) * np.log1p(-risk)
                        candidate += len(sub) * risk / len(cell)
                    final_log += log_no_flag
                    winner_log += np.log1p(-candidate)
                    winner_sum += candidate
                    medal_sum += min(3, len(cell)) * candidate
                    affected_final_sum += -np.expm1(log_no_flag)
                    nf += 1
                anyfinal = -np.expm1(final_log)
                anywinner = -np.expm1(winner_log)
                sr = dict(setting=setting, policy=policy, championship=champ, final_races=nf, any_legitimate_finalist_flagged_pct=100 * float(anyfinal.mean()), any_would_be_final_winner_flagged_pct=100 * float(anywinner.mean()), winner_flagged_per_final_pct=100 * float(winner_sum.mean() / nf), winner_flagged_given_affected_final_pct=100 * float(winner_sum.mean() / affected_final_sum.mean()) if affected_final_sum.mean() > 0 else 0, any_winner_flagged_given_any_finalist_flagged_pct=100 * float(anywinner.mean() / anyfinal.mean()) if anyfinal.mean() > 0 else 0, expected_medal_opportunities_lost=float(medal_sum.mean()), expected_winner_opportunities_lost=float(winner_sum.mean()))
                for key, a in [('any_final', anyfinal), ('any_winner', anywinner)]:
                    sr[key + '_draw_low_pct'], sr[key + '_draw_high_pct'] = map(float, 100 * np.quantile(a, [0.025, 0.975]))
                stake_rows.append(sr)
                row = dict(setting=setting, policy=policy, championship=champ, field=len(field), assigned_offset=o, wrong_flags=float(values['wrong'].mean()), reviews=float(values['review'].mean()), semifinalists_flagged=float(values['sf'].mean()), finalists_flagged=float(values['final'].mean()), early_starts_passing_pct=100 * float(np.mean(std['invalid_retained'])), early_starts_pending_pct=100 * float(np.mean(std['invalid_review'])), wrong_flags_0_review_success=float(values['wrong0'].mean()), wrong_flags_50_review_success=float(values['wrong50'].mean()), queued_legitimate_flags=float(values['at_risk'].mean()))
                rows.append(row)
                saved[setting, policy, champ] = {k: v for k, v in values.items()}
            print('Completed', setting, policy, flush=True)
    detail = pd.DataFrame(rows)
    stakes = pd.DataFrame(stake_rows)
    csv(out / 'tables/solutions_by_championship_d.csv', detail)
    csv(out / 'tables/stakes_by_championship_d.csv', stakes)
    scores = []
    stake_summary = []
    for cohort, cs in cohorts.items():
        ix = [all_champs.index(c) for c in cs]
        for setting in ['actual', 'all_Eugene', 'all_Tokyo2025']:
            for policy in P:
                a = detail[(detail.setting == setting) & (detail.policy == policy) & detail.championship.isin(cs)]
                risk = np.column_stack(std_risks[setting, policy])[:, ix]
                odds = B.odds(risk)
                spread = odds.max(axis=1) / np.median(odds, axis=1)
                score = dict(cohort=cohort, championships=len(cs), setting=setting, policy=policy, solution=NAME[policy], wrong_flags_per_championship=float(a.wrong_flags.mean()), total_wrong_flags=float(a.wrong_flags.sum()), legitimate_semifinalists_flagged=float(a.semifinalists_flagged.sum()), legitimate_finalists_flagged=float(a.finalists_flagged.sum()), worst_to_median_odds=float(np.median(spread)), worst_to_median_draw_low=float(np.quantile(spread, 0.025)), worst_to_median_draw_high=float(np.quantile(spread, 0.975)), early_starts_passing_pct=float(a.early_starts_passing_pct.mean()), reviews_per_championship=float(a.reviews.mean()), physical_checks_per_championship=1 if policy == 'installation' else 0, offset_estimates_per_championship=1 if policy in ['calibration', 'installation', 'targeted'] else 0, wrong_flags_0_review_success_per_championship=float(a.wrong_flags_0_review_success.mean()), wrong_flags_50_review_success_per_championship=float(a.wrong_flags_50_review_success.mean()))
                scores.append(score)
                st = stakes[(stakes.setting == setting) & (stakes.policy == policy) & stakes.championship.isin(cs)]
                stake_summary.append(dict(cohort=cohort, setting=setting, policy=policy, solution=NAME[policy], any_legitimate_finalist_flagged_pct=float(st.any_legitimate_finalist_flagged_pct.mean()), any_would_be_final_winner_flagged_pct=float(st.any_would_be_final_winner_flagged_pct.mean()), winner_flagged_per_final_pct=float(st.winner_flagged_per_final_pct.mean()), winner_flagged_given_affected_final_pct=float(st.winner_flagged_given_affected_final_pct.mean()), expected_medal_opportunities_lost=float(st.expected_medal_opportunities_lost.mean())))
    score = pd.DataFrame(scores)
    ss = pd.DataFrame(stake_summary)
    csv(out / 'tables/corrected_scoreboard_d.csv', score)
    csv(out / 'tables/stakes_cohort_average_d.csv', ss)
    csv(out / 'tables/paper_scoreboard_d.csv', score[score.setting == 'actual'])
    csv(out / 'tables/Eugene_field_stakes_d.csv', stakes[stakes.championship == 'WCH2022'])
    js(out / 'summary.json', dict(guard_ms=g, cohorts={k: len(v) for k, v in cohorts.items()}, draws=n, seed=seed))
    print('PASS: corrected raw-model scoreboard, conditional championship stakes, supersession audit and d figures.', flush=True)
if __name__ == '__main__':
    run(Path(os.environ['REPRO_OUTPUT_DIR']) / 'impact', 5000, 20261127)
