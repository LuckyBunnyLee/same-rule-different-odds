import csv, sys, math
from collections import defaultdict
LINES = {'100m': '100 m line', '100mH': '100 m line', '110mH': '110 mH line', '200m': '200 m (staggered)', '60m': '60 m line', '60mH': '60 m line'}
rows = []
for r in csv.DictReader(open(sys.argv[1], encoding='utf-8')):
    if r['status'] in ('FS', 'DNS') or not r['rt_s'] or (not r['lane']):
        continue
    rt = float(r['rt_s']) * 1000
    if not 100 <= rt <= 300:
        continue
    ev = r['event']
    if ev not in LINES:
        continue
    rows.append((r['comp'] + r['year'], LINES[ev], r['race_id'], r['athlete_id'] or r['athlete'], float(r['lane']), rt, ev, r['round'], r['sex']))

def slope(pairs):
    n = len(pairs)
    if n < 20:
        return None
    sxx = sum((x * x for x, _ in pairs))
    sxy = sum((x * y for x, y in pairs))
    if sxx == 0:
        return None
    b = sxy / sxx
    res = sum(((y - b * x) ** 2 for x, y in pairs))
    se = math.sqrt(res / (n - 2) / sxx)
    return (b, b - 1.96 * se, b + 1.96 * se, n)

def centred(items, key):
    g = defaultdict(list)
    for it in items:
        g[key(it)].append(it)
    out = []
    for v in g.values():
        if len(v) < 2:
            continue
        ml = sum((i[4] for i in v)) / len(v)
        mr = sum((i[5] for i in v)) / len(v)
        if all((i[4] == v[0][4] for i in v)):
            continue
        out += [(i[4] - ml, i[5] - mr) for i in v]
    return out
by = defaultdict(list)
for it in rows:
    by[it[0], it[1]].append(it)
print('%-9s %-18s %6s  %-28s  %-28s' % ('champ', 'start line', 'starts', 'race-centred ms/lane [95%]', 'within-athlete ms/lane [95%]'))
for c, line in sorted(by, key=lambda k: (k[1], k[0])):
    v = by[c, line]
    a = slope(centred(v, lambda i: i[2]))
    b = slope(centred(v, lambda i: i[3]))
    fa = '%+.2f [%+.2f, %+.2f] n=%d' % a if a else 'n/a'
    fb = '%+.2f [%+.2f, %+.2f] n=%d' % b if b else 'n/a'
    print('%-9s %-18s %6d  %-28s  %-28s' % (c, line, len(v), fa, fb))
print()
print('Tokyo 2025, 100 m line, by event and sex (race-centred):')
t = [i for i in rows if i[0] == 'WCH2025' and i[1] == '100 m line']
for ev in ('100m', '100mH'):
    for sx in ('M', 'W'):
        s = slope(centred([i for i in t if i[6] == ev and i[8] == sx], lambda i: i[2]))
        if s:
            print('  %s %s: %+.2f [%+.2f, %+.2f] n=%d' % (ev, sx, *s))
print('Tokyo 2025, 100 m line, mean valid RT by lane (ms):')
bl = defaultdict(list)
for i in t:
    bl[int(i[4])].append(i[5])
print('  ' + '  '.join(('L%d %.1f (n=%d)' % (k, sum(v) / len(v), len(v)) for k, v in sorted(bl.items()))))
print('Eugene 2022, 100 m line, mean valid RT by lane (ms):')
bl = defaultdict(list)
for i in rows:
    if i[0] == 'WCH2022' and i[1] == '100 m line':
        bl[int(i[4])].append(i[5])
print('  ' + '  '.join(('L%d %.1f (n=%d)' % (k, sum(v) / len(v), len(v)) for k, v in sorted(bl.items()))))
