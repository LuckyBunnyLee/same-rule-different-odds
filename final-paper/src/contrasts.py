from pathlib import Path
import os, sys, json, hashlib, argparse, csv
HERE = Path(__file__).resolve().parents[1]
TMP = HERE / 'tmp'
for k in ['TEMP', 'TMP', 'TMPDIR', 'MPLCONFIGDIR', 'XDG_CACHE_HOME']:
    os.environ[k] = str(TMP)
for k in ['OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[k] = '1'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd
import patsy

def summary(z):
    return {'estimate': float(z[0]), 'lo95': float(np.quantile(z[1:], 0.025)), 'hi95': float(np.quantile(z[1:], 0.975))}

def design(d, B, rng):
    rid, levels = pd.factorize(d.race_id, sort=True)
    comp = d.groupby('race_id', sort=True).comp_year.first().to_numpy()
    K = np.ones((B + 1, len(levels)))
    for c in np.unique(comp):
        ix = np.flatnonzero(comp == c)
        K[1:, ix] = rng.multinomial(len(ix), np.full(len(ix), 1 / len(ix)), size=B)
    return (rid, comp, K)

def corr(d, xcol, ycol, B, rng):
    rid, comp, K = design(d, B, rng)
    x = d[xcol].to_numpy()
    y = d[ycol].to_numpy()
    S = np.array([np.bincount(rid, weights=z, minlength=len(comp)) for z in (np.ones(len(d)), x, y, x * x, y * y, x * y)]).T

    def moments(T):
        return np.stack((T[..., 5] - T[..., 1] * T[..., 2] / T[..., 0], T[..., 3] - T[..., 1] ** 2 / T[..., 0], T[..., 4] - T[..., 2] ** 2 / T[..., 0]), axis=-1)

    def r(M):
        return M[..., 0] / np.sqrt(M[..., 1] * M[..., 2])
    a = r(moments(K @ S))
    b = r(sum((moments(K[:, comp == c] @ S[comp == c]) for c in np.unique(comp))))
    return dict(pooled=summary(a), within=summary(b), within_minus_pooled=summary(b - a), n=len(d), races=len(comp), championships=len(np.unique(comp)))

def contrast(d, controls, B, rng):
    rid, comp, K = design(d, B, rng)
    y = d.rt_ms.to_numpy()
    arr = []
    rank = []
    for form in ['1 + exposure' + (' + ' + controls if controls else ''), '1 + exposure' + (' + ' + controls if controls else '') + ' + C(comp_year)']:
        X = patsy.dmatrix(form, d, return_type='dataframe')
        assert len(X) == len(d), 'same-row failure'
        names = list(X.columns)
        j = names.index('exposure')
        X = X.to_numpy()
        rank.append(dict(columns=X.shape[1], rank=int(np.linalg.matrix_rank(X))))
        xx = np.zeros((len(comp), X.shape[1], X.shape[1]))
        xy = np.zeros((len(comp), X.shape[1]))
        for k in range(len(comp)):
            A = X[rid == k]
            xx[k] = A.T @ A
            xy[k] = A.T @ y[rid == k]
        XX = np.einsum('br,rij->bij', K, xx, optimize=True)
        XY = K @ xy
        beta = (np.linalg.pinv(XX, hermitian=True) @ XY[..., None])[..., j, 0]
        arr.append(beta)
    nvar = sum((g.exposure.nunique() > 1 for _, g in d.groupby('comp_year')))
    return dict(pooled=summary(arr[0]), within=summary(arr[1]), within_minus_pooled=summary(arr[1] - arr[0]), n=len(d), races=len(comp), championships=len(np.unique(comp)), championships_with_both_levels=int(nvar), exposure_counts={str(int(k)): int(v) for k, v in d.exposure.value_counts().items()}, design_rank=rank)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--boot', type=int, default=2000)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    d = __import__('systematic').h2_sample(False)[0].drop(columns=['lane']).assign(round=lambda x:x['round'].astype(str))
    w = __import__('common').load_fp_sources(False, 'seiko')[0]
    lan = pd.read_csv(HERE / 'data/starts.csv')
    lan = lan[lan.ruling.eq('valid') & lan.rt.between(0.1, 0.3)].copy()
    d['matchrt'] = (1000 * d.rt_s).round(6)
    lan['matchrt'] = (1000 * lan.rt).round(6)
    for z in [d, lan]:
        z['occurrence'] = z.groupby(['race_id', 'matchrt']).cumcount()
    d = d.merge(lan[['race_id', 'matchrt', 'occurrence', 'lane']], on=['race_id', 'matchrt', 'occurrence'], how='left', validate='one_to_one')
    assert d.lane.notna().sum() == 4776
    d['recorded_lane_count'] = d.groupby('race_id').lane.transform('count')
    results = {}
    details = {}
    sequence = 0

    def add(key, z, kind, units, direction, controls='', scope=''):
        nonlocal sequence
        rng = np.random.default_rng(2026112600 + sequence)
        sequence += 1
        res = corr(z, *kind[1:], a.boot, rng) if kind[0] == 'correlation' else contrast(z, controls, a.boot, rng)
        results[key] = res
        details[key] = dict(same_rows_both_fits=True, sample_fingerprint=hashlib.sha256(z[['race_id', 'rt_s', 'sex', 'event', 'round', 'athlete_id2']].to_csv(index=False).encode()).hexdigest(), units=units, direction=direction, controls=controls or 'none', scope=scope, championship_counts=z.groupby('comp_year').size().astype(int).to_dict())
        print(key, json.dumps(res), flush=True)
    h = d[d.source.eq('rt_athletes')].merge(w, on='race_id')
    add('hold_registered', h[~h.comp_year.eq('WIC2025')].copy(), ('correlation', 'foreperiod_s', 'rt_ms'), 'Pearson r', 'positive = longer Ready Time, slower RT', scope='registered four-meet Ready Time proxy; indoor2025 excluded')
    add('hold_including_WIC2025', h.copy(), ('correlation', 'foreperiod_s', 'rt_ms'), 'Pearson r', 'positive = longer Ready Time, slower RT', scope='sensitivity including anomalous2025 indoor Ready Times')
    for key, z in [('sex_all', d), ('sex_modern', d[d.source.eq('rt_athletes')])]:
        z = z.copy()
        z['exposure'] = z.sex.eq('W').astype(float)
        add(key, z, ('contrast',), 'ms', 'women minus men', 'C(round) + C(event_type)', scope='legal starts; modern is athlete-identified source2015+')
    for sex in ['M', 'W']:
        z = d[d.source.eq('rt_athletes') & d.event.eq('100m') & d.comp.isin(['WCH', 'OG']) & d.sex.eq(sex)].copy()
        z['time_s'] = pd.to_numeric(z.result, errors='coerce')
        z = z[z.time_s.notna()]
        add('rt_finish_' + sex, z, ('correlation', 'rt_s', 'time_s'), 'Pearson r', 'positive = slower RT, slower official100m finish', scope='finish time includes RT; not causal running effect')
    for rnd in ['F', 'SF']:
        z = d[d['round'].isin(['R1', rnd])].copy()
        z['exposure'] = z['round'].eq(rnd).astype(float)
        add('round_' + rnd + '_vs_R1', z, ('contrast',), 'ms', ('final' if rnd == 'F' else 'semifinal') + ' minus first-round heat', 'C(sex) + C(event_type)', scope='all final/heat fields; not the same-athlete fatigue effect')
    z = d[d.lane.between(1, 8)].copy()
    z['exposure'] = z.lane.ge(5).astype(float)
    add('lane_outer5to8_vs_inner1to4', z, ('contrast',), 'ms', 'outer numbered lanes5-8 minus inner1-4', 'C(sex) + C(event_type) + C(round) + C(recorded_lane_count)', scope='lanes9 excluded; recorded field size controlled; mixed sprint geometries')
    z = d[d.lane.notna()].copy()
    med = z.groupby('race_id').lane.transform('median')
    z = z[z.lane.ne(med)].copy()
    z['exposure'] = (z.lane > med[z.index]).astype(float)
    add('lane_relative_outerhalf_vs_innerhalf', z, ('contrast',), 'ms', 'outer half minus inner half of recorded lanes', 'C(sex) + C(event_type) + C(round) + C(recorded_lane_count)', scope='includes lane9; middle lane dropped for odd recorded fields')
    z = d[d.event.eq('200m') & d.lane.between(1, 8)].copy()
    z['exposure'] = z.lane.ge(5).astype(float)
    add('lane_200m_outer5to8_vs_inner1to4', z, ('contrast',), 'ms', '200m outer5-8 minus inner1-4', 'C(sex) + C(round) + C(recorded_lane_count)', scope='200m curve start; lane9 excluded')
    z = d[d.event_type.isin(['flat', 'hurdles'])].copy()
    z['exposure'] = z.event_type.eq('hurdles').astype(float)
    add('event_hurdles_vs_flat', z, ('contrast',), 'ms', 'hurdles minus flat short sprint', 'C(sex) + C(round)', scope='outdoor100/110h vs100; indoor60h vs60;200m excluded')
    z = d[d.event.isin(['100m', '200m'])].copy()
    z['exposure'] = z.event.eq('200m').astype(float)
    add('event_200m_vs_100m', z, ('contrast',), 'ms', '200m minus100m', 'C(sex) + C(round)', scope='flat outdoor100m/200m; same rows in both fits')
    classes = json.loads((HERE / 'data/literature/classifications.json').read_text())
    assert len(d) == 6408 and len(h) == 2059
    assert results['hold_registered']['n'] == 1778 and results['hold_registered']['races'] == 232
    assert results['hold_including_WIC2025']['races'] == 270
    for r in results.values():
        for k in r.get('design_rank', []):
            assert k['columns'] == k['rank'], 'nonidentified contrast'
    assert abs(results['lane_relative_outerhalf_vs_innerhalf']['within_minus_pooled']['estimate']) < 1e-09
    validation = dict(canonical_starts=6408, known_lane_starts=4776, registered_hold_starts=1778, inclusive_hold_starts=2059, all_ols_designs_full_rank=True, identical_rows_both_fits=True, relative_lane_halves_balanced=True, bootstrap_replicates=a.boot)
    result = dict(validation=validation, classifications=classes, method=dict(bootstrap=a.boot, seed_base=2026112600, interval='95% percentile bootstrap, whole races resampled within championship', pairing='same rows and controls both fits; within adds championship fixed effects or centers both correlation variables', historical_replication=False), results=results, details=details)
    (out / 'contrasts.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    rows = []
    for key, res in results.items():
        row = dict(case_id=key, classification=classes[key]['classification'], rationale=classes[key]['rationale'], **{k: details[key][k] for k in ['units', 'direction', 'controls', 'scope']}, **{k: res[k] for k in ['n', 'races', 'championships']})
        row['championships_with_both_levels'] = res.get('championships_with_both_levels', res['championships'])
        for tag in ['pooled', 'within', 'within_minus_pooled']:
            row.update({tag + '_' + k: v for k, v in res[tag].items()})
        rows.append(row)
    with (out / 'contrasts.csv').open('w', newline='', encoding='utf-8') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    (out / 'run-metadata.json').write_text(json.dumps(dict(script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), inputs='data/manifest.json', python=sys.version), indent=2), encoding='utf-8')
    print('COMPLETE', out, flush=True)
if __name__ == '__main__':
    main()
