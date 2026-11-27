import csv, sys, statistics as st
from collections import defaultdict, Counter
OFF = {'WCH2022': -18.4, 'WCH1999': -13.3, 'WCH2001': -9.7, 'WIC2024': -7.1, 'OG2020': -6.9, 'WCH2009': -4.2, 'WCH2005': -3.9, 'OG2024': -2.9, 'WCH2023': -1.1, 'WIC2025': 1.3, 'WCH2007': 1.7, 'WCH2019': 3.0, 'WCH2017': 4.8, 'WCH2015': 5.5, 'WCH2003': 9.2, 'WCH2011': 12.7, 'WCH2013': 13.9, 'WCH2025': 15.5}
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8')))
print('rows', len(rows), '| rulings', Counter((r['ruling'] for r in rows)).most_common())
keep = []
for r in rows:
    if not r['athlete'].strip() or not r['rt'].strip():
        continue
    rt = round(float(r['rt']) * 1000)
    rul = r['ruling'].strip().lower()
    valid = rul == 'valid'
    if valid and rt >= 100 or (not valid and rt < 100):
        keep.append((r['championship'], r['athlete'], r['sex'], r['event'], r['round'], rt))
print('identified classifiable measured starts', len(keep), '| championships', sorted({k[0] for k in keep}))
by = defaultdict(list)
for c, a, s, e, rd, rt in keep:
    by[c, a, s, e, rd].append(rt)
champs = sorted({k[0] for k in keep}, key=lambda c: OFF[c])
mine = {}
for i, fast in enumerate(champs):
    for slow in champs[i + 1:]:
        gaps = defaultdict(list)
        for (c, a, s, e, rd), rts in by.items():
            if c != fast:
                continue
            other = by.get((slow, a, s, e, rd))
            if not other:
                continue
            for x in rts:
                for y in other:
                    gaps[a].append(y - x)
        if not gaps:
            continue
        med = [st.median(v) for v in gaps.values()]
        f = sum((1 for m in med if m > 0))
        t = sum((1 for m in med if m == 0))
        sl = sum((1 for m in med if m < 0))
        mine[fast, slow] = (len(med), f, t, sl, st.median(med), OFF[slow] - OFF[fast])
theirs = {}
for r in csv.DictReader(open(sys.argv[2], encoding='utf-8')):
    theirs[r['champ_fast'], r['champ_slow']] = (int(r['n_athletes']), int(r['faster']), int(r['tied']), int(r['slower']), float(r['median_gap_ms']))
print('pairs: mine', len(mine), '| analysis', len(theirs), '| same keys', set(mine) == set(theirs))
bad = 0
for k in sorted(mine, key=lambda k: -mine[k][5]):
    m = mine[k]
    t = theirs.get(k)
    same = t is not None and m[:4] == t[:4] and (abs(m[4] - t[4]) < 1e-09)
    bad += 0 if same else 1
    if not same:
        print('DIFF', k, 'mine', m[:5], 'analysis', t)
print('pairs differing from analysis:', bad)
tot = sum((m[0] for m in mine.values()))
fa = sum((m[1] for m in mine.values()))
print('athlete votes %d, faster %d (%.1f%%), tied %d, slower %d' % (tot, fa, 100 * fa / tot, sum((m[2] for m in mine.values())), sum((m[3] for m in mine.values()))))
print('pairs with more than half faster:', sum((1 for m in mine.values() if 2 * m[1] > m[0])), 'of', len(mine))
x = [m[5] for m in mine.values()]
y = [m[4] for m in mine.values()]
mx = sum(x) / len(x)
my = sum(y) / len(y)
sxx = sum(((a - mx) ** 2 for a in x))
sxy = sum(((a - mx) * (b - my) for a, b in zip(x, y)))
syy = sum(((b - my) ** 2 for b in y))
print('median within-athlete gap vs offset difference: r %.3f, slope %.3f, intercept %.2f ms' % (sxy / (sxx * syy) ** 0.5, sxy / sxx, my - sxy / sxx * mx))
for name, lo, hi in (('>=20', 20, 1000000000.0), ('10-20', 10, 20), ('5-10', 5, 10), ('<5', -1, 5)):
    g = [m for m in mine.values() if lo <= m[5] < hi]
    n = sum((m[0] for m in g))
    f = sum((m[1] for m in g))
    p = [100 * m[1] / m[0] for m in g]
    print('offset diff %s ms: %d pairs, pooled %d/%d = %.1f%%, pair range %.1f-%.1f%%' % (name, len(g), f, n, 100 * f / n, min(p), max(p)))
uniq = {a for c, a, s, e, rd in by}
multi = Counter()
for c, a, s, e, rd in by:
    multi[a] += 0
ch = defaultdict(set)
for c, a, s, e, rd in by:
    ch[a].add(c)
print('identified athletes', len(uniq), '| with 2+ championships', sum((1 for a in ch if len(ch[a]) > 1)))
