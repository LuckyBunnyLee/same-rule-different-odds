from __future__ import annotations
import _env
import argparse
import json
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
import patsy
from scipy import stats
import rtdist
from common import ROUND_ORDER, add_common_args, attach_races, data_path, dedupe_sources, load_fp_sources, load_races, load_rt, num, resolve_out, valid_rt_mask, write_result
from fp_models import FX as FX_WITHIN
from lmm import fit_formula
HAUGEN_R = 0.16
P_NONTRIVIAL = 0.05
MATERIAL_MS = 10.0
THRESH_FIORE_S, THRESH_BROSNAN_S = (0.094, 0.119)
BARRIER_Q = 0.001
FP_CENTRE = 1.78
FAMILIES = ('exgauss', 'slognorm', 'swald')
PRIMARY_FAMILY, PRIMARY_SEX = ('exgauss', 'M')
EXCLUDE_HOLD_COMPS = ('WIC2025',)
FX_NOCHAMP = "C(sex, Treatment('M')) + C(round, Treatment('R1')) + C(event_type, Treatment('flat'))"
Z975 = 1.959963984540054

def pearson(x, y) -> float:
    x, y = (np.asarray(x, float), np.asarray(y, float))
    xc, yc = (x - x.mean(), y - y.mean())
    return float(xc @ yc / np.sqrt(xc @ xc * (yc @ yc)))

def fisher_ci(r: float, n: int) -> tuple[float, float]:
    z, se = (np.arctanh(r), 1.0 / np.sqrt(n - 3))
    return (float(np.tanh(z - Z975 * se)), float(np.tanh(z + Z975 * se)))

def naive_p(r: float, n: int) -> float:
    t = r * np.sqrt((n - 2) / (1 - r * r))
    return float(2 * stats.t.sf(abs(t), n - 2))

def race_sums(x, y, race_codes, n_races) -> np.ndarray:
    x, y = (np.asarray(x, float), np.asarray(y, float))
    return np.stack([np.bincount(race_codes, minlength=n_races).astype(float), np.bincount(race_codes, x, n_races), np.bincount(race_codes, y, n_races), np.bincount(race_codes, x * x, n_races), np.bincount(race_codes, y * y, n_races), np.bincount(race_codes, x * y, n_races)])

def r_from_totals(T) -> np.ndarray:
    T = np.asarray(T, float)
    n, sx, sy, sxx, syy, sxy = (T[..., i] for i in range(6))
    return (n * sxy - sx * sy) / np.sqrt((n * sxx - sx ** 2) * (n * syy - sy ** 2))

def r_centred_from_totals(Tc) -> np.ndarray:
    Tc = np.asarray(Tc, float)
    n, sx, sy, sxx, syy, sxy = (Tc[..., i] for i in range(6))
    cxy = (sxy - sx * sy / n).sum(-1)
    cxx = (sxx - sx ** 2 / n).sum(-1)
    cyy = (syy - sy ** 2 / n).sum(-1)
    return cxy / np.sqrt(cxx * cyy)

def strat_multiplicities(race_group, n_boot: int, rng) -> np.ndarray:
    race_group = np.asarray(race_group)
    K = np.zeros((n_boot, len(race_group)))
    rows = np.arange(n_boot)[:, None]
    for g in np.unique(race_group):
        ids = np.flatnonzero(race_group == g)
        draw = rng.integers(0, len(ids), size=(n_boot, len(ids)))
        np.add.at(K, (rows, ids[draw]), 1.0)
    return K

def rowwise_r(X, Y) -> np.ndarray:
    Yc = Y - Y.mean(1, keepdims=True)
    if np.ndim(X) == 1:
        Xc = X - X.mean()
        return Yc @ Xc / np.sqrt((Yc ** 2).sum(1) * (Xc @ Xc))
    Xc = X - X.mean(1, keepdims=True)
    return (Xc * Yc).sum(1) / np.sqrt((Xc ** 2).sum(1) * (Yc ** 2).sum(1))

def centre_rows(M, onehot, counts) -> np.ndarray:
    return M - M @ onehot / counts @ onehot.T

def summarize_r(r, thr: float=HAUGEN_R) -> dict:
    r = np.asarray(r, float)
    q = np.percentile(r, [2.5, 50, 97.5])
    p_ge, p_abs = (float((r >= thr).mean()), float((np.abs(r) >= thr).mean()))
    return {'mean': float(r.mean()), 'sd': float(r.std(ddof=1)), 'q025': float(q[0]), 'q50': float(q[1]), 'q975': float(q[2]), 'p_ge': p_ge, 'p_absge': p_abs, 'mc_se_p_ge': float(np.sqrt(p_ge * (1 - p_ge) / len(r))), 'n_sims': int(len(r))}

def reml_between_within_sd(values, groups) -> tuple[float, float]:
    df = pd.DataFrame({'y': np.asarray(values, float), 'g': np.asarray(groups).astype(str)})
    f = fit_formula('1', df, 'y', ['g'], method='REML')
    return (float(np.sqrt(f.var_comp['g'])), float(np.sqrt(f.sigma2)))

def barrier_ms(family: str, params: dict, q: float=BARRIER_Q) -> float:
    return 1000.0 * rtdist.quantile(family, params, q)

def dersimonian_laird(est, se) -> dict:
    est, se = (np.asarray(est, float), np.asarray(se, float))
    w = 1.0 / se ** 2
    k = len(est)
    mu = float((w * est).sum() / w.sum())
    Q = float((w * (est - mu) ** 2).sum())
    c = float(w.sum() - (w ** 2).sum() / w.sum())
    tau2 = max(0.0, (Q - (k - 1)) / c)
    return {'tau': float(np.sqrt(tau2)), 'Q': Q, 'p': float(stats.chi2.sf(Q, k - 1)), 'k': k, 'mu_fixed': mu}

def h1_sample(mock: bool):
    fp_all, fused = load_fp_sources(mock, 'seiko')
    fp = fp_all.copy()
    for cy in EXCLUDE_HOLD_COMPS:
        fp = fp[~fp['race_id'].str.startswith(cy + '-')].copy()
    rt, rused = load_rt(mock, 'athletes')
    races, raced = load_races(mock)
    rt = attach_races(rt, races)
    rt['valid'] = valid_rt_mask(rt)
    d = rt[rt['valid']].merge(fp, on='race_id', how='inner')
    d['rt_ms'] = d['rt_s'] * 1000
    ak = d['athlete_key'].astype(object)
    d['athlete_id2'] = np.where(ak.isna(), 'anon_' + d.index.astype(str), ak.astype(str))
    d['fp_c100'] = (d['foreperiod_s'] - FP_CENTRE) * 10.0
    d_all = rt[rt['valid']].merge(fp_all, on='race_id', how='inner')
    return (d, d_all, fused + rused + raced)

def design_arrays(d: pd.DataFrame) -> dict:
    comps = sorted(d['comp_year'].unique())
    race_codes, race_levels = pd.factorize(d['race_id'], sort=True)
    ath_codes, _ = pd.factorize(d['athlete_id2'], sort=True)
    champ_idx = d['comp_year'].map({c: i for i, c in enumerate(comps)}).to_numpy()
    race_champ = pd.Series(champ_idx).groupby(race_codes).first().to_numpy()
    onehot = np.eye(len(comps))[champ_idx]
    return {'comps': comps, 'race_idx': race_codes, 'n_race': len(race_levels), 'ath_idx': ath_codes, 'n_ath': int(ath_codes.max()) + 1, 'champ_idx': champ_idx, 'race_champ': race_champ, 'onehot': onehot, 'counts': onehot.sum(0), 'W': d['foreperiod_s'].to_numpy(float), 'N': len(d)}

def naive_block(x, y, D: dict, n_boot: int, rng, label: str) -> dict:
    x, y = (np.asarray(x, float), np.asarray(y, float))
    S = race_sums(x, y, D['race_idx'], D['n_race'])
    K = strat_multiplicities(D['race_champ'], n_boot, rng)
    r_u = pearson(x, y)
    boot_u = r_from_totals(K @ S.T)
    Tc_full = np.stack([S[:, D['race_champ'] == c].sum(1) for c in range(len(D['comps']))])
    r_c = float(r_centred_from_totals(Tc_full[None])[0])
    Tc_boot = np.stack([K[:, D['race_champ'] == c] @ S[:, D['race_champ'] == c].T for c in range(len(D['comps']))], axis=1)
    boot_c = r_centred_from_totals(Tc_boot)
    n = len(x)
    out = {}
    for tag, r_, bt in (('pooled', r_u, boot_u), ('centred', r_c, boot_c)):
        lo, hi = np.percentile(bt, [2.5, 97.5])
        out[tag] = {'r': r_, 'boot_lo': float(lo), 'boot_hi': float(hi), 'naive_ci': fisher_ci(r_, n), 'naive_p': naive_p(r_, n), 'n': n, 'n_races': int(D['n_race']), 'label': label}
    return out

def haugen_layout(design: dict):
    K, H = (int(design['n_champs']), int(design['heats_per_champ']))
    m = float(design['starts_per_heat'])
    spa = max(1.0, float(design.get('starts_per_athlete', 1.0)))
    per_champ = int(np.floor(H * m + 0.5))
    base, extra_ = divmod(per_champ, H)
    sizes = np.array([base + 1] * extra_ + [base] * (H - extra_))
    heat_champ = np.repeat(np.arange(K), H)
    start_heat = np.repeat(np.arange(K * H), np.tile(sizes, K))
    start_champ = heat_champ[start_heat]
    ath = np.empty(len(start_heat), int)
    nxt = 0
    for c in range(K):
        idx = np.flatnonzero(start_champ == c)
        na = max(int(np.ceil(len(idx) / spa)), int(sizes.max()))
        ath[idx] = nxt + np.arange(len(idx)) % na
        nxt += na
    return (heat_champ, start_heat, start_champ, ath, nxt)

def _truncnorm_rows(mean, sd, shape, lo, hi, rng, max_iter=500):
    x = mean + rng.standard_normal(shape) * sd
    for _ in range(max_iter):
        bad = (x < lo) | (x > hi)
        if not bad.any():
            break
        x = np.where(bad, mean + rng.standard_normal(shape) * sd, x)
    return np.clip(x, lo, hi)

def sim_haugen(design: dict, par: dict, sims: int, rng, chunk=200) -> np.ndarray:
    heat_champ, start_heat, start_champ, ath, n_ath = haugen_layout(design)
    K, n_heat, N = (int(design['n_champs']), len(heat_champ), len(start_heat))
    lo, hi = (float(design['hold_lo_s']), float(design['hold_hi_s']))
    mode = str(design.get('truncate', 'none'))
    out = []
    for s0 in range(0, sims, chunk):
        S = min(chunk, sims - s0)
        if mode == 'champ_mean':
            cm = _truncnorm_rows(par['hold_mean_s'], par['sd_hold_between_s'], (S, K), lo, hi, rng)
        else:
            cm = par['hold_mean_s'] + rng.standard_normal((S, K)) * par['sd_hold_between_s']
        if mode == 'heat':
            hold = _truncnorm_rows(cm[:, heat_champ], par['sd_hold_within_s'], (S, n_heat), lo, hi, rng)
        else:
            hold = cm[:, heat_champ] + rng.standard_normal((S, n_heat)) * par['sd_hold_within_s']
        g = rng.standard_normal((S, K)) * par['sd_champ_ms']
        u = rng.standard_normal((S, n_heat)) * par['sd_race_ms']
        a = rng.standard_normal((S, n_ath)) * par['sd_athlete_ms']
        e = rng.standard_normal((S, N)) * par['sd_residual_ms']
        Y = g[:, start_champ] + u[:, start_heat] + a[:, ath] + e
        out.append(rowwise_r(hold[:, start_heat], Y))
    return np.concatenate(out)

def h2_sample(mock: bool):
    rt, used = load_rt(mock)
    races, rused = load_races(mock)
    rt = attach_races(dedupe_sources(rt), races)
    rt['valid'] = valid_rt_mask(rt)
    v = rt[rt['valid']].copy()
    v['rt_ms'] = v['rt_s'] * 1000.0
    ak = v['athlete_key'].astype(object)
    miss = ak.isna() | (ak.astype(str) == 'None')
    v['athlete_id2'] = np.where(miss, 'anon_' + v.index.astype(str), ak.astype(str))
    rounds_present = [r for r in ROUND_ORDER if r in set(v['round'])]
    v['round'] = pd.Categorical(v['round'], categories=rounds_present + sorted(set(v['round']) - set(rounds_present)))
    return (v, used + rused)

def championship_offsets(v: pd.DataFrame):
    mf = fit_formula(FX_NOCHAMP + ' + C(comp_year, Sum)', v, 'rt_ms', ['race_id', 'athlete_id2'], method='ML')
    levels = sorted(v['comp_year'].unique())
    idx = [i for i, n in enumerate(mf.names) if n.startswith('C(comp_year, Sum)')]
    L = np.zeros((len(levels), len(mf.names)))
    for j in range(len(levels)):
        if j < len(idx):
            L[j, idx[j]] = 1.0
        else:
            L[j, idx] = -1.0
    off = L @ mf.beta
    se = np.sqrt(np.diag(L @ mf.cov_beta @ L.T))
    chol = np.linalg.cholesky(mf.cov_beta[np.ix_(idx, idx)])
    Xmf = patsy.dmatrix(mf.design_info, v, return_type='dataframe').to_numpy()
    re_cols = [i for i, n in enumerate(mf.names) if n.startswith(('C(round', 'C(event_type'))]
    comp_shift_ms = Xmf[:, re_cols] @ mf.beta[re_cols]
    return (levels, off, se, L[:, idx], chol, comp_shift_ms)

def _fit(x, fam, lo, hi, start=None):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        with np.errstate(all='ignore'):
            return rtdist.fit_family(x, fam, lo, hi, start=start)
ERA_POOLS = {'pre2003': ('WCH1999', 'WCH2001'), '2003_2009': ('WCH2003', 'WCH2005', 'WCH2007', 'WCH2009'), 'zt': ('WCH2011', 'WCH2013', 'WCH2015', 'WCH2017', 'WCH2019', 'WCH2022', 'WCH2023', 'WCH2025', 'OG2020', 'OG2024')}
WIC_ZT = ('WIC2024', 'WIC2025')
HAUGEN_K = {'pre2003': 5, '2003_2009': 5, 'zt': 2}
HAN_K = (11, 8)
PUB_HAUGEN_MS, PUB_HAN_MS = (30.0, -4.0)
P_FLIP = 0.1
CONTRASTS = {'c1': ('2003_2009', 'pre2003'), 'c2': ('zt', '2003_2009'), 'c3': ('zt', 'pre2003'), 'c4': ('zt', 'pre2010')}
PARAM_DESIGNS = {'c1': ('haugen', 5, 5), 'c2': ('haugen', 2, 5), 'c3': ('haugen', 2, 5), 'c4': ('han',) + HAN_K}
FIORE_TAILS = (0.01, 0.001, 0.0001)
GH_X, GH_W = np.polynomial.hermite_e.hermegauss(80)
GH_W = GH_W / np.sqrt(2 * np.pi)

def gg_cdf(y, mu, sigma, nu):
    from scipy import special
    theta = 1.0 / (np.asarray(sigma, float) ** 2 * nu ** 2)
    z = (y / np.asarray(mu, float)) ** nu
    return special.gammaincc(theta, theta * z) if nu < 0 else special.gammainc(theta, theta * z)

def fiore_p(y: float, p: dict, v: float | None=None) -> float:
    sig = np.exp(p['gamma0'] + p['tau_h'] * GH_X)
    if v is None:
        mu = np.exp(p['beta0'] + p['tau_v'] * GH_X)
        return float(GH_W @ gg_cdf(y, mu[:, None], sig[None, :], p['nu']) @ GH_W)
    return float(gg_cdf(y, np.exp(p['beta0'] + v), sig, p['nu']) @ GH_W)

def fiore_barrier_ms(q: float, p: dict, v: float | None=None) -> float:
    from scipy import optimize
    return 1000.0 * optimize.brentq(lambda y: fiore_p(y, p, v) - q, 0.01, 0.3, xtol=1e-12)

def parse_venue_pdf(path) -> dict:
    import re
    import zlib
    b = Path(path).read_bytes()
    m = re.search(b'stream\\r?\\n', b)
    t = zlib.decompress(b[m.end():b.find(b'endstream', m.end())].rstrip(b'\r\n')).decode('latin-1')
    f = '(-?\\d+\\.\\d+)'
    circles = [(float(a), float(c), float(e), float(g_)) for a, _, c, e, g_ in re.findall(f'{f} {f} m\\s+\\S+ \\S+ \\S+ \\S+ \\S+ {f} c\\s+\\S+ \\S+ \\S+ \\S+ {f} \\S+ c\\s+\\S+ \\S+ \\S+ \\S+ \\S+ {f} c', t)]
    cents = [((x0 + x1) / 2, (ytop + ybot) / 2) for x0, ytop, x1, ybot in circles]
    labels = [(float(y_), float(val)) for y_, val in re.findall(f'9\\.00 0\\.00 0\\.00 9\\.00 \\S+ {f} Tm \\((-?\\d\\.\\d\\d)\\) Tj', t)]
    ticks = sorted({float(y_) for y_ in re.findall(f'40\\.51 {f} m\\s+43\\.25 \\S+ l', t)})
    years = [(float(x_), int(yr)) for x_, yr in re.findall(f'9\\.00 0\\.00 0\\.00 9\\.00 {f} \\S+ Tm \\((\\d{{4}})\\) Tj', t)]
    vgrid = sorted({float(x_) for x_, y0, x2, y1 in re.findall(f'{f} {f} m\\s+{f} {f} l', t) if x_ == x2 and abs(float(y1) - float(y0)) > 150})
    out = {'calibration': {}}
    for panel, keep in (('top', lambda y_: y_ > 234.0), ('bottom', lambda y_: y_ < 234.0)):
        tk = [y_ for y_ in ticks if keep(y_)]
        lb = sorted([(y_, val) for y_, val in labels if keep(y_)])
        yy, vv = (np.array(tk[:len(lb)]), np.array([val for _, val in lb]))
        slope, icpt = np.polyfit(yy, vv, 1)
        resid = float(np.abs(vv - (icpt + slope * yy)).max())
        yrs = sorted({yr for x_, yr in years})
        out['calibration'][panel] = {'per_point': float(slope), 'intercept': float(icpt), 'max_tick_residual': resid}
        eff = {}
        for cx, cy in cents:
            if keep(cy):
                j = int(np.argmin([abs(cx - gx) for gx in vgrid]))
                eff[yrs[j]] = float(icpt + slope * cy)
        out[panel] = dict(sorted(eff.items()))
    return out

def run_h5(args, numbers, tables, extra):
    pp = pd.read_csv(args.fiore_params, encoding='utf-8-sig')
    inputs = [Path(args.fiore_params)]
    rows, repro_ok = ([], True)
    for _, r in pp.iterrows():
        p = {k: float(r[k]) for k in ('beta0', 'gamma0', 'nu', 'tau_v', 'tau_h')}
        s = str(r['set'])
        pm = {y: fiore_p(y, p) for y in (0.08, 0.09, 0.1)}
        bm = {q: fiore_barrier_ms(q, p) for q in FIORE_TAILS}
        b_med = fiore_barrier_ms(0.001, p, 0.0)
        bq = {q: fiore_barrier_ms(0.001, p, p['tau_v'] * stats.norm.ppf(q)) for q in (0.025, 0.25, 0.75, 0.975)}
        rel = abs(pm[0.1] - r['pub_p_lt100']) / r['pub_p_lt100']
        diffs = {q: bm[q] - 1000 * r[f'pub_barrier_{t}_s'] for q, t in zip(FIORE_TAILS, ('1e2', '1e3', '1e4'))}
        ok = bool(rel <= 0.05 and all((abs(d_) <= 1.0 for d_ in diffs.values())))
        repro_ok &= ok
        rows.append({'set': s, 'p_lt080': pm[0.08], 'p_lt090': pm[0.09], 'p_lt100': pm[0.1], 'pub_p_lt080': r['pub_p_lt080'], 'pub_p_lt090': r['pub_p_lt090'], 'pub_p_lt100': r['pub_p_lt100'], **{f'barrier_{t}_ms': bm[q] for q, t in zip(FIORE_TAILS, ('1e2', '1e3', '1e4'))}, **{f'pub_barrier_{t}_ms': 1000 * r[f'pub_barrier_{t}_s'] for t in ('1e2', '1e3', '1e4')}, 'median_venue_barrier_1e3_ms': b_med, 'median_venue_p_lt100': fiore_p(0.1, p, 0.0), **{f'venue_q{int(q * 1000):03d}_barrier_ms': bq[q] for q in bq}, 'reproduced': ok})
        numbers[f'h5_{s}_p_lt100'] = num(float(f'{pm[0.1]:.4g}'), desc=f'H5 Fiore et al. 2025 model ({s}; published parameters): marginal P(RT<0.100) over venue and heat (quadrature)', published=float(r['pub_p_lt100']), rel_diff=float(f'{rel:.3g}'), p_lt080=float(f'{pm[0.08]:.4g}'), p_lt090=float(f'{pm[0.09]:.4g}'))
        numbers[f'h5_{s}_barrier_1e3_ms'] = num(round(bm[0.001], 3), unit='ms', desc=f'H5 Fiore et al. model ({s}): 1e-3 barrier of the marginal distribution', published_ms=float(1000 * r['pub_barrier_1e3_s']), barrier_1e2_ms=float(f'{bm[0.01]:.5g}'), barrier_1e4_ms=float(f'{bm[0.0001]:.5g}'), max_abs_diff_ms=float(f'{max((abs(d_) for d_ in diffs.values())):.3g}'))
        numbers[f'h5_{s}_median_venue_barrier_1e3_ms'] = num(round(b_med, 3), unit='ms', desc=f'H5 Fiore et al. model ({s}): 1e-3 barrier at the median venue (venue effect 0; heat integrated)')
        numbers[f'h5_{s}_marginal_minus_median_ms'] = num(round(bm[0.001] - b_med, 3), unit='ms', desc=f'H5 ({s}): marginal minus median-venue 1e-3 barrier (what averaging over venues does)')
        from scipy import optimize
        b0_implied = optimize.brentq(lambda b0: fiore_p(0.1, {**p, 'beta0': b0}) - float(r['pub_p_lt100']), -2.3, -1.5, xtol=1e-10)
        numbers[f'h5_{s}_implied_beta0'] = num(round(b0_implied, 4), desc=f'H5 POST-HOC diagnostic (addendum 5): intercept beta0 that reproduces the published P(RT<0.100) of set {s} with its other printed parameters', printed_beta0=p['beta0'])
        numbers[f'h5_{s}_venue_range95_ms'] = num(round(bq[0.975] - bq[0.025], 3), unit='ms', desc=f"H5 ({s}): 1e-3 barrier at the 97.5th minus the 2.5th percentile venue of N(0, tau_v^2) - how far venue moves the barrier inside Fiore et al.'s own model", q025_barrier_ms=float(f'{bq[0.025]:.5g}'), q975_barrier_ms=float(f'{bq[0.975]:.5g}'), iqr_range_ms=float(f'{bq[0.75] - bq[0.25]:.4g}'))
    tables['h5_fiore'] = pd.DataFrame(rows)
    if args.fiore_venue_pdf:
        inputs.append(Path(args.fiore_venue_pdf))
        ve = parse_venue_pdf(args.fiore_venue_pdf)
        p0 = {k: float(pp.loc[pp['set'] == 'men_incl2022', k].iloc[0]) for k in ('beta0', 'gamma0', 'nu', 'tau_v', 'tau_h')}
        yrow = [{'year': yr, 'venue_effect': e, 'barrier_1e3_ms': fiore_barrier_ms(0.001, p0, e), 'p_lt100': fiore_p(0.1, p0, e), 'effect_excl2022': ve['bottom'].get(yr, np.nan)} for yr, e in ve['top'].items()]
        yt = pd.DataFrame(yrow)
        tables['h5_venue_years'] = yt
        extra['h5_pdf_calibration'] = ve['calibration']
        lo_r, hi_r = (yt.loc[yt['barrier_1e3_ms'].idxmin()], yt.loc[yt['barrier_1e3_ms'].idxmax()])
        numbers['h5_years_barrier_range_ms'] = num(round(float(hi_r['barrier_1e3_ms'] - lo_r['barrier_1e3_ms']), 3), unit='ms', desc="H5 secondary: range of the 1e-3 barrier across the 13 WCH venues (1999-2023) using each venue's own effect read from Fiore et al.'s vector figure (removed from the published paper), men incl. 2022", min_year=int(lo_r['year']), min_ms=float(f"{lo_r['barrier_1e3_ms']:.5g}"), max_year=int(hi_r['year']), max_ms=float(f"{hi_r['barrier_1e3_ms']:.5g}"), n_years=int(len(yt)), max_tick_residual=float(f"{max((c_['max_tick_residual'] for c_ in ve['calibration'].values())):.3g}"))
        shared = [yr for yr in ve['top'] if yr in ve['bottom']]
        shift = float(np.mean([ve['top'][yr] for yr in shared]) - np.mean([ve['bottom'][yr] for yr in shared]))
        numbers['h5_pdf_excl2022_intercept_shift'] = num(round(shift, 4), desc="H5 POST-HOC diagnostic (addendum 5): mean venue effect over the 12 shared years in the figure's top panel (model incl. 2022) minus the bottom panel (model excl. 2022) - the intercept change that removing 2022 implies", n_years=len(shared))
        e22 = ve['top'].get(2022)
        if e22 is not None:
            numbers['h5_year2022_barrier_1e3_ms'] = num(round(fiore_barrier_ms(0.001, p0, e22), 3), unit='ms', desc='H5 secondary: 1e-3 barrier at the 2022 venue (its effect read from the figure), men incl. 2022', venue_effect=float(f'{e22:.5g}'), p_lt100=float(f'{fiore_p(0.1, p0, e22):.4g}'))
    numbers['h5_verdict_reproduced'] = num('REPRODUCED' if repro_ok else 'NOT REPRODUCED', desc='pre-registered H5 reproduction verdict (addendum 3): every published marginal P(RT<0.100) within 5% and every published barrier within 1 ms', sets={row['set']: bool(row['reproduced']) for row in rows})
    x = numbers['h5_men_incl2022_venue_range95_ms']['value']
    numbers['h5_verdict_venue'] = num("VENUE MATERIAL WITHIN FIORE ET AL.'S MODEL" if x >= MATERIAL_MS else 'NOT MATERIAL', desc='pre-registered H5 venue verdict: 1e-3 barrier range between the 2.5th and 97.5th percentile venues (men incl. 2022) >= 10 ms', range_ms=x)
    return inputs
