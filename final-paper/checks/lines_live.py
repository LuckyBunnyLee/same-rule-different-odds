from pathlib import Path
import csv, sys, statistics as st
from collections import defaultdict, Counter
rows = []
for r in csv.DictReader(open(sys.argv[1], encoding='utf-8')):
    if r['status'] in ('FS', 'DNS') or not r['rt_s']:
        continue
    rt = float(r['rt_s']) * 1000
    if not 100 <= rt <= 300:
        continue
    rows.append((r['comp'] + r['year'], r['event'], r['sex'], r['round'], r['athlete_id'] or r['athlete'], rt))
champs = sorted({x[0] for x in rows})
outdoor = [c for c in champs if not c.startswith('WIC')]
cell = defaultdict(list)
for c, e, s, rd, a, rt in rows:
    cell[c, e, s, rd].append(rt)

def read_schedule():
    rows=list(csv.DictReader((Path(__file__).resolve().parents[1]/'data/derived/races.csv').open(encoding='utf-8',newline='')))
    result={}
    for r in rows:
        pieces=[int(x)for x in r['sched_start_local'].split(':')];pieces+=[0]*(3-len(pieces));hour,minute,second=pieces;assert 0<=hour<24 and 0<=minute<60 and 0<=second<60
        assert r['race_id']not in result;result[r['race_id']]=(r['date'],3600*hour+60*minute+second,int(r['heat']),r['race_id'])
    return result


def excess(target, events):
    num = 0.0
    den = 0
    for (c, e, s, rd), v in cell.items():
        if c != target or e not in events:
            continue
        ref = [st.mean(cell[o, e, s, rd]) for o in outdoor if o != target and (o, e, s, rd) in cell]
        if len(ref) < 3:
            continue
        num += len(v) * (st.mean(v) - st.mean(ref))
        den += len(v)
    return (num / den if den else float('nan'), den)
print('A1. Reading by start line against the other outdoor championships since 2015 (ms; matched event, sex, round)')
for target in outdoor:
    a = excess(target, ('100m', '100mH'))
    b = excess(target, ('110mH',))
    c2 = excess(target, ('200m',))
    print('  %-8s 100 m start %+6.1f (n=%d) | 110 mH start %+6.1f (n=%d) | 200 m start %+6.1f (n=%d)' % (target, a[0], a[1], b[0], b[1], c2[0], c2[1]))
print('A2. Same athletes, 100 m minus 200 m reaction in matched rounds (ms)')
byath = defaultdict(lambda: defaultdict(list))
for c, e, s, rd, a, rt in rows:
    if e in ('100m', '200m'):
        byath[c, a][e, rd].append(rt)
res = defaultdict(list)
for (c, a), d in byath.items():
    diffs = [st.mean(d['100m', rd]) - st.mean(d['200m', rd]) for rd in ('PR', 'R1', 'SF', 'F') if ('100m', rd) in d and ('200m', rd) in d]
    if diffs:
        res[c].append(st.mean(diffs))
for c in sorted(res):
    v = res[c]
    print('  %-8s athletes %2d  mean %+6.1f  median %+6.1f  100 m slower for %d of %d' % (c, len(v), st.mean(v), st.median(v), sum((1 for x in v if x > 0)), len(v)))
srows = list(csv.DictReader(open(sys.argv[2], encoding='utf-8')))
order = ['WCH2015', 'WCH2017', 'WCH2019', 'OG2020', 'WCH2022', 'WCH2023', 'WIC2024', 'OG2024', 'WIC2025', 'WCH2025']

def valid(r):
    if not r['athlete'].strip() or not r['rt'].strip():
        return None
    rt = float(r['rt']) * 1000
    if r['ruling'].strip().lower() != 'valid' or not 100 <= rt <= 300:
        return None
    return rt

def median_ci(v):
    v = sorted(v)
    n = len(v)
    if n < 6:
        return (float('nan'), float('nan'))
    k = int((n - 1.96 * n ** 0.5) / 2)
    return (v[max(k, 0)], v[min(n - 1 - k, n - 1)])
bych = defaultdict(list)
for r in srows:
    if r['championship'] in order:
        bych[r['championship']].append(r)
hist = defaultdict(list)
clock=read_schedule()
print('B. Live estimate (returning athletes against their own earlier championships), by day')
for c in order:
    cur = sorted(bych[c], key=lambda r: (*clock[r['race_id']],r['start_id']))
    diffs = []
    for r in cur:
        rt = valid(r)
        if rt is None:
            continue
        h = hist.get((r['athlete'], r['event_type']))
        if h:
            diffs.append((r['date'], rt - st.mean(h)))
    days = sorted({d for d, _ in diffs})
    parts = []
    for d in days[:3]:
        v = [x for dd, x in diffs if dd <= d]
        lo, hi = median_ci(v)
        parts.append('%s n=%d median %+.1f [%+.1f, %+.1f]' % (d, len(v), st.median(v), lo, hi))
    allv = [x for _, x in diffs]
    if allv:
        lo, hi = median_ci(allv)
        print('  %-8s end: n=%d median %+.1f [%+.1f, %+.1f] | %s' % (c, len(allv), st.median(allv), lo, hi, ' ; '.join(parts)))
    for r in cur:
        rt = valid(r)
        if rt is not None:
            hist[r['athlete'], r['event_type']].append(rt)
print('C. Recorded false starts')
fs = defaultdict(list)
nort = Counter()
valid_n = Counter()
for r in srows:
    c = r['championship']
    if r['ruling'].strip().lower() == 'valid':
        valid_n[c] += 1
    elif r['rt'].strip():
        fs[c].append(round(float(r['rt']) * 1000))
    else:
        nort[c] += 1
allfs = sorted((x for v in fs.values() for x in v))
print('  with a reading: %d ; without: %d' % (len(allfs), sum(nort.values())))
print('  before the gun: %d ; 0-79 ms: %d (%s) ; 80-89: %d ; 90-99: %d (%s) ; 100+: %d (%s)' % (sum((1 for x in allfs if x < 0)), sum((1 for x in allfs if 0 <= x < 80)), [x for x in allfs if 0 <= x < 80], sum((1 for x in allfs if 80 <= x < 90)), sum((1 for x in allfs if 90 <= x < 100)), [x for x in allfs if 90 <= x < 100], sum((1 for x in allfs if x >= 100)), [x for x in allfs if x >= 100]))
era = [c for c in valid_n if c in ('WCH2011', 'WCH2013', 'WCH2015', 'WCH2017', 'WCH2019', 'OG2020', 'WCH2022', 'WCH2023', 'WIC2024', 'OG2024', 'WIC2025', 'WCH2025')]
tot = sum((valid_n[c] + len(fs[c]) + nort[c] for c in era))
eug = valid_n['WCH2022'] + len(fs['WCH2022']) + nort['WCH2022']
print('  starts since 2010: %d at 12 championships; Eugene %d; near-limit (90-99) at Eugene %d, elsewhere %d' % (tot, eug, sum((1 for x in fs['WCH2022'] if 90 <= x < 100)), sum((1 for c in era if c != 'WCH2022' for x in fs[c] if 90 <= x < 100))))
shares = [(valid_n[c] + len(fs[c]) + nort[c]) / tot for c in era]
print('  chance all four fall at one championship if every start carried equal risk: 1 in %.0f' % (1 / sum((s ** 4 for s in shares))))
