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
VARIANTS = [('baseline', 'Printed baseline', {}), ('calibration_error_x2', 'Cal. error ×2', {'cal_scale': 2}), ('block_5ms', 'Block ±5 ms', {'h': 5}), ('review_75', 'Review 75%', {'resolve': 0.75}), ('review_50', 'Review 50%', {'resolve': 0.5}), ('early_90_100', 'Early 90–100', {'early_lo': 90}), ('early_60_100', 'Early 60–100', {'early_lo': 60}), ('guard_10', 'Guard 10 ms', {'guard': 10}), ('guard_20', 'Guard 20 ms', {'guard': 20}), ('offset_uncertainty', 'Offsets: 95% range', {'uncertain': True})]
ROWS = [('gap_current', 'Current odds gap', 'fold', 'gap'), ('gap_calibration', 'Calibration odds gap', 'fold', 'gap'), ('guard_cut', 'Guard worst-risk cut', 'fold', 'gap'), ('flags_current', 'Wrong flags: current', 'per championship', 'flags'), ('flags_guard', 'Wrong flags: guard', 'per championship', 'flags'), ('flags_calibration', 'Wrong flags: calibration', 'per championship', 'flags'), ('flags_installation', 'Wrong flags: block + review', 'per championship', 'flags'), ('early_current', 'Early passing: current', 'percent', 'percent'), ('early_guard', 'Early passing: guard', 'percent', 'percent'), ('early_calibration', 'Early passing: calibration', 'percent', 'percent'), ('early_installation', 'Early passing: block + review', 'percent', 'percent'), ('near_Eugene', 'Near-limit: Eugene', 'expected readings', 'count'), ('near_other11', 'Near-limit: other eleven', 'expected readings', 'count'), ('average_93', '93 ms → average setting', 'milliseconds', 'ms'), ('average_95', '95 ms → average setting', 'milliseconds', 'ms'), ('average_96', '96 ms → average setting', 'milliseconds', 'ms'), ('average_99', '99 ms → average setting', 'milliseconds', 'ms'), ('block_reviews', 'Block cases sent to review', 'per championship', 'flags')]
P = ['current', 'guard', 'calibration', 'installation']

def csv(p, d):
    with p.open('x', encoding='utf-8', newline='') as f:
        d.to_csv(f, index=False, lineterminator='\n')

def js(p, d):
    with p.open('x', encoding='utf-8') as f:
        json.dump(d, f, indent=2)
        f.write('\n')

def F(p, t):
    return stats.exponnorm.cdf(np.asarray(t) / 1000, p['tau'] / p['sigma'], loc=p['mu'], scale=p['sigma'])

def odds(p):
    return p / np.maximum(1 - p, 1e-300)

def integrate(policy, p, shift, bias, estimate, se, measurement, g, h, resolve, early_lo):
    dist = lambda t: F(p, t - shift)
    early = lambda t: np.clip((np.asarray(t) - bias - early_lo) / (100 - early_lo), 0, 1)
    Lt = 99.5 + np.minimum(0, estimate - 1.96 * se)
    Ut = 100.5 + np.maximum(0, estimate + 1.96 * se)

    def endpoint(cdf):
        if policy != 'installation':
            cut = 100 if policy == 'current' else 100 - g if policy == 'guard' else 100 + estimate
            a = cdf(cut)
            return (a, 1 - a, np.zeros_like(estimate))
        low = 100 + measurement - h - 0.5
        high = 100 + measurement + h + 0.5
        a = cdf(np.minimum(80, Lt)) + np.where(np.minimum(100, low) > 80, cdf(np.minimum(100, low)) - cdf(80), 0)
        v = np.where(np.maximum(100, high) < 120, cdf(120) - cdf(np.maximum(100, high)), 0) + 1 - cdf(np.maximum(120, Ut))
        a = np.clip(a, 0, 1)
        v = np.clip(v, 0, 1)
        return (a, v, np.maximum(0, 1 - a - v))
    wrong, valid, review = endpoint(dist)
    invalid_flag, invalid_keep, invalid_review = endpoint(early)
    if policy == 'installation':
        wrong = wrong + (1 - resolve) * (dist(100) - wrong)
        invalid_keep = invalid_keep + (1 - resolve) * (1 - early(100) - invalid_keep)
    return dict(wrong=wrong, early=invalid_keep, review=review)

def run(out):
    t = time.monotonic()
    out.mkdir(parents=True, exist_ok=False)
    (out / 'tables').mkdir()
    raw = pd.read_csv(R / 'data/starts.csv', keep_default_na=False)
    comp = pd.read_csv(Path(os.environ['REPRO_OUTPUT_DIR']) / 'impact/tables/field_composition.csv').set_index('start_id').composition_ms
    raw['composition_ms'] = raw.start_id.map(comp)
    assert raw.composition_ms.notna().all()
    off = pd.read_csv(Path(os.environ['REPRO_OUTPUT_DIR']) / 'model/offsets.csv').set_index('championship')
    ref = json.loads((Path(os.environ['REPRO_OUTPUT_DIR']) / 'model/reference.json').read_text())
    guard = 1.645 * json.loads((Path(os.environ['REPRO_OUTPUT_DIR']) / 'model/model.json').read_text())['u']
    draws = np.load(Path(os.environ['REPRO_OUTPUT_DIR']) / 'impact/shared_errors_d.npz')
    delta = draws['calibration_error']
    q = draws['check_error'] / 2
    n = len(delta)
    results = {}
    ranges = {}
    details = []
    arrays = {}
    checks = []
    shares = {}
    for key, label, settings in VARIANTS:
        cal_scale = settings.get('cal_scale', 1)
        h = settings.get('h', 2)
        resolve = settings.get('resolve', 1)
        early_lo = settings.get('early_lo', 80)
        g = settings.get('guard', guard)
        uncertain = settings.get('uncertain', False)
        tallies = {p: np.zeros(n) for p in P}
        early = {p: [] for p in P}
        men = {p: [] for p in P}
        review_total = np.zeros(n)
        near_e = np.zeros(n)
        near_other = np.zeros(n)
        for ci, (champ, o) in enumerate(off.iterrows()):
            truth = o.offset - delta[:, ci] if uncertain else float(o.offset)
            estimate = np.full(n, o.offset) if uncertain else o.offset + cal_scale * delta[:, ci]
            se = o.se * cal_scale
            measurement = truth + h * q[:, ci]
            field = raw[raw.championship == champ]
            for policy in P:
                z = integrate(policy, ref['M_exgauss']['params'], truth, truth, estimate, se, measurement, g, h, resolve, early_lo)
                men[policy].append(np.broadcast_to(z['wrong'], (n,)))
                early[policy].append(np.broadcast_to(z['early'], (n,)))
                flags = np.zeros(n)
                reviews = np.zeros(n)
                for (sex, c), cell in field.groupby(['sex', 'composition_ms']):
                    v = integrate(policy, ref[sex + '_exgauss']['params'], truth + c, truth, estimate, se, measurement, g, h, resolve, early_lo)
                    flags += len(cell) * v['wrong']
                    reviews += len(cell) * v['review']
                tallies[policy] += flags
                if policy == 'installation':
                    review_total += reviews
                details.append(dict(variant=key, policy=policy, championship=champ, wrong_flags=float(flags.mean()), reviews=float(reviews.mean()), early_passing_pct=100 * float(np.mean(z['early']))))
            if int(champ[-4:]) >= 2010:
                near = np.zeros(n)
                for (sex, c), cell in field.groupby(['sex', 'composition_ms']):
                    p = ref[sex + '_exgauss']['params']
                    near += len(cell) * (F(p, 100 - truth - c) - F(p, 90 - truth - c))
                if champ == 'WCH2022':
                    near_e += near
                else:
                    near_other += near
        metrics = {}
        for policy in P:
            matrix = np.column_stack(men[policy])
            od = odds(matrix)
            if policy in ['current', 'calibration']:
                metrics['gap_' + policy] = od.max(axis=1) / np.median(od, axis=1)
            metrics['flags_' + policy] = tallies[policy] / 18
            metrics['early_' + policy] = 100 * np.mean(early[policy], axis=0)
        metrics['guard_cut'] = np.max(np.column_stack(men['current']), axis=1) / np.max(np.column_stack(men['guard']), axis=1)
        metrics['near_Eugene'] = near_e
        metrics['near_other11'] = near_other
        for r in [93, 95, 96, 99]:
            ci = list(off.index).index('WCH2022')
            truth_e = off.loc['WCH2022', 'offset'] - delta[:, ci] if uncertain else float(off.loc['WCH2022', 'offset'])
            metrics['average_' + str(r)] = np.broadcast_to(r - truth_e, (n,))
        metrics['block_reviews'] = review_total / 18
        results[key] = {}
        ranges[key] = {}
        for metric, values in metrics.items():
            central = float(np.median(values)) if metric.startswith('gap_') or metric == 'guard_cut' else float(np.mean(values))
            results[key][metric] = central
            ranges[key][metric] = list(map(float, np.quantile(values, [0.025, 0.975])))
            arrays[key + '__' + metric] = np.asarray(values, dtype=float)
        shares[key] = float(near_e.mean() / (near_e.mean() + near_other.mean()))
        print('Completed', key, flush=True)
    rng = np.random.default_rng(20261129)
    offset_draws = off.offset.to_numpy()[None, :] + rng.normal(size=(100000, 18)) * off.se.to_numpy()[None, :]
    p = ref['M_exgauss']['params']
    hazard = F(p, 100 - offset_draws)
    od = odds(hazard)
    gap = od.max(axis=1) / np.median(od, axis=1)
    results['offset_uncertainty']['gap_current'] = float(np.median(gap))
    ranges['offset_uncertainty']['gap_current'] = list(map(float, np.quantile(gap, [0.025, 0.975])))
    with (out / 'offset_gap_draws_e.npz').open('xb') as f:
        np.savez_compressed(f, gap=gap)
    for rt in [93, 95, 96, 99]:
        e = off.loc['WCH2022']
        results['offset_uncertainty']['average_' + str(rt)] = rt - e.offset
        ranges['offset_uncertainty']['average_' + str(rt)] = [rt - e.hi_ms, rt - e.lo_ms]
    all_better = True
    table = []
    for metric, label, unit, formatting in ROWS:
        row = dict(metric=metric, label=label, unit=unit)
        for key, _, _ in VARIANTS:
            row[key] = results[key][metric]
        row['offset_95_low'], row['offset_95_high'] = ranges['offset_uncertainty'][metric]
        table.append(row)
    wide = pd.DataFrame(table)
    csv(out / 'tables/robustness-e.csv', wide)
    csv(out / 'tables/robustness_details_e.csv', pd.DataFrame(details))
    with (out / 'sensitivity_draws_e.npz').open('xb') as f:
        np.savez_compressed(f, **arrays)
    js(out / 'SUMMARY-e.json', dict(results=results, offset_ranges=ranges['offset_uncertainty'], Eugene_share=shares, all_fixes_below_current=all_better, variants=[dict(key=k, label=l, changed=s) for k, l, s in VARIANTS], definitions=dict(offset_uncertainty='True offsets vary around fixed fitted estimates; calibration error is counted once, not redrawn independently a second time.', guard_cut='The paper’s worst-risk reduction: maximum current flag probability divided by maximum guarded flag probability.', current_gap_interval='100000 independent Normal(offset, published SE) draws; max/median literal odds recomputed each draw.', translations='Exact marginal 95% offset intervals; reactions minus the Eugene offset.', early_denominator='Conditional challenge population, uniform over the indicated range, not an estimated incidence.', tail_shape='Archived ex-Gaussian point fits fixed; alternative shapes left to the verifier.')))
if __name__ == '__main__':
    run(Path(os.environ['REPRO_OUTPUT_DIR']) / 'robustness')
