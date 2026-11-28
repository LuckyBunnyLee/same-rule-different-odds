import os
from pathlib import Path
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
            fire = (n >= 15) & (np.abs(m) > 15) & ((lower > 0) | (upper < 0)) & ~cur['active']
            cur['alarm_index'][fire] = j + 1
            cur['active'] |= fire
    meta = [dict(scope=s, alarm_probability_pct=float(st['active'].mean() * 100), median_alarm_race=float(np.median(st['alarm_index'][st['alarm_index'] >= 0])) if st['active'].any() else np.nan) for s, st in state.items()]
    return (cuts, lo, hi, act, meta)
