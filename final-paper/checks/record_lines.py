from pathlib import Path
import csv, sys, math, statistics as st
from collections import defaultdict
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8')))
ORDER = ['WCH2015', 'WCH2017', 'WCH2019', 'OG2020', 'WCH2022', 'WCH2023', 'WIC2024', 'OG2024', 'WIC2025', 'WCH2025']
RANK = {'PR': 0, 'R1': 1, 'RP': 2, 'SF': 3, 'F': 4}
LINE = {'100m': '100 m line', '100mH': '100 m line', '110mH': '110 mH line', '200m': '200 m start', '60m': '60 m line', '60mH': '60 m line'}

def read_schedule():
    rows=list(csv.DictReader((Path(__file__).resolve().parents[1]/'data/derived/races.csv').open(encoding='utf-8',newline='')))
    result={}
    for r in rows:
        pieces=[int(x)for x in r['sched_start_local'].split(':')];pieces+=[0]*(3-len(pieces));hour,minute,second=pieces;assert 0<=hour<24 and 0<=minute<60 and 0<=second<60
        assert r['race_id']not in result;result[r['race_id']]=(r['date'],3600*hour+60*minute+second,int(r['heat']),r['race_id'])
    return result


def reading(r):
    return float(r['rt']) * 1000 if r['rt'].strip() else None

def valid(r):
    x = reading(r)
    return x is not None and r['ruling'].strip().lower() == 'valid' and (100 <= x <= 300) and (r['athlete'].strip() != '')

def interval(v):
    v = sorted(v)
    n = len(v)
    cum = 0.0
    k = 0
    for j in range(n + 1):
        cum += math.comb(n, j) * 0.5 ** n
        if cum > 0.025:
            k = j
            break
    if k == 0:
        return (v[0], v[-1])
    return (v[k - 1], v[n - k])
clock=read_schedule()
hist = defaultdict(list)
tot = {'cleared': 0, 'new_flag': 0, 'review': 0}
for c in ORDER:
    cur = [r for r in rows if r['championship'] == c and r['event'] in LINE]
    races = defaultdict(list)
    for r in cur:
        races[clock[r['race_id']]].append(r)
    diffs = defaultdict(list)
    alarm = {}
    state = {}
    for key in sorted(races):
        for r in races[key]:
            x = reading(r)
            if x is None:
                continue
            ln = LINE[r['event']]
            if ln not in alarm:
                continue
            est, lo, hi = state[ln]
            lim = math.floor(100 + est + .5)
            band = (lim + lo - est, lim + hi - est)
            is_fs = r['ruling'].strip().lower() != 'valid'
            now_flag = x < 100
            new_flag = x < lim
            in_band = band[0] <= x <= band[1]
            if in_band:
                tot['review'] += 1
                print('  %s %s %s %s reading %d (%s): limit %d, band %d-%d -> REVIEW' % (c, r['date'], r['event'], r['round'], x, 'false start' if is_fs else 'legal', lim, band[0], band[1]))
            elif now_flag and (not new_flag) and (x >= 0):
                tot['cleared'] += 1
                print('  %s %s %s %s reading %d (%s): limit %d, band %d-%d -> NOT FLAGGED (was flagged)' % (c, r['date'], r['event'], r['round'], x, 'false start' if is_fs else 'legal', lim, band[0], band[1]))
            elif not now_flag and new_flag:
                tot['new_flag'] += 1
                print('  %s %s %s %s reading %d (%s): limit %d, band %d-%d -> FLAGGED (was legal)' % (c, r['date'], r['event'], r['round'], x, 'false start' if is_fs else 'legal', lim, band[0], band[1]))
        for r in races[key]:
            if valid(r):
                h = hist.get((r['athlete'], r['event_type']))
                if h:
                    diffs[LINE[r['event']]].append(reading(r) - st.mean(h))
        for ln, d in diffs.items():
            if len(d) >= 25:
                est = st.median(d)
                lo, hi = interval(d)
                if ln in alarm or (abs(est) > 10 and (lo > 0 or hi < 0)):
                    if ln not in alarm:
                        alarm[ln] = (key[0], len(d), est, lo, hi)
                    state[ln] = (est, lo, hi)
    if alarm:
        for ln, a in sorted(alarm.items()):
            print('%-8s %-12s alarm on %s after %d returning starts: estimate %.1f [%.1f, %.1f]' % ((c, ln) + a))
    else:
        print('%-8s no alarm at any start line' % c)
    for r in cur:
        if valid(r):
            hist[r['athlete'], r['event_type']].append(reading(r))
print('TOTAL over the championships with histories: flagged readings no longer flagged %d; legal readings newly flagged %d; readings sent to review %d' % (tot['cleared'], tot['new_flag'], tot['review']))
