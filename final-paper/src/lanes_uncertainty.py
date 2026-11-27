from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats, optimize, special
ROOT = Path(__file__).resolve().parents[1]

def augment():
    T = Path(__import__('os').environ['REPRO_OUTPUT_DIR']) / 'lanes'
    rng = np.random.default_rng(20261127)
    d = pd.read_csv(ROOT / 'data/derived/rt_athletes.csv')
    d['champ'] = d.comp + d.year.astype(str)
    d['rt_ms'] = 1000 * d.rt_s
    d = d[d.rt_ms.between(100, 300) & ~d.status.isin(['FS', 'DNS'])]
    t = d[d.champ.eq('WCH2025') & d.event.isin(['100m', '100mH'])]
    dl = pd.read_csv(T / 'lane_delays.csv')
    sourceboot = pd.read_csv(T / 'source_bootstrap.csv')
    odds = []
    for label in ['source', 'source_loudness']:
        m = t[t.sex.eq('M') & t.event.eq('100m')].copy()
        groups = [a for _, a in m.groupby('race_id')]
        sb = sourceboot[sourceboot.model.eq(label)]
        pars = pd.read_csv(T / 'tail_model_parameters.csv')
        pars = pars[pars.model.eq(label)].iloc[0]
        initial = [pars.mu_ms, np.log(pars.sigma_ms), np.log(pars.tau_ms)]
        for b in range(300):
            a = pd.concat([groups[k] for k in rng.integers(0, len(groups), len(groups))])
            delays = sb.iloc[b][[f'L{k}' for k in range(1, 10)]].to_numpy(float)
            delta = delays[a.lane.to_numpy(int) - 1]
            yy = a.rt_ms.to_numpy() - delta
            cut = 100 - delta

            def fun(th):
                mu, ls, lt = th
                ss = np.exp(ls)
                tt = np.exp(lt)
                z = (yy - mu) / ss
                zz = (cut - mu) / ss
                ratio = ss / tt
                lp = -lt + (mu - yy) / tt + 0.5 * ratio * ratio + special.log_ndtr(z - ratio)
                lsf = np.logaddexp(special.log_ndtr(-zz), (mu - cut) / tt + 0.5 * ratio * ratio + special.log_ndtr(zz - ratio))
                return -np.sum(lp - lsf)
            fit = optimize.minimize(fun, initial, method='L-BFGS-B', bounds=[(50, 220), (np.log(2), np.log(80)), (np.log(0.1), np.log(150))])
            mu, ls, lt = fit.x
            ss = np.exp(ls)
            tt = np.exp(lt)
            q = stats.exponnorm.ppf(0.001, tt / ss, loc=mu, scale=ss)
            for lane in [2, 9]:
                p = stats.exponnorm.cdf(100 - delays[lane - 1], tt / ss, loc=mu, scale=ss)
                odds.append({'model': label, 'replicate': b, 'lane': lane, 'converged': fit.success, 'p_sub100': p, 'limit_1_in_1000_ms': q + delays[lane - 1]})
            if (b + 1) % 100 == 0:
                print(f'{label}: {b + 1}/300 tail bootstrap fits complete.', flush=True)
    bb = pd.DataFrame(odds)
    bb.to_csv(T / 'tail_bootstrap.csv', index=False, float_format='%.10g')
    rows = []
    for (lab, lane), a in bb.groupby(['model', 'lane']):
        rows.append({'model': lab, 'lane': lane, 'p_lo': a.p_sub100.quantile(0.025), 'p_hi': a.p_sub100.quantile(0.975), 'limit_lo': a.limit_1_in_1000_ms.quantile(0.025), 'limit_hi': a.limit_1_in_1000_ms.quantile(0.975), 'n_boot': len(a), 'converged': int(a.converged.sum())})
    pd.DataFrame(rows).to_csv(T / 'tail_uncertainty.csv', index=False, float_format='%.10g')
    f = pd.read_csv(T / 'finish_adjustments.csv')
    rules = pd.read_csv(T / 'qualification_rules.csv')
    official = pd.read_csv(ROOT / 'data/lanes/official_results.csv').fillna({'qualification': ''})
    f = f.merge(official[['race_id', 'athlete_id', 'qualification']], on=['race_id', 'athlete_id'], how='left')
    out = []
    for _, rule in rules.iterrows():
        a = f[f.model.eq(rule.model) & f.event.eq(rule.event) & f.sex.eq(rule.sex) & f['round'].eq(rule['round'])].copy()
        k = int(rule.auto_places)
        nq = int(rule.q_slots)
        remain = a[a.new_rank > k].sort_values('adjusted_s')
        last = remain.iloc[nq - 1]
        first = remain.iloc[nq]
        out.append({'model': rule.model, 'event': rule.event, 'sex': rule.sex, 'round': rule['round'], 'last_q_id': last.athlete_id, 'first_out_id': first.athlete_id, 'last_q_adjusted_s': last.adjusted_s, 'first_out_adjusted_s': first.adjusted_s, 'gap_ms': (first.adjusted_s - last.adjusted_s) * 1000, 'q_cutoff_resolved_by_hundredths': first.adjusted_s - last.adjusted_s > 0.01})
    pd.DataFrame(out).to_csv(T / 'q_cutoff_margins.csv', index=False, float_format='%.10g')
    a = t[t.athlete_id.notna()].copy()
    X = np.column_stack([pd.get_dummies(a.race_id, dtype=float), pd.get_dummies(a.athlete_id, dtype=float)])
    Z = np.column_stack([a.rt_ms, a.lane])
    residual = Z - X @ np.linalg.lstsq(X, Z, rcond=1e-09)[0]
    x = residual[:, 1]
    y = residual[:, 0]
    beta = x @ y / (x @ x)
    e = y - beta * x
    g = pd.factorize(a.athlete_id)[0]
    scores = np.bincount(g, weights=x * e)
    G = len(scores)
    se = np.sqrt(np.sum(scores * scores) / (x @ x) ** 2 * G / (G - 1))
    pd.DataFrame([{'n': len(a), 'athletes': G, 'races': a.race_id.nunique(), 'b': beta, 'se_athlete_cluster': se, 'lo': beta - stats.t.ppf(0.975, G - 1) * se, 'hi': beta + stats.t.ppf(0.975, G - 1) * se}]).to_csv(T / 'two_way_FE_slope.csv', index=False, float_format='%.10g')
    print('Tail uncertainty, official q margins, and two-way fixed-effect slope generated.', flush=True)
if __name__ == '__main__':
    augment()
