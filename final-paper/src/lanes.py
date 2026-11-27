from pathlib import Path
import os, sys
ROOT = Path(__file__).resolve().parents[1]
for key in ('TEMP', 'TMP', 'TMPDIR', 'MPLCONFIGDIR'):
    os.environ[key] = os.environ.get('TMPDIR',str(ROOT/'tmp'))
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import json, hashlib, itertools
import re
import numpy as np
import pandas as pd
from scipy import optimize, stats
import matplotlib
matplotlib.use('Agg')
matplotlib.rcParams['svg.hashsalt']='reproduction'
import matplotlib.pyplot as plt
from lmm import fit_lmm
OUT = Path(os.environ['REPRO_OUTPUT_DIR']) / 'lanes'
OUT.mkdir(exist_ok=True)
FIG = OUT / 'figures'
FIG.mkdir(exist_ok=True)
RNG = np.random.default_rng(20261126)
LINE = {'100m': '100m_line', '100mH': '100m_line', '110mH': '110mH_line', '200m': '200m_stagger', '60m': '60m_line', '60mH': '60m_line'}

def save(df, name):
    df.to_csv(OUT / (name + '.csv'), index=False, float_format='%.10g')

def say(s):
    print(s, flush=True)

def codes_for(d, key='race_id'):
    return pd.factorize(d[key], sort=True)[0]

def center(a, g):
    a = np.asarray(a, float)
    g = np.asarray(g)
    if a.ndim == 2:
        return np.column_stack([center(a[:, k], g) for k in range(a.shape[1])])
    return a - (np.bincount(g, weights=a) / np.bincount(g))[g]

def slope(d, y='rt_ms', key='race_id', boot=3000):
    d = d.dropna(subset=['lane', y, key]).copy()
    if key == 'athlete_id':
        d = d[d.groupby(key)[key].transform('size').ge(2)]
        d = d[d.groupby(key).lane.transform('nunique').gt(1)]
    g = codes_for(d, key)
    x = center(d.lane, g)
    yy = center(d[y], g)
    xx = x @ x
    if len(d) < 3 or xx < 1e-10:
        return {'n': len(d), 'groups': len(set(g)), 'b': np.nan}
    b = x @ yy / xx
    e = yy - b * x
    dof = max(1, len(d) - len(set(g)) - 1)
    se = np.sqrt(e @ e / dof / xx)
    se_recount = np.sqrt(e @ e / (len(d) - 2) / xx)
    score = np.bincount(g, weights=x * e)
    G = len(score)
    n = len(d)
    sec = np.sqrt(np.sum(score ** 2) / xx ** 2 * G / max(1, G - 1) * (n - 1) / dof)
    crit = stats.t.ppf(0.975, G - 1)
    sx = np.bincount(g, weights=x * x)
    sy = np.bincount(g, weights=x * yy)
    inds = RNG.integers(0, G, (boot, G))
    den = sx[inds].sum(1)
    bs = sy[inds].sum(1) / np.maximum(den, 1e-12)
    return {'n': n, 'groups': G, 'b': b, 'se_recount': se_recount, 'lo_recount': b - 1.96 * se_recount, 'hi_recount': b + 1.96 * se_recount, 'se_ols': se, 'lo_ols': b - 1.96 * se, 'hi_ols': b + 1.96 * se, 'se_cluster': sec, 'lo_cluster': b - crit * sec, 'hi_cluster': b + crit * sec, 'lo_boot': np.quantile(bs, 0.025), 'hi_boot': np.quantile(bs, 0.975)}

def acoustic(lanes, theta, loud=False):
    d = np.hypot((np.asarray(lanes) - 0.5) * 1.22 - theta[0], theta[1])
    return 1000 * d / 343 + (theta[2] * 20 * np.log10(d) if loud else 0)

def fit_source(d, y='rt_ms', loud=False, weights=None, starts=None):
    g = codes_for(d)
    yy = center(d[y], g)
    lanes = d.lane.to_numpy()
    if weights is None:
        weights = np.ones(len(d))
    sw = np.sqrt(weights)
    bounds = ([-30, 0.25, 0], [40, 100, 20]) if loud else ([-30, 0.25], [40, 100])
    if starts is None:
        starts = [[s, z] + ([0.5] if loud else []) for s in (-5, 2, 5, 9, 15) for z in (0.25, 3, 15)]
    best = None
    for start in starts:
        f = optimize.least_squares(lambda th: sw * (center(acoustic(lanes, th, loud), g) - yy), np.clip(start, bounds[0], bounds[1]), bounds=bounds, max_nfev=500, ftol=1e-09, xtol=1e-09, gtol=1e-08)
        if best is None or f.cost < best.cost:
            best = f
    return (best.x, 2 * best.cost, center(acoustic(lanes, best.x, loud), g))

def main():
    d = pd.read_csv(ROOT / 'data/derived/rt_athletes.csv')
    hist = pd.read_csv(ROOT / 'data/lanes/historical.csv')
    races = pd.read_csv(ROOT / 'data/derived/races.csv')
    allrows = pd.concat([d, hist], ignore_index=True)
    allrows['champ'] = allrows.comp + allrows.year.astype(str)
    allrows['rt_s'] = pd.to_numeric(allrows.rt_s, errors='coerce')
    allrows['lane'] = pd.to_numeric(allrows.lane, errors='coerce')
    allrows['rt_ms'] = allrows.rt_s * 1000
    allrows['line'] = allrows.event.map(LINE)
    allrows['event_type'] = allrows.event.map({'100m': 'flat', '60m': 'flat', '200m': '200m', '100mH': 'hurdles', '110mH': 'hurdles', '60mH': 'hurdles'})
    allrows = allrows.merge(races[['race_id', 'date', 'sched_start_local']], on='race_id', how='left', validate='many_to_one')
    valid = allrows.rt_ms.between(100, 300) & ~allrows.status.isin(['FS', 'DNS']) & allrows.result.ne('DNS')
    v = allrows[valid].copy().reset_index(drop=True)
    lv = v[v.lane.notna() & v.line.notna()].copy()
    t = lv[(lv.champ == 'WCH2025') & (lv.line == '100m_line')].copy()
    say(f'Valid starts {len(v)}; Tokyo 100 m line {len(t)}, {t.race_id.nunique()} races.')
    allsl = []
    for (c, l), a in lv.groupby(['champ', 'line']):
        allsl.append({'champ': c, 'line': l, **slope(a)})
    sl = pd.DataFrame(allsl)
    save(sl, 'linear_all_cells')
    subs = []
    for label, a in [('all', t)] + [(str(k), a) for k, a in t.groupby('date')] + [(f'{k[0]}_{k[1]}', a) for k, a in t.groupby(['event', 'sex'])]:
        subs.append({'subset': label, 'estimator': 'race_centered', **slope(a)})
        subs.append({'subset': label, 'estimator': 'within_athlete', **slope(a, key='athlete_id')})
    save(pd.DataFrame(subs), 'tokyo_slopes_by_day_event')
    dp = []
    day_sl = []
    for (line, day), a in lv[lv.champ.eq('WCH2025')].groupby(['line', 'date']):
        day_sl.append({'line': line, 'date': day, **slope(a)})
    save(pd.DataFrame(day_sl), 'tokyo_all_line_daily_slopes')
    for dimension in ['date', 'event_sex']:
        tmp = t.copy()
        tmp['event_sex'] = tmp.event + '_' + tmp.sex
        for label, a in tmp.groupby(dimension):
            a = a.copy()
            a['standardized'] = center(a.rt_ms, codes_for(a)) + a.rt_ms.mean()
            for lane, b in a.groupby('lane'):
                vals = b.standardized.to_numpy()
                se = np.std(vals, ddof=1) / np.sqrt(len(vals)) if len(vals) > 1 else np.nan
                dp.append({'dimension': dimension, 'subset': label, 'lane': lane, 'n': len(b), 'mean_raw_ms': b.rt_ms.mean(), 'mean_race_standardized_ms': np.mean(vals), 'lo': np.mean(vals) - 1.96 * se, 'hi': np.mean(vals) + 1.96 * se})
    save(pd.DataFrame(dp), 'tokyo_day_event_lane_profiles')
    profiles = []
    for (c, l), a in lv.groupby(['champ', 'line']):
        g = codes_for(a)
        a = a.copy()
        a['race_adjusted'] = center(a.rt_ms, g) + a.rt_ms.mean()
        for lane, b in a.groupby('lane'):
            for metric in ('rt_ms', 'race_adjusted'):
                vals = b[metric].to_numpy()
                rawse = np.std(vals, ddof=1) / np.sqrt(len(vals)) if len(vals) > 1 else np.nan
                profiles.append({'champ': c, 'line': l, 'lane': lane, 'metric': metric, 'n': len(b), 'mean': np.mean(vals), 'lo': np.mean(vals) - 1.96 * rawse, 'hi': np.mean(vals) + 1.96 * rawse})
    prof = pd.DataFrame(profiles)
    save(prof, 'lane_profiles')
    say('Fitting crossed athlete and race model for coefficient reconciliation and offsets.')
    fx = pd.DataFrame({'Intercept': np.ones(len(v))})
    for col, base in [('sex', 'M'), ('round', 'R1'), ('event_type', 'flat')]:
        for level in sorted(v[col].dropna().unique()):
            if level != base:
                fx[f'{col}_{level}'] = (v[col] == level).astype(float)
    champs = sorted(v.champ.unique())
    last = champs[-1]
    for c in champs[:-1]:
        fx[f'champ_{c}'] = (v.champ == c).astype(float) - (v.champ == last).astype(float)
    ak = (v.athlete_id.astype(str) + '|' + v.sex).where(v.athlete_id.notna(), 'ROW' + v.index.astype(str))
    model = fit_lmm(v.rt_ms, fx, list(fx.columns), {'race_id': v.race_id, 'athlete_id': ak}, method='ML')
    say(f'Crossed model converged={model.converged}; n={len(v)}.')
    designcols = [c for c in fx.columns if c != 'Intercept' and (not c.startswith('champ_'))]
    v['adjusted'] = v.rt_ms - fx[designcols].to_numpy() @ model.beta[[list(fx.columns).index(c) for c in designcols]] - ak.map(model.blups['athlete_id']).to_numpy()
    offsets = []
    for c in champs:
        L = np.zeros(len(fx.columns))
        if c != last:
            L[list(fx.columns).index('champ_' + c)] = 1
        else:
            for cc in champs[:-1]:
                L[list(fx.columns).index('champ_' + cc)] = -1
        est, lo, hi, se = model.contrast(L)
        offsets.append({'champ': c, 'offset_ms': est, 'lo': lo, 'hi': hi, 'se': se})
    save(pd.DataFrame(offsets), 'crossed_model_offsets')
    rec = []
    for label, events in [('100m_line', ['100m', '100mH']), ('110mH_line', ['110mH']), ('combined_straight', ['100m', '100mH', '110mH'])]:
        a = v[(v.champ == 'WCH2025') & v.event.isin(events) & v.lane.notna()]
        for y in ['rt_ms', 'adjusted']:
            rec.append({'sample': label, 'outcome': y, **slope(a, y)})
    save(pd.DataFrame(rec), 'slope_reconciliation')
    a = t[t.athlete_id.notna()].copy()
    X = np.column_stack([pd.get_dummies(a.race_id, dtype=float).to_numpy(), pd.get_dummies(a.athlete_id, dtype=float).to_numpy()])
    Z = np.column_stack([(a.lane.to_numpy() == k).astype(float) for k in range(1, 10)])
    yy = a.rt_ms.to_numpy()
    mat = np.column_stack([yy, Z])
    gs = [codes_for(a), codes_for(a, 'athlete_id')]
    mat = mat - X @ np.linalg.lstsq(X, mat, rcond=1e-09)[0]
    b = np.linalg.lstsq(mat[:, 1:], mat[:, 0], rcond=1e-07)[0]
    res = mat[:, 0] - mat[:, 1:] @ b
    inv = np.linalg.pinv(mat[:, 1:].T @ mat[:, 1:], rcond=1e-10)
    score = np.array([mat[gs[1] == k, 1:].T @ res[gs[1] == k] for k in np.unique(gs[1])])
    cov = inv @ (score.T @ score) @ inv
    contrast = np.eye(9) - np.eye(9)[1]
    ses = np.sqrt(np.maximum(0, np.einsum('ij,jk,ik->i', contrast, cov, contrast)))
    projector = inv @ (mat[:, 1:].T @ mat[:, 1:])
    estimable = np.linalg.norm(contrast @ (np.eye(9) - projector), axis=1) < 1e-05
    b = contrast @ b
    b[~estimable] = np.nan
    ses[~estimable] = np.nan
    save(pd.DataFrame({'lane': range(1, 10), 'estimable': estimable, 'effect_vs_lane2_ms': b, 'lo': b - 1.96 * ses, 'hi': b + 1.96 * ses}), 'within_athlete_race_lane_profile')
    g = codes_for(t)
    yy = center(t.rt_ms, g)
    xx = center(t.lane, g)
    sse0 = yy @ yy
    bl = xx @ yy / (xx @ xx)
    models = [{'model': 'flat', 'sse': sse0, 'shape_parameters': 0}, {'model': 'linear', 'sse': np.sum((yy - bl * xx) ** 2), 'shape_parameters': 1}]
    fits = {}
    bootrows = []
    for loud, label in [(False, 'source'), (True, 'source_loudness')]:
        th, sse, p = fit_source(t, loud=loud)
        fits[label] = th
        models.append({'model': label, 'sse': sse, 'shape_parameters': len(th)})
        say(f'{label} fit: lateral={th[0]:.3f} m, perpendicular={th[1]:.3f} m; SSE={sse:.1f}')
        for j in range(600):
            weights = np.bincount(RNG.integers(0, t.race_id.nunique(), t.race_id.nunique()), minlength=t.race_id.nunique())[g]
            starts = [th, np.array([3, 0.25] + ([1] if loud else [])), np.array([-3, 10] + ([1] if loud else []))]
            bt, _, _ = fit_source(t, loud=loud, weights=weights, starts=starts)
            delays = acoustic(np.arange(1, 10), bt, loud)
            delays -= delays.min()
            bootrows.append({'model': label, 'replicate': j, 'lateral_m': bt[0], 'perpendicular_m': bt[1], 'ms_per_db': bt[2] if loud else 0, **{f'L{k}': delays[k - 1] for k in range(1, 10)}})
        say(f'{label}: 600 race bootstrap fits finished.')
    n = len(t)
    nr = t.race_id.nunique()
    for m in models:
        k = nr + m['shape_parameters'] + 1
        m.update(n=n, races=nr, k_including_intercepts_variance=k, aic=n * np.log(m['sse'] / n) + 2 * k, bic=n * np.log(m['sse'] / n) + np.log(n) * k)
    mods = pd.DataFrame(models)
    mods['delta_aic'] = mods.aic - mods.aic.min()
    save(mods, 'tokyo_model_comparison')
    boots = pd.DataFrame(bootrows)
    save(boots, 'source_bootstrap')
    ps = []
    for label, th in fits.items():
        for k, col in enumerate(['lateral_m', 'perpendicular_m'] + (['ms_per_db'] if len(th) == 3 else [])):
            vals = boots.loc[boots.model == label, col]
            ps.append({'model': label, 'parameter': col, 'estimate': th[k], 'lo': vals.quantile(0.025), 'hi': vals.quantile(0.975), 'lower_bound': [-30, 0.25, 0][k], 'upper_bound': [40, 100, 20][k]})
    save(pd.DataFrame(ps), 'source_parameters')
    delays = []
    for label, th in fits.items():
        pp = acoustic(np.arange(1, 10), th, label == 'source_loudness')
        pp -= pp.min()
        for k in range(1, 10):
            vals = boots.loc[boots.model == label, f'L{k}']
            delays.append({'model': label, 'lane': k, 'delay_ms': pp[k - 1], 'lo': vals.quantile(0.025), 'hi': vals.quantile(0.975)})
    delaytab = pd.DataFrame(delays)
    save(delaytab, 'lane_delays')
    w = pd.read_csv(ROOT / 'data/lanes/rt_waveform_lanes.csv')
    w = w.merge(lv[['race_id', 'lane', 'champ', 'line', 'rt_ms']], on=['race_id', 'lane'], how='inner', validate='one_to_one')
    w = w[w.json_status.eq('OK') & w.onset_5pct_s.notna()].copy()
    w['onset_ms'] = 1000 * w.onset_5pct_s
    fw = []
    for (c, l), a in w.groupby(['champ', 'line']):
        for y in ('rt_ms', 'onset_ms', 'red_minus_onset_ms'):
            fw.append({'champ': c, 'line': l, 'outcome': y, **slope(a, y)})
    save(pd.DataFrame(fw), 'force_trace_slopes')
    save(w.groupby(['champ', 'line', 'lane']).agg(n=('race_id', 'size'), rt_ms=('rt_ms', 'mean'), onset_ms=('onset_ms', 'mean'), detector_minus_onset_ms=('red_minus_onset_ms', 'mean')).reset_index(), 'force_trace_lane_means')
    cell = ['event', 'sex', 'round']
    refs = lv[(lv.champ != 'WCH2025') & lv.champ.isin(tally_recent(lv))]
    ref = refs.groupby(cell + ['champ']).rt_ms.mean().groupby(cell).mean().rename('reference_ms')
    tt = lv[lv.champ == 'WCH2025'].join(ref, on=cell)
    tt['excess_ms'] = tt.rt_ms - tt.reference_ms
    shares = []
    source_delay = dict(delaytab[delaytab.model == 'source'][['lane', 'delay_ms']].to_numpy())
    loud_delay = dict(delaytab[delaytab.model == 'source_loudness'][['lane', 'delay_ms']].to_numpy())
    for line, a in tt.groupby('line'):
        for lab, dd in [('source', source_delay), ('source_loudness', loud_delay)]:
            lane_component = a.lane.map(dd).mean() if line == '100m_line' else 0
            shares.append({'line': line, 'model': lab, 'n': len(a), 'mean_rt_ms': a.rt_ms.mean(), 'design_standardized_excess_ms': a.excess_ms.mean(), 'lane_component_ms': lane_component, 'common_remainder_ms': a.excess_ms.mean() - lane_component})
    sharetab = pd.DataFrame(shares)
    save(sharetab, 'line_offset_decomposition')
    overall = []
    published = 15.5
    weight = len(t) / len(v[v.champ == 'WCH2025'])
    actualoff = next((o['offset_ms'] for o in offsets if o['champ'] == 'WCH2025'))
    for lab, dd in [('source', source_delay), ('source_loudness', loud_delay)]:
        lane_mean = t.lane.map(dd).mean()
        contribution = weight * lane_mean
        overall.append({'model': lab, 'published_champ_offset_ms': published, 'refit_champ_offset_ms': actualoff, 'line_weight_by_starts': weight, 'mean_100m_line_lane_delay_ms': lane_mean, 'start_weighted_champ_contribution_ms': contribution, 'remainder_of_15_5_ms': published - contribution, 'fraction_of_15_5': contribution / published})
    save(pd.DataFrame(overall), 'champ_offset_accounting')
    refitrows = []
    target = v.champ.eq('WCH2025') & v.line.eq('100m_line')
    L = np.zeros(len(fx.columns))
    L[list(fx.columns).index('champ_WCH2025')] = 1
    for lab, dd in [('source', source_delay), ('source_loudness', loud_delay)]:
        correction = np.where(target, v.lane.map(dd).fillna(0), 0)
        mm = fit_lmm(v.rt_ms - correction, fx, list(fx.columns), {'race_id': v.race_id, 'athlete_id': ak}, method='ML')
        est, lo, hi, se = mm.contrast(L)
        refitrows.append({'model': lab, 'original_offset_ms': actualoff, 'corrected_offset_ms': est, 'corrected_lo': lo, 'corrected_hi': hi, 'offset_removed_ms': actualoff - est, 'fraction_removed': (actualoff - est) / actualoff, 'converged': mm.converged})
    save(pd.DataFrame(refitrows), 'champ_offset_refit')
    pairrows = []
    for c, a in v[v.athlete_id.notna() & v.event.isin(['100m', '200m'])].groupby('champ'):
        wide = a.groupby(['athlete_id', 'sex', 'round', 'event']).rt_ms.mean().unstack('event')
        if not all((k in wide.columns for k in ['100m', '200m'])):
            continue
        dif = (wide['100m'] - wide['200m']).dropna().groupby(['athlete_id', 'sex']).mean()
        for (aid, sex), val in dif.items():
            pairrows.append({'champ': c, 'athlete_id': aid, 'sex': sex, 'gap_100_minus_200_ms': val})
    pairs = pd.DataFrame(pairrows)
    save(pairs, 'u6_pairs')
    pp = []
    for c, a in pairs.groupby('champ'):
        vals = a.gap_100_minus_200_ms.to_numpy()
        bs = np.mean(vals[RNG.integers(0, len(vals), (4000, len(vals)))], axis=1)
        pp.append({'champ': c, 'n_pairs': len(vals), 'gap_ms': vals.mean(), 'lo': np.quantile(bs, 0.025), 'hi': np.quantile(bs, 0.975)})
    save(pd.DataFrame(pp), 'u6_recount')
    scan = []
    geom = np.array([(s, z) for s in np.linspace(-10, 20, 61) for z in [0.25, 1, 3, 8, 20, 60, 100]])
    for (c, l), a in lv.groupby(['champ', 'line']):
        gg = codes_for(a)
        y = center(a.rt_ms, gg)
        lanes = a.lane.to_numpy()
        if l == '200m_stagger':
            radius = 36.5 + 0.3 + (lanes - 1) * 1.22
            theta = np.pi * (radius - (36.5 + 0.3)) / radius
            xstart = radius * np.sin(theta)
            ystart = radius * np.cos(theta) - (36.5 + 0.3)
            geometry = 'ideal_200m_stagger_R36.5'
            geocell = np.array([(s, z) for s in [-1000, -100, -60, -36.8, -20, -10, 0, 3, 6, 10, 20, 40, 100, 1000] for z in [-1000, -100, -60, -30, -10, -3, -0.25, 0, 0.25, 3, 10, 30, 60, 100, 1000]])
            P = np.column_stack([center(1000 * np.hypot(xstart + z, ystart - s) / 343, gg) for s, z in geocell])
        else:
            geometry = 'straight_lane_centers'
            geocell = geom
            P = np.column_stack([center(acoustic(lanes, th), gg) for th in geom])
        pen = np.sum(P * P, axis=0)
        obs = max(0, np.max(2 * y @ P - pen))
        best = int(np.argmax(2 * y @ P - pen))
        ng = gg.max() + 1
        groups = [np.where(gg == k)[0] for k in range(ng)]
        exceed = 0
        B = 3999
        for start in range(0, B, 100):
            nb = min(100, B - start)
            Y = np.tile(y, (nb, 1))
            for ids in groups:
                Y[:, ids] = y[ids][np.argsort(RNG.random((nb, len(ids))), axis=1)]
            st = np.maximum(0, np.max(2 * (Y @ P) - pen, axis=1))
            exceed += np.sum(st >= obs - 1e-09)
        scan.append({'champ': c, 'line': l, 'geometry': geometry, 'n': len(a), 'races': ng, 'source_sse_gain': obs, 'source_lateral_grid_m': geocell[best, 0], 'source_perpendicular_grid_m': geocell[best, 1], 'p_permutation': (exceed + 1) / (B + 1), 'permutations': B})
    scantab = pd.DataFrame(scan)
    order = np.argsort(scantab.p_permutation)
    p = scantab.p_permutation.to_numpy()[order]
    adj = np.minimum(1, np.maximum.accumulate(p * (len(p) - np.arange(len(p)))))
    aa = np.empty(len(p))
    aa[order] = adj
    scantab['p_holm'] = aa
    save(scantab, 'source_family_scan')
    say(f'Family source scan completed: {len(scan)} cells.')
    finishes = allrows[(allrows.champ == 'WCH2025') & allrows.line.eq('100m_line') & ~allrows.status.isin(['FS', 'DNS', 'DQ', 'DQ-post'])].copy()
    finishes['finish_s'] = pd.to_numeric(finishes.result, errors='coerce')
    finishes = finishes[finishes.finish_s.notna() & finishes.lane.notna()]
    official = pd.read_csv(ROOT / 'data/lanes/official_results.csv').fillna({'qualification': ''})
    officialrule = pd.read_csv(ROOT / 'data/lanes/official_rules.csv').fillna('')
    finishes = finishes.merge(official, on=['race_id', 'athlete_id', 'lane'], how='left', validate='one_to_one')
    assert finishes.official_rank.notna().all()
    finish_tables = []
    pairchanges = []
    ranks = []
    qchanges = []
    qrules = []
    routechanges = []
    for lab, dd in [('source', source_delay), ('source_loudness', loud_delay), ('linear', {k: bl * (k - 1) for k in range(1, 10)})]:
        f = finishes.copy()
        f['model'] = lab
        f['delay_ms'] = f.lane.map(dd)
        f['adjusted_s'] = f.finish_s - f.delay_ms / 1000
        f['old_rank'] = f.official_rank
        f = f.sort_values(['race_id', 'adjusted_s', 'official_order'])
        f['new_rank'] = f.groupby('race_id').cumcount() + 1
        finish_tables.append(f[['model', 'race_id', 'athlete_id', 'event', 'sex', 'round', 'heat', 'lane', 'finish_s', 'delay_ms', 'adjusted_s', 'old_rank', 'new_rank']])
        for race, a in f.groupby('race_id'):
            rr = a.to_dict('records')
            for i, j in itertools.combinations(rr, 2):
                old = i['finish_s'] - j['finish_s']
                new = i['adjusted_s'] - j['adjusted_s']
                if abs(old) < 1e-08:
                    kind = 'published_tie_separated' if abs(new) > 1e-08 else 'tie'
                elif old * new < -1e-10:
                    kind = 'strict_order_reversal'
                else:
                    continue
                official_reversal = (i['old_rank'] - j['old_rank']) * new < 0
                bootsub = boots[boots.model == lab]
                if len(bootsub):
                    newboot = old * 1000 - bootsub[f"L{int(i['lane'])}"].to_numpy() + bootsub[f"L{int(j['lane'])}"].to_numpy()
                    official_sign = np.sign(i['old_rank'] - j['old_rank'])
                    fraction = np.mean(newboot * official_sign < 0)
                else:
                    fraction = np.nan
                pairchanges.append({'model': lab, 'race_id': race, 'round': i['round'], 'athlete_id_i': i['athlete_id'], 'athlete_id_j': j['athlete_id'], 'lane_i': i['lane'], 'lane_j': j['lane'], 'published_gap_ms': abs(old) * 1000, 'adjusted_gap_ms': abs(new) * 1000, 'kind': kind, 'reverses_official_order': official_reversal, 'robust_to_10ms_time_interval': bool(official_reversal and abs(new) > 0.01 + 1e-09), 'bootstrap_fraction_reversing_official': fraction})
        ranks.extend(f[f.old_rank.ne(f.new_rank)].to_dict('records'))
        for (event, sex), ef in f.groupby(['event', 'sex']):
            rounds = [r for r in ['PR', 'R1', 'SF', 'F'] if r in set(ef['round'])]
            for ro, nxt in zip(rounds[:-1], rounds[1:]):
                a = ef[ef['round'] == ro].copy()
                actual = set(a.loc[a.qualification.isin(['Q', 'q']), 'athlete_id'])
                rule = officialrule.loc[officialrule.race_id.isin(a.race_id), 'rule'].iloc[0]
                match = re.search('First (\\d+).*?plus (\\d+) fastest', rule)
                assert match, rule
                k, qn = map(int, match.groups())
                auto = set(a.loc[a.new_rank <= k, 'athlete_id'])
                oldauto = set(a.loc[a.old_rank <= k, 'athlete_id'])
                oldq = set(a.loc[a.qualification.eq('q'), 'athlete_id'])
                newq = set(a[~a.athlete_id.isin(auto)].sort_values(['adjusted_s', 'athlete_id']).head(qn).athlete_id)
                newfield = auto | newq
                qrules.append({'model': lab, 'event': event, 'sex': sex, 'round': ro, 'next_round': nxt, 'status': 'official_cached_rule', 'auto_places': k, 'q_slots': qn, 'advancers_observed': len(actual), 'rule': rule})
                for aid in sorted(oldq ^ newq):
                    row = a[a.athlete_id == aid].iloc[0]
                    routechanges.append({'model': lab, 'event': event, 'sex': sex, 'round': ro, 'athlete_id': aid, 'old_q': aid in oldq, 'new_q': aid in newq, 'old_qualified': aid in actual, 'new_qualified': aid in newfield, 'finish_s': row.finish_s, 'adjusted_s': row.adjusted_s, 'lane': row.lane})
                for aid in sorted(actual ^ newfield):
                    row = a[a.athlete_id == aid].iloc[0]
                    qchanges.append({'model': lab, 'event': event, 'sex': sex, 'round': ro, 'athlete_id': aid, 'change': 'enter' if aid in newfield else 'exit', 'old_route': 'Q' if aid in oldauto else 'q' if aid in oldq else 'none', 'new_route': 'Q' if aid in auto else 'q' if aid in newq else 'none', 'finish_s': row.finish_s, 'adjusted_s': row.adjusted_s, 'lane': row.lane})
    finishdf = pd.concat(finish_tables, ignore_index=True)
    save(finishdf, 'finish_adjustments')
    pc = pd.DataFrame(pairchanges)
    save(pc, 'finish_pair_changes')
    rankdf = pd.DataFrame(ranks)
    save(rankdf[['model', 'race_id', 'athlete_id', 'round', 'lane', 'finish_s', 'adjusted_s', 'old_rank', 'new_rank']], 'finish_rank_changes')
    save(pd.DataFrame(qrules), 'qualification_rules')
    save(pd.DataFrame(qchanges, columns=['model', 'event', 'sex', 'round', 'athlete_id', 'change', 'old_route', 'new_route', 'finish_s', 'adjusted_s', 'lane']), 'qualification_changes')
    save(pd.DataFrame(routechanges), 'q_route_changes')
    fs = []
    for lab, a in finishdf.groupby('model'):
        pcc = pc[pc.model == lab]
        strict = pcc[pcc.kind == 'strict_order_reversal']
        finals = a[a['round'] == 'F']
        changes = finals[finals.old_rank.ne(finals.new_rank)]
        qs = pd.DataFrame(qchanges)
        qq = qs[qs.model == lab] if len(qs) else qs
        fs.append({'model': lab, 'finishers': len(a), 'strict_pair_reversals': len(strict), 'races_with_reversals': strict.race_id.nunique(), 'all_official_pair_reversals': int(pcc.reverses_official_order.sum()), 'time_interval_robust_reversals': int(pcc.robust_to_10ms_time_interval.sum()), 'published_ties_separated': int(pcc.kind.eq('published_tie_separated').sum()), 'final_rank_changes': len(changes), 'medal_membership_changes': int(((finals.old_rank <= 3) != (finals.new_rank <= 3)).sum()), 'medal_order_changes': int((changes.old_rank.le(3) | changes.new_rank.le(3)).sum()), 'qualification_entries': int(qq.change.eq('enter').sum()) if len(qq) else 0, 'qualification_exits': int(qq.change.eq('exit').sum()) if len(qq) else 0})
    save(pd.DataFrame(fs), 'finish_summary')
    odds = []
    par = []
    for lab, dd in [('source', source_delay), ('source_loudness', loud_delay)]:
        men = t[(t.sex == 'M') & t.event.eq('100m')].copy()
        ds = men.lane.map(dd).to_numpy()
        y = men.rt_ms.to_numpy() - ds
        cut = 100 - ds

        def nll(th):
            mu, ls, lt = th
            sig = np.exp(ls)
            tau = np.exp(lt)
            K = tau / sig
            return -np.sum(stats.exponnorm.logpdf(y, K, loc=mu, scale=sig) - stats.exponnorm.logsf(cut, K, loc=mu, scale=sig))
        fit = optimize.minimize(nll, [145, np.log(12), np.log(25)], method='L-BFGS-B', bounds=[(50, 220), (np.log(2), np.log(80)), (np.log(0.1), np.log(150))])
        mu, ls, lt = fit.x
        sig = np.exp(ls)
        tau = np.exp(lt)
        q = stats.exponnorm.ppf(0.001, tau / sig, loc=mu, scale=sig)
        par.append({'model': lab, 'n': len(men), 'mu_ms': mu, 'sigma_ms': sig, 'tau_ms': tau, 'converged': fit.success, 'negative_loglik': fit.fun})
        for lane in range(1, 10):
            pr = stats.exponnorm.cdf(100 - dd[lane], tau / sig, loc=mu, scale=sig)
            odds.append({'model': lab, 'lane': lane, 'delay_ms': dd[lane], 'p_sub100': pr, 'per_1000': 1000 * pr, 'limit_1_in_1000_ms': q + dd[lane]})
    save(pd.DataFrame(par), 'tail_model_parameters')
    save(pd.DataFrame(odds), 'lane_false_start_odds')
    make_figures(prof, delaytab, finishdf, pc, boots, t)
    metadata = {'valid_starts': len(v), 'tokyo_valid_starts': len(v[v.champ == 'WCH2025']), 'tokyo_100m_line_starts': len(t), 'scan_cells': len(scantab), 'global_model_converged': bool(model.converged), 'variance_components': model.var_comp, 'residual_variance': model.sigma2, 'python': sys.version, 'numpy': np.__version__, 'pandas': pd.__version__, 'scipy': __import__('scipy').__version__, 'matplotlib': matplotlib.__version__, 'seed': 20261126}
    (OUT / 'run_metadata.json').write_text(json.dumps(metadata, indent=2, default=float), encoding='utf-8')
    say('All tables and both figures generated.')

def tally_recent(lv):
    return sorted(lv.loc[lv.year.ge(2015) & ~lv.champ.str.startswith('WIC'), 'champ'].unique())

def make_figures(prof, delaytab, fin, pc, boots, t):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False, 'savefig.facecolor': 'white'})
    fig, ax = plt.subplots(figsize=(10.5, 6.4), layout='constrained')
    colors = {'WCH2025': '#b94a28', 'WCH2022': '#196d8a'}
    for champ, label in [('WCH2025', 'Tokyo 2025'), ('WCH2022', 'Eugene 2022')]:
        a = prof[(prof.champ == champ) & (prof.line == '100m_line') & (prof.metric == 'race_adjusted')]
        ax.errorbar(a.lane, a['mean'], yerr=np.vstack([a['mean'] - a.lo, a.hi - a['mean']]), fmt='o-', capsize=3, color=colors[champ], label=label + ' (race-standardized)', lw=1.5)
    base = t.rt_ms.mean()
    for label, style, caption in [('source', '--', 'One-source travel time'), ('source_loudness', ':', 'Source + loudness')]:
        a = delaytab[delaytab.model == label].copy()
        lookup = dict(a[['lane', 'delay_ms']].to_numpy())
        mean = t.lane.map(lookup).mean()
        ax.plot(a.lane, base + a.delay_ms - mean, style, color='#382f28', lw=2, label=caption)
    ax.set(xlabel='Lane (outward →)', ylabel='Recorded reaction time (ms)', xticks=range(1, 10), ylim=(120, 225), title='Tokyo’s outer lanes read slower at the 100 m line')
    ax.grid(axis='y', alpha=0.17)
    ax.legend(loc='upper left', frameon=False, fontsize=10)
    fig.text(0.12, -0.1, '100 m + 100 m hurdles. Bars: 95% descriptive intervals; lane 1 has only 6 Tokyo starts.\nCurves describe RT shape; cue arrival was not measured.', fontsize=9, color='#555')
    fig.savefig(FIG / 'figure_a_lane_profile.png', dpi=200, bbox_inches='tight')
    fig.savefig(FIG / 'figure_a_lane_profile.svg', bbox_inches='tight')
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.5), layout='constrained', gridspec_kw={'width_ratios': [1, 1.7]})
    for lab, ls, title in [('source', '-', 'Travel time'), ('source_loudness', '--', 'Travel + loudness')]:
        a = delaytab[delaytab.model == lab]
        axes[0].plot(a.lane, a.delay_ms, ls, color='#b94a28' if lab == 'source' else '#196d8a', label=title, lw=2)
        axes[0].fill_between(a.lane, a.lo, a.hi, alpha=0.12, color='#b94a28' if lab == 'source' else '#196d8a')
    axes[0].set(xlabel='Lane', ylabel='Time removed (ms)', xticks=range(1, 10), title='A conditional finish-clock adjustment')
    axes[0].legend(frameon=False, fontsize=10)
    axes[0].grid(axis='y', alpha=0.15)
    a = fin[(fin.model == 'source') & fin['round'].eq('F')].copy()
    a['label'] = a['event'] + ' ' + a.sex + ' · ' + a.athlete_id + ' · L' + a.lane.astype(int).astype(str)
    a = a.sort_values(['event', 'sex', 'finish_s']).reset_index(drop=True)
    y = np.arange(len(a))
    axes[1].hlines(y, 0, a.delay_ms, color='#bfb5ac', lw=2)
    cc = np.where(a.old_rank.ne(a.new_rank), '#b94a28', '#196d8a')
    axes[1].scatter(a.delay_ms, y, c=cc, s=35)
    for i, r in a.iterrows():
        mark = f'{int(r.old_rank)} → {int(r.new_rank)}' if r.old_rank != r.new_rank else f'{int(r.old_rank)}'
        axes[1].text(r.delay_ms + 0.5, i, mark, va='center', fontsize=9, color=cc[i])
    axes[1].set(yticks=y, yticklabels=a.label, xlabel='Time removed from published final time (ms)', title='Final places under the travel-time model', xlim=(-0.7, max(a.delay_ms) + 7))
    axes[1].invert_yaxis()
    axes[1].tick_params(axis='y', length=0, labelsize=8.5)
    axes[1].grid(axis='x', alpha=0.15)
    fig.suptitle('If the lane pattern was a real cue delay, what changes?', fontsize=16)
    fig.text(0.1, -0.1, 'Reference: fastest fitted lane. Shading: race-bootstrap 95% intervals. Red marks identify changed final ranks.\nPublished times resolve only 0.01 s; inferred adjustments do not establish revised official results.', fontsize=10, color='#555')
    fig.savefig(FIG / 'figure_b_finish_impact.png', dpi=200, bbox_inches='tight')
    fig.savefig(FIG / 'figure_b_finish_impact.svg', bbox_inches='tight')
    plt.close(fig)
if __name__ == '__main__':
    main()
