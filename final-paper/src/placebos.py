from pathlib import Path
import os, sys, json, hashlib, argparse, itertools
HERE = Path(__file__).resolve().parents[1]
for k in ('TEMP', 'TMP', 'TMPDIR', 'MPLCONFIGDIR', 'XDG_CACHE_HOME'):
    os.environ[k] = os.environ.get('TMPDIR',str(HERE/'tmp'))
for k in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[k] = '1'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd
from scipy import stats
DESIGNS = [(1, 1), (2, 2), (2, 6), (3, 3), (5, 5), (9, 9)]

def compare(N, S, Q, A, B):

    def group(ix):
        n = N[ix].sum(axis=1)
        s = S[ix].sum(axis=1)
        q = Q[ix].sum(axis=1)
        return (n, s / n, (q - s * s / n) / (n - 1))
    na, ma, va = group(A)
    nb, mb, vb = group(B)
    diff = mb - ma
    aa = va / na
    bb = vb / nb
    se = np.sqrt(aa + bb)
    df = (aa + bb) ** 2 / (aa * aa / (na - 1) + bb * bb / (nb - 1))
    t = diff / se
    p = 2 * stats.t.sf(np.abs(t), df)
    critical = stats.t.ppf(0.975, df)
    sp2 = ((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)
    se_pooled = np.sqrt(sp2 * (1 / na + 1 / nb))
    t_ols = diff / se_pooled
    return pd.DataFrame(dict(n_A=na.astype(int), n_B=nb.astype(int), mean_A_ms=ma, mean_B_ms=mb, difference_B_minus_A_ms=diff, abs_difference_ms=np.abs(diff), se_welch_ms=se, welch_df=df, welch_t=t, p_welch=p, ci95_low_ms=diff - critical * se, ci95_high_ms=diff + critical * se, p_ols_equal_variance=2 * stats.t.sf(np.abs(t_ols), na + nb - 2)))

def summarize(frame, label):
    return dict(design=label, comparisons=len(frame), share_p_welch_lt_05=float((frame.p_welch < 0.05).mean()), count_p_welch_lt_05=int((frame.p_welch < 0.05).sum()), median_abs_difference_ms=float(frame.abs_difference_ms.median()), p95_abs_difference_ms=float(frame.abs_difference_ms.quantile(0.95)), share_p_ols_lt_05=float((frame.p_ols_equal_variance < 0.05).mean()), median_starts_A=float(frame.n_A.median()), median_starts_B=float(frame.n_B.median()))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--draws', type=int, default=10000)
    ap.add_argument('--seed', type=int, default=2026112603)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    d = __import__('systematic').h2_sample(False)[0]
    assert len(d) == 6408 and d.comp_year.nunique() == 18
    g = d.groupby('comp_year', sort=True).agg(n=('rt_ms', 'size'), sum_ms=('rt_ms', 'sum'), sum_sq_ms=('rt_ms', lambda x: float(np.square(x).sum())), mean_ms=('rt_ms', 'mean'), sample_sd_ms=('rt_ms', 'std'), label_year=('year', 'first'))
    cal = pd.read_csv(HERE / 'data/derived/races.csv')
    cal['comp_year'] = cal.comp + cal.year.astype(str)
    cal['date'] = pd.to_datetime(cal.date, errors='coerce')
    dates = cal.groupby('comp_year').date.agg(first_date='min', last_date='max')
    g = g.join(dates)
    g['calendar_year'] = g.first_date.dt.year.fillna(g.label_year).astype(int)
    g['calendar_order_within_year'] = g.first_date.dt.dayofyear.fillna(0).astype(int)
    g['date_resolution'] = np.where(g.first_date.notna(), 'actual race dates', 'year only; sole championship in that year')
    g = g.sort_values(['calendar_year', 'calendar_order_within_year'])
    names = g.index.to_numpy()
    N = g.n.to_numpy()
    S = g.sum_ms.to_numpy()
    Q = g.sum_sq_ms.to_numpy()
    C = len(g)
    g.reset_index().to_csv(out / 'championship_sufficient_statistics.csv', index=False)
    checks = []

    def validate(row, A, B, label):
        x = d[d.comp_year.isin(names[A])].rt_ms.to_numpy()
        y = d[d.comp_year.isin(names[B])].rt_ms.to_numpy()
        tt = stats.ttest_ind(y, x, equal_var=False)
        assert np.isclose(y.mean() - x.mean(), row.difference_B_minus_A_ms, atol=1e-10)
        assert np.isclose(tt.statistic, row.welch_t, atol=1e-10)
        assert np.isclose(tt.pvalue, row.p_welch, atol=1e-12, rtol=1e-08)
        checks.append(dict(label=label, validated_direct_start_level_welch=True, n_A=len(x), n_B=len(y)))
    cutrows = []
    for i in range(1, C):
        A = np.arange(i)
        B = np.arange(i, C)
        v = compare(N, S, Q, A[None], B[None])
        validate(v.iloc[0], A, B, 'chronological_cut_' + str(i))
        v.insert(0, 'cut_id', i)
        v.insert(1, 'preceding_championship', names[i - 1])
        v.insert(2, 'following_championship', names[i])
        v['same_calendar_year'] = bool(g.calendar_year.iloc[i - 1] == g.calendar_year.iloc[i])
        v['earlier_calendar_year'] = int(g.calendar_year.iloc[i - 1])
        v['later_calendar_year'] = int(g.calendar_year.iloc[i])
        v['A_championships'] = '|'.join(names[A])
        v['B_championships'] = '|'.join(names[B])
        v['n_championships_A'] = i
        v['n_championships_B'] = C - i
        cutrows.append(v)
    cuts = pd.concat(cutrows, ignore_index=True)
    assert len(cuts) == 17
    cuts.to_csv(out / 'all_17_chronological_cuts.csv', index=False)
    unique_year = cuts[~cuts.same_calendar_year].copy()
    unique_year.to_csv(out / 'unique_calendar_year_cuts.csv', index=False)
    summaries = []
    all_draws = []
    rng = np.random.default_rng(a.seed)
    for ka, kb in DESIGNS:
        perms = rng.permuted(np.tile(np.arange(C), (a.draws, 1)), axis=1)
        A = np.sort(perms[:, :ka], axis=1)
        B = np.sort(perms[:, ka:ka + kb], axis=1)
        assert all((not set(x).intersection(y) for x, y in zip(A, B)))
        v = compare(N, S, Q, A, B)
        validate(v.iloc[0], A[0], B[0], f'random_{ka}v{kb}_first_draw')
        v.insert(0, 'design', f'{ka}v{kb}')
        v.insert(1, 'draw_id', np.arange(1, a.draws + 1))
        v['A_championships'] = ['|'.join(names[ix]) for ix in A]
        v['B_championships'] = ['|'.join(names[ix]) for ix in B]
        v['n_championships_A'] = ka
        v['n_championships_B'] = kb
        canonical = [tuple(sorted((x, y))) if ka == kb else (x, y) for x, y in zip(v.A_championships, v.B_championships)]
        sm = summarize(v, f'{ka}v{kb}')
        sm['unique_partitions_observed'] = len(set(canonical))
        sm['symmetric_group_labels_collapsed_for_unique_count'] = ka == kb
        sm['sentence'] = f"With fake groups of {ka} versus {kb} championships, {100 * sm['share_p_welch_lt_05']:.1f}% of start-level Welch tests gave p < .05; the median absolute difference was {sm['median_abs_difference_ms']:.2f} ms and the 95th percentile was {sm['p95_abs_difference_ms']:.2f} ms."
        summaries.append(sm)
        all_draws.append(v)
        print(json.dumps(sm), flush=True)
    draws = pd.concat(all_draws, ignore_index=True)
    assert len(draws) == 6 * a.draws
    draws.to_csv(out / 'all_random_splits.csv', index=False)
    pd.DataFrame(summaries).to_csv(out / 'design_summary.csv', index=False)
    cs = [summarize(cuts, 'all17_chronological_cuts'), summarize(unique_year, 'unique_calendar_year_cuts')]
    pd.DataFrame(cs).to_csv(out / 'calendar_summary.csv', index=False)
    result = dict(method=dict(seed=a.seed, draws_per_design=a.draws, total_random_splits=len(draws), test='two-sided start-level Welch; ignores race/championship clustering', sensitivity='equal-variance pooled-start OLS/group t-test', effect='group B pooled-start mean minus group A pooled-start mean, milliseconds', sampling='uniform ordered disjoint championship groups without replacement within draw; draws may repeat partitions', null_interpretation='observed-data pseudo-label check, not causal null or pure measurement proof', chronology='actual race dates where present; OG2020 occurred2021; older unique-year WCH sorted by year'), design_summary=summaries, calendar_summary=cs, validation=checks)
    (out / 'summary.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    (out / 'run-metadata.json').write_text(json.dumps(dict(script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), inputs='data/manifest.json', python=sys.version), indent=2), encoding='utf-8')
    print('CALENDAR', json.dumps(cs), flush=True)
    print('COMPLETE', out, flush=True)
if __name__ == '__main__':
    main()
