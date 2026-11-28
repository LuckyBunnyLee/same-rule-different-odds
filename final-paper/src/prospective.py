from pathlib import Path
import os, sys
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(os.environ['REPRO_OUTPUT_DIR'])
for key in ('TEMP', 'TMP', 'TMPDIR'):
    os.environ[key] = os.environ['TMPDIR']
os.environ['MPLCONFIGDIR'] = os.environ['MPLCONFIGDIR']
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
for key in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[key] = '1'
sys.dont_write_bytecode = True
import argparse, hashlib, json, math, platform, time
from functools import lru_cache
from replay_clock import schedule
import numpy as np
import pandas as pd
from scipy import stats
ROUNDS = {'PR': 0, 'R1': 1, 'RP': 2, 'SF': 3, 'F': 4}
TARGET = ['WCH2017', 'WCH2019', 'OG2020', 'WCH2022', 'WCH2023', 'WIC2024', 'OG2024', 'WIC2025', 'WCH2025']
LINES = {'100m': 'straight100', '100mH': 'straight100', '110mH': 'straight110H', '200m': 'bend200', '60m': 'indoor60', '60mH': 'indoor60'}

def write_csv(out, name, rows):
    d = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    with (out / name).open('x', encoding='utf-8', newline='') as f:
        d.to_csv(f, index=False, lineterminator='\n')
    return d

def write_json(out, name, obj):
    with (out / name).open('x', encoding='utf-8') as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write('\n')

@lru_cache(maxsize=None)
def rank_indices(n, ci='exact'):
    if n < 6:
        return None
    if ci == 'legacy':
        return (max(0, int(math.floor(n / 2 - 1.96 * math.sqrt(n) / 2)) - 1), min(n - 1, int(math.ceil(n / 2 + 1.96 * math.sqrt(n) / 2))))
    k = int(stats.binom.ppf(0.025, n, 0.5))
    return (k - 1, n - k)

def summary(vals, ci='exact'):
    n = len(vals)
    if not n:
        return dict(n=0, estimate=np.nan, lo=-np.inf, hi=np.inf, sd=np.nan, iqr=np.nan, mad=np.nan)
    v = np.sort(vals)
    ix = rank_indices(n, ci)
    m = float(np.median(v))
    return dict(n=n, estimate=m, lo=float(v[ix[0]]) if ix else -np.inf, hi=float(v[ix[1]]) if ix else np.inf, sd=float(np.std(v, ddof=1)) if n > 1 else np.nan, iqr=float(np.subtract(*np.quantile(v, [0.75, 0.25]))), mad=float(np.median(np.abs(v - m))))

def alarms(s):
    return s['n'] >= 25 and abs(s['estimate']) > 10 and (s['lo'] > 0 or s['hi'] < 0)

def halfup(x):
    return np.floor(np.asarray(x) + 0.5)

def load():
    raw = pd.read_csv(ROOT / 'data/starts.csv', keep_default_na=False)
    raw['rt_ms'] = pd.to_numeric(raw.rt, errors='coerce') * 1000
    raw['line'] = raw.event.map(LINES)
    raw['round_rank'] = raw['round'].map(ROUNDS)
    raw['source_index'] = np.arange(len(raw))
    raw['valid_cal'] = raw.ruling.eq('valid') & raw.rt_ms.between(100, 300) & raw.athlete.ne('') & raw.date.ne('')
    assert raw.line.notna().all() and raw.round_rank.notna().all()
    comp = pd.read_csv(OUTPUT / 'impact/tables/field_composition.csv')
    raw = raw.merge(comp[['start_id', 'composition_ms']], on='start_id', validate='one_to_one')
    assert len(raw) == 6452
    assert int((raw.ruling.eq('valid') & raw.rt_ms.between(100, 300)).sum()) == 6408
    spans = raw[raw.date.ne('')].groupby('championship').date.agg(['min', 'max'])
    history_rows = []
    raw['difference_ms'] = np.nan
    for c in TARGET:
        prior = spans.index[spans['max'] < spans.loc[c, 'min']].tolist()
        h = raw[raw.championship.isin(prior) & raw.valid_cal].groupby(['athlete', 'event_type']).rt_ms.mean()
        for i, r in raw[raw.championship.eq(c) & raw.valid_cal].iterrows():
            key = (r.athlete, r.event_type)
            if key in h:
                raw.loc[i, 'difference_ms'] = r.rt_ms - h.loc[key]
        history_rows.append(dict(championship=c, begin=spans.loc[c, 'min'], end=spans.loc[c, 'max'], prior_championships=';'.join(prior), prior_valid_starts=int((raw.championship.isin(prior) & raw.valid_cal).sum()), returning_starts=int(raw[raw.championship.eq(c)].difference_ms.notna().sum())))
    clock=schedule()
    target=raw.championship.isin(TARGET)
    assert all(r.race_id in clock and r.date==clock[r.race_id]['date'] for r in raw[target].itertuples())
    raw['sched_start_local']=raw.race_id.map({k:v['sched_start_local']for k,v in clock.items()}).fillna('')
    raw['timetable_no']=raw.race_id.map({k:v['timetable_no']for k,v in clock.items()})
    return (raw, history_rows)

def races_for(g, ordering='timetable', rng=None):
    races = []
    for rid, cell in g.groupby('race_id', sort=False):
        r = cell.iloc[0]
        assert cell.date.nunique() == 1 and cell.line.nunique() == 1
        races.append(dict(id=rid, date=r.date, rnd=r['round'], rr=int(r.round_rank), heat=int(r.heat), line=r.line, event=r.event, sex=r.sex, first=int(cell.source_index.min()), indices=cell.index.to_numpy(), diffs=cell.difference_ms.dropna().to_numpy(), athletes=cell.loc[cell.difference_ms.notna(), 'athlete'].tolist()))
    if ordering=='timetable':
        clock=schedule();races.sort(key=lambda r:(r['date'],clock[r['id']]['seconds'],r['heat'],r['id']))
    elif ordering=='round_heat_control':
        races.sort(key=lambda r:(r['date'],r['rr'],r['heat'],r['id']))
    else:raise ValueError('Unknown replay ordering: '+ordering)
    return races

def replay(raw, version, ordering='timetable', lag='race', ci='exact', rng=None):
    timeline = []
    alarms_out = []
    freezes = []
    spreads = []
    for c in TARGET:
        g = raw[raw.championship.eq(c)]
        races = races_for(g, ordering, rng)
        scopes = ['whole'] if version == 'W' else sorted(g.line.unique())
        state = {s: dict(vals=[], athletes=[], active=False, alarm=None, stats=summary([])) for s in scopes}
        day1 = min(g.date)
        first_day_snap = {}
        c_rows = []
        cumstarts = 0
        for j, race in enumerate(races):
            s = 'whole' if version == 'W' else race['line']
            st = state[s]
            snap = st['stats']
            cut = float(halfup(100 + snap['estimate'])) if st['active'] else 100.0
            low = cut + snap['lo'] - snap['estimate'] if st['active'] else cut
            high = cut + snap['hi'] - snap['estimate'] if st['active'] else cut
            for ix in race['indices']:
                x = raw.loc[ix]
                rt = x.rt_ms
                review = bool(st['active'] and np.isfinite(rt) and (low <= rt <= high))
                point_change = bool(np.isfinite(rt) and (rt < 100) != (rt < cut))
                outcome = 'review' if review else ('timing flag' if rt < cut else 'no timing flag') if np.isfinite(rt) else 'no published reading'
                if x.ruling == 'FS' and np.isfinite(rt) and (rt >= 100) and (not review):
                    outcome = 'label-only FS retained'
                c_rows.append(dict(championship=c, version=version, scope=s, start_id=x.start_id, athlete=x.athlete, race_id=race['id'], race_order=j + 1, start_order=cumstarts + 1, date=x.date, sched_start_local=x.sched_start_local, timetable_no=x.timetable_no, round=x['round'], event=x.event, line=x.line, rt_ms=rt, ruling=x.ruling, prior_n=snap['n'], estimate_ms=snap['estimate'], ci_low_ms=snap['lo'], ci_high_ms=snap['hi'], active=st['active'], limit_ms=cut, review_low_ms=low, review_high_ms=high, review=review, point_change=point_change, outcome=outcome, difference_ms=x.difference_ms))
                cumstarts += 1
            st['vals'].extend(race['diffs'])
            st['athletes'].extend(race['athletes'])
            isdayend = j == len(races) - 1 or races[j + 1]['date'] != race['date']
            update_scopes = scopes if lag == 'day' and isdayend else [s] if lag == 'race' else []
            for ss in update_scopes:
                cur = state[ss]
                cur['stats'] = summary(cur['vals'], ci)
                q = cur['stats']
                spreads.append(dict(championship=c, version=version, scope=ss, date=race['date'], race_id=race['id'], race_order=j + 1, sched_start_local=schedule()[race['id']]['sched_start_local'], timetable_no=schedule()[race['id']]['timetable_no'], n=q['n'], estimate_ms=q['estimate'], lo_ms=q['lo'], hi_ms=q['hi'], sd_ms=q['sd'], iqr_ms=q['iqr'], mad_ms=q['mad'], distinct_athletes=len(set(cur['athletes']))))
                if not cur['active'] and alarms(q):
                    cur['active'] = True
                    cur['alarm'] = dict(championship=c, version=version, scope=ss, alarm_date=race['date'], alarm_round=race['rnd'], alarm_race=race['id'], alarm_race_order=j + 1, alarm_scheduled_start_local=schedule()[race['id']]['sched_start_local'], alarm_timetable_no=schedule()[race['id']]['timetable_no'], starts_processed=cumstarts, alarm_n=q['n'], alarm_estimate_ms=q['estimate'], alarm_lo_ms=q['lo'], alarm_hi_ms=q['hi'], alarm_sd_ms=q['sd'], alarm_iqr_ms=q['iqr'])
            if isdayend and race['date'] == day1:
                first_day_snap = {ss: (summary(state[ss]['vals'], ci), j + 1) for ss in scopes}
        t = pd.DataFrame(c_rows)
        for ss in scopes:
            st = state[ss]
            a = st['alarm']
            scope_t = t if ss == 'whole' else t[t.line.eq(ss)]
            row = dict(championship=c, version=version, scope=ss, scope_starts=len(scope_t), meet_starts=len(g), alarm_fired=a is not None, starts_after=0, share_scope_after_pct=0.0, share_meet_after_pct=0.0, fs_point_cleared=int((scope_t.ruling.eq('FS') & scope_t.rt_ms.lt(100) & scope_t.point_change).sum()), valid_point_new_flags=int((scope_t.ruling.eq('valid') & scope_t.point_change & scope_t.rt_ms.ge(100)).sum()), reviews=int(scope_t.review.sum()), fs_cleared_without_review=int((scope_t.ruling.eq('FS') & scope_t.rt_ms.lt(100) & scope_t.outcome.eq('no timing flag')).sum()), new_flags_without_review=int((scope_t.ruling.eq('valid') & scope_t.rt_ms.ge(100) & scope_t.outcome.eq('timing flag')).sum()), final_n=st['stats']['n'], final_estimate_ms=st['stats']['estimate'])
            if a:
                row.update(a)
                later = scope_t[scope_t.race_order.gt(a['alarm_race_order'])]
                row.update(starts_after=len(later), share_scope_after_pct=100 * len(later) / len(scope_t), share_meet_after_pct=100 * len(later) / len(g))
            alarms_out.append(row)
            for freeze in ['alarm', 'day1']:
                if freeze == 'alarm':
                    snap = (dict(n=a['alarm_n'], estimate=a['alarm_estimate_ms']), a['alarm_race_order']) if a else None
                else:
                    snap = first_day_snap.get(ss)
                later = scope_t.iloc[0:0] if snap is None else scope_t[scope_t.race_order.gt(snap[1]) & scope_t.difference_ms.notna()]
                val = float(later.difference_ms.median()) if len(later) else np.nan
                freezes.append(dict(championship=c, version=version, scope=ss, freeze=freeze, frozen_n=snap[0]['n'] if snap else 0, frozen_estimate_ms=snap[0]['estimate'] if snap else np.nan, later_n=len(later), later_median_ms=val, error_ms=snap[0]['estimate'] - val if snap and len(later) else np.nan))
                if ss == 'whole' and snap:
                    for line, subset in later.groupby('line'):
                        v = float(subset.difference_ms.median())
                        freezes.append(dict(championship=c, version=version, scope='whole_to_' + line, freeze=freeze, frozen_n=snap[0]['n'], frozen_estimate_ms=snap[0]['estimate'], later_n=len(subset), later_median_ms=v, error_ms=snap[0]['estimate'] - v))
        timeline.extend(c_rows)
    return (pd.DataFrame(timeline), pd.DataFrame(alarms_out), pd.DataFrame(freezes), pd.DataFrame(spreads))

def cdf(ref, sex, x):
    p = ref[sex + '_exgauss']['params']
    return stats.exponnorm.cdf(np.asarray(x) / 1000, p['tau'] / p['sigma'], loc=p['mu'], scale=p['sigma'])

def score_from_limits(raw, ref, offset, cut, low, high, active):
    n, slots = cut.shape
    wrong = np.zeros_like(cut)
    reviews = np.zeros_like(cut)
    unresolved = np.zeros_like(cut)
    unresolved_current = np.zeros_like(cut)
    lower = np.where(active, low, cut)
    upper = np.where(active, high, cut)
    for sex in ['M', 'W']:
        mask = raw.sex.eq(sex).to_numpy()
        shift = offset + raw.loc[mask, 'composition_ms'].to_numpy()
        a = cdf(ref, sex, lower[:, mask] - shift)
        b = cdf(ref, sex, upper[:, mask] - shift)
        wrong[:, mask] = a
        reviews[:, mask] = np.maximum(0, b - a)
        current = cdf(ref, sex, 100 - shift)
        point = cdf(ref, sex, cut[:, mask] - shift)
        unresolved[:, mask] = np.where(active[:, mask], np.clip(point - a, 0, b - a), 0)
        fallback = cdf(ref, sex, np.minimum(100., upper[:, mask]) - shift)
        unresolved_current[:, mask] = np.where(active[:, mask], np.clip(fallback-a, 0, b-a), 0)
    std = cdf(ref, 'M', lower - offset).mean(axis=1)
    early_cdf = lambda x: np.clip((x - offset - 80) / 20, 0, 1)
    early_pass = (1 - early_cdf(upper)).mean(axis=1)
    early_review = np.maximum(0, early_cdf(upper) - early_cdf(lower)).mean(axis=1)
    early_unresolved = np.maximum(0, early_cdf(upper) - early_cdf(np.maximum(cut, lower))).mean(axis=1)
    early_current_unresolved = np.maximum(0,early_cdf(upper)-early_cdf(np.maximum(100.,lower))).mean(axis=1)
    return dict(wrong=wrong.sum(axis=1), review=reviews.sum(axis=1), sf=wrong[:, raw['round'].eq('SF').to_numpy()].sum(axis=1), final=wrong[:, raw['round'].eq('F').to_numpy()].sum(axis=1), std=std, early=early_pass, early_review=early_review, wrong0=wrong.sum(axis=1) + unresolved.sum(axis=1), early0=early_pass + early_unresolved, early_current_fallback=early_pass+early_current_unresolved, wrong_current_fallback=wrong.sum(axis=1)+unresolved_current.sum(axis=1))

def bootstrap_limits(g, version, draws, rng, lag='race'):
    races = races_for(g)
    scopes = ['whole'] if version == 'W' else sorted(g.line.unique())
    state = {}
    for s in scopes:
        h = g if s == 'whole' else g[g.line.eq(s)]
        values = np.sort(h.difference_ms.dropna().to_numpy())
        state[s] = dict(values=values, weights=np.zeros((draws, len(values)), dtype=np.int32), used=np.zeros(len(values), bool), n=0, active=np.zeros(draws, bool), m=np.zeros(draws), lo=np.zeros(draws), hi=np.zeros(draws), alarm_index=np.full(draws, -1))
    ixmap = {ix: i for i, ix in enumerate(g.index)}
    cuts = np.full((draws, len(g)), 100.0)
    lo = cuts.copy()
    hi = cuts.copy()
    act = np.zeros_like(cuts, dtype=bool)
    for j, r in enumerate(races):
        ss = 'whole' if version == 'W' else r['line']
        st = state[ss]
        cols = [ixmap[i] for i in r['indices']]
        v = halfup(100 + st['m'])
        cut = np.where(st['active'], v, 100.0)
        cuts[:, cols] = cut[:, None]
        lo[:, cols] = np.where(st['active'], v + st['lo'] - st['m'], 100.0)[:, None]
        hi[:, cols] = np.where(st['active'], v + st['hi'] - st['m'], 100.0)[:, None]
        act[:, cols] = st['active'][:, None]
        for d in r['diffs']:
            k = int(np.flatnonzero((st['values'] == d) & ~st['used'])[0])
            st['used'][k] = True
            st['weights'][:, k] = rng.poisson(1, draws)
            st['n'] += 1
        endday = j == len(races) - 1 or races[j + 1]['date'] != r['date']
        update = scopes if lag == 'day' and endday else [ss] if lag == 'race' else []
        for ss in update:
            cur = state[ss]
            n = cur['n']
            ranks = rank_indices(n)
            if n < 6:
                continue
            vals = cur['values']
            cs = cur['weights'].cumsum(axis=1)
            total = cs[:, -1]

            def quant(q):
                target = np.maximum(np.ceil(total * q), 1).astype(int)
                idx = np.argmax(cs >= target[:, None], axis=1)
                return vals[idx]
            a = quant(0.5)
            target = np.floor(total * 0.5).astype(int) + 1
            b = vals[np.argmax(cs >= target[:, None], axis=1)]
            m = np.where(total % 2 == 0, (a + b) / 2, a)
            lower = quant((ranks[0] + 1) / n)
            upper = quant((ranks[1] + 1) / n)
            zero = total == 0
            if zero.any():
                q = summary(vals[cur['used']])
                m[zero] = q['estimate']
                lower[zero] = q['lo']
                upper[zero] = q['hi']
            cur.update(m=m, lo=lower, hi=upper)
            fire = (n >= 25) & (np.abs(m) > 10) & ((lower > 0) | (upper < 0)) & ~cur['active']
            cur['alarm_index'][fire] = j + 1
            cur['active'] |= fire
    meta = [dict(scope=s, alarm_probability_pct=float(st['active'].mean() * 100), median_alarm_race=float(np.median(st['alarm_index'][st['alarm_index'] >= 0])) if st['active'].any() else np.nan) for s, st in state.items()]
    return (cuts, lo, hi, act, meta)

def model_score(raw, timelines, draws, seed, out):
    ref = json.loads((OUTPUT / 'model/reference.json').read_text())
    off = pd.read_csv(OUTPUT / 'model/offsets.csv').set_index('championship')
    source_errors = np.load(OUTPUT / 'impact/shared_errors_d.npz')['calibration_error']
    assert source_errors.shape[0] == 5000
    rng = np.random.default_rng(seed)
    policies = ['current', 'known_offset', 'known_offset_review', 'W', 'L', 'W_day', 'L_day', 'W_point', 'L_point']
    matrices = {p: {} for p in policies}
    detail = []
    bootmeta = []
    for ci, c in enumerate(off.index):
        g = raw[raw.championship.eq(c)]
        o = float(off.loc[c, 'offset'])
        slots = len(g)
        for policy in policies:
            n = 5000 if policy.startswith('known_offset') else draws if policy in ['W', 'L', 'W_day', 'L_day'] else 1
            cut = np.full((n, slots), 100.0)
            lower = cut.copy()
            upper = cut.copy()
            active = np.zeros_like(cut, dtype=bool)
            if policy.startswith('known_offset'):
                est = o + source_errors[:, ci]
                cut[:] = 100 + est[:, None]
                if policy == 'known_offset_review':
                    lower = cut - 1.96 * off.loc[c, 'se']
                    upper = cut + 1.96 * off.loc[c, 'se']
                    active[:] = True
                else:
                    lower = cut.copy()
                    upper = cut.copy()
            elif c in TARGET and policy != 'current':
                version = policy[0]
                if policy.endswith('point'):
                    tl = timelines[version].set_index('start_id').loc[g.start_id]
                    cut = tl.limit_ms.to_numpy()[None, :]
                    lower = tl.review_low_ms.to_numpy()[None, :]
                    upper = tl.review_high_ms.to_numpy()[None, :]
                    active = tl.active.to_numpy()[None, :]
                else:
                    cut, lower, upper, active, meta = bootstrap_limits(g, version, n, rng, 'day' if policy.endswith('day') else 'race')
                    for m in meta:
                        bootmeta.append(dict(championship=c, policy=policy, **m))
            vals = score_from_limits(g, ref, o, cut, lower, upper, active)
            matrices[policy][c] = vals
            row = dict(championship=c, policy=policy, field=slots, active_slots_pct=100 * float(active.mean()))
            row.update({k: float(v.mean()) for k, v in vals.items()})
            row.update(wrong_mcse=float(np.std(vals['wrong'], ddof=1) / np.sqrt(n)) if n > 1 else 0.0, wrong_low=float(np.quantile(vals['wrong'], 0.025)), wrong_high=float(np.quantile(vals['wrong'], 0.975)))
            detail.append(row)
        print('Scored', c, flush=True)
    score = []
    for cohort, cs in [('2010_onward_12', [c for c in off.index if int(c[-4:]) >= 2010]), ('all_18', list(off.index)), ('history_9', TARGET)]:
        for p in policies:
            values = matrices[p]
            merged = {k: np.stack([values[c][k] for c in cs]) for k in next(iter(values.values()))}
            risk = merged['std']
            od = risk / (1 - risk)
            ratio = od.max(axis=0) / np.median(od, axis=0)
            chance_ratio = risk.max(axis=0) / np.median(risk, axis=0)
            row = dict(cohort=cohort, policy=p, championships=len(cs), wrong_flags_per_championship=float(merged['wrong'].mean()), legitimate_semifinalists_flagged=float(merged['sf'].sum(axis=0).mean()), legitimate_finalists_flagged=float(merged['final'].sum(axis=0).mean()), worst_to_median_odds=float(np.median(ratio)), gap_low=float(np.quantile(ratio, 0.025)), gap_high=float(np.quantile(ratio, 0.975)), early_starts_passing_pct=100 * float(merged['early'].mean()), reviews_per_championship=float(merged['review'].mean()), early_starts_review_pct=100 * float(merged['early_review'].mean()), wrong_flags_zero_review_success=float(merged['wrong0'].mean()), wrong_flags_half_review_success=float((merged['wrong'] + merged['wrong0']).mean() / 2), early_passing_zero_review_success_pct=100 * float(merged['early0'].mean()), wrong_mcse=float(np.std(merged['wrong'].mean(axis=0), ddof=1) / np.sqrt(merged['wrong'].shape[1])) if merged['wrong'].shape[1] > 1 else 0.0)
            row.update(early_passing_current_fallback_pct=100*float(merged['early_current_fallback'].mean()), wrong_flags_current_fallback=float(merged['wrong_current_fallback'].mean()), worst_to_median_chances=float(np.median(chance_ratio)), chance_gap_low=float(np.quantile(chance_ratio,.025)), chance_gap_high=float(np.quantile(chance_ratio,.975)))
            score.append(row)
    d = write_csv(out, 'table_C.csv', score)
    write_csv(out, 'model_by_championship.csv', detail)
    write_csv(out, 'bootstrap_alarms.csv', bootmeta)
    expected = pd.read_csv(OUTPUT / 'impact/tables/paper_scoreboard_d.csv')
    checks = []
    for cohort in ['2010_onward_12', 'all_18']:
        for new, old in [('current', 'current'), ('known_offset', 'calibration')]:
            a = d[d.cohort.eq(cohort) & d.policy.eq(new)].iloc[0]
            b = expected[expected.cohort.eq(cohort) & expected.policy.eq(old)].iloc[0]
            for col in ['wrong_flags_per_championship', 'legitimate_semifinalists_flagged', 'legitimate_finalists_flagged', 'worst_to_median_odds', 'early_starts_passing_pct', 'reviews_per_championship']:
                error = float(a[col] - b[col])
                assert abs(error) < 1e-09, (cohort, new, col, error)
                checks.append(dict(cohort=cohort, policy=new, metric=col, reproduced=float(a[col]), source=float(b[col]), error=error))
    write_csv(out, 'baseline_reproduction.csv', checks)
    return d

def frozen_decisions(raw, spreads, out):
    rows = []
    for c in TARGET:
        z = raw[raw.championship.eq(c)]
        day1 = min(z.date)
        for v in ['W', 'L']:
            scopes = ['whole'] if v == 'W' else sorted(z.line.unique())
            for s in scopes:
                ss = spreads[spreads.championship.eq(c) & spreads.version.eq(v) & spreads.scope.eq(s) & spreads.date.eq(day1)]
                eligible = z[z.date.gt(day1)]
                if s != 'whole':
                    eligible = eligible[eligible.line.eq(s)]
                if len(ss):
                    q = ss.iloc[-1]
                    active = bool(q.n >= 25 and abs(q.estimate_ms) > 10 and (q.lo_ms > 0 or q.hi_ms < 0))
                else:
                    q = None
                    active = False
                cut = float(halfup(100 + q.estimate_ms)) if active else 100.0
                lower = cut + q.lo_ms - q.estimate_ms if active else 100.0
                upper = cut + q.hi_ms - q.estimate_ms if active else 100.0
                for _, r in eligible.iterrows():
                    rev = bool(active and lower <= r.rt_ms <= upper)
                    rows.append(dict(championship=c, version=v, scope=s, start_id=r.start_id, athlete=r.athlete, date=r.date, line=r.line, rt_ms=r.rt_ms, ruling=r.ruling, active=active, frozen_n=int(q.n) if q is not None else 0, estimate_ms=q.estimate_ms if q is not None else np.nan, limit_ms=cut, review_low_ms=lower, review_high_ms=upper, review=rev, outcome='review' if rev else 'timing flag' if r.rt_ms < cut else 'no timing flag'))
    return write_csv(out, 'day1_frozen_decisions.csv', rows)

def main():
    out=OUTPUT/'prospective';out.mkdir()
    raw,hist=load();write_csv(out,'history_audit.csv',hist)
    timelines={};alarms_all=[];freezes=[];spreads=[]
    for version in ['W','L']:
        timeline,alarm,freeze,spread=replay(raw,version)
        timelines[version]=timeline;alarms_all.append(alarm);freezes.append(freeze);spreads.append(spread)
    timeline=pd.concat(timelines.values(),ignore_index=True)
    alarm=pd.concat(alarms_all,ignore_index=True)
    freeze=pd.concat(freezes,ignore_index=True)
    spread=pd.concat(spreads,ignore_index=True)
    write_csv(out,'timeline.csv',timeline);write_csv(out,'alarms.csv',alarm)
    write_csv(out,'freezes.csv',freeze);write_csv(out,'prefix_spread.csv',spread)
    frozen_decisions(raw,spread,out)
    near=timeline[timeline.championship.eq('WCH2022')&timeline.ruling.eq('FS')&timeline.rt_ms.between(90,99)]
    write_csv(out,'eugene_cases.csv',near)
    day_timeline,day_alarm,_,_=replay(raw,'W',lag='day')
    write_csv(out,'end_of_day_timeline.csv',day_timeline)
    write_csv(out,'end_of_day_alarms.csv',day_alarm)
    score=model_score(raw,timelines,5000,20261126,out)
    for version in ['W','L']:
        cases=near[near.version.eq(version)].sort_values('date')
        assert cases[cases.rt_ms.round().eq(96)].outcome.tolist()==['timing flag']
        assert cases[cases.rt_ms.round().isin([95,93,99])].outcome.eq('no timing flag').all()
    for _,row in alarm[alarm.alarm_fired].iterrows():
        before=timeline[timeline.version.eq(row.version)&timeline.championship.eq(row.championship)&timeline.scope.eq(row.scope)&timeline.race_order.le(row.alarm_race_order)]
        assert not before.active.any()
    write_json(out,'validation.json',dict(passed=True,no_same_race_update=True,earlier_championship_history_only=True,history_championships=len(TARGET),bootstrap_draws=5000,seed=20261126,eugene_cases_match=True,source_baseline_checks=24,main_order='date, scheduled local time, numeric heat, race identifier; full timetable numbers include scheduled races without start readings',review='effective-resolution benchmark, with unresolved and half-resolution sensitivities'))
    print('Prospective replay complete: race-atomic decisions, nine-championship comparison and end-of-day variant.',flush=True)
if __name__=='__main__':main()
