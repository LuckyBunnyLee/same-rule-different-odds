import csv, math, os, sys
import numpy as np
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
from replay_clock import key as scheduled_key
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE = os.path.join(os.environ['REPRO_OUTPUT_DIR'], 'live')
os.makedirs(HERE, exist_ok=True)
DATA_CSV = os.path.join(os.path.dirname(__file__), '..', 'data', 'starts.csv')
CHAMP_ORDER = ['WCH1999', 'WCH2001', 'WCH2003', 'WCH2005', 'WCH2007', 'WCH2009', 'WCH2011', 'WCH2013', 'WCH2015', 'WCH2017', 'WCH2019', 'OG2020', 'WCH2022', 'WCH2023', 'WIC2024', 'OG2024', 'WIC2025', 'WCH2025']
TARGET_CHAMPS = CHAMP_ORDER[8:]
CHAMP_LABELS = {'WCH2015': 'Worlds 2015', 'WCH2017': 'Worlds 2017', 'WCH2019': 'Worlds 2019', 'OG2020': 'Olympics 2020', 'WCH2022': 'Eugene 2022', 'WCH2023': 'Worlds 2023', 'WIC2024': 'World Indoors 2024', 'OG2024': 'Olympics 2024', 'WIC2025': 'World Indoors 2025', 'WCH2025': 'Tokyo 2025'}
LMM_OFFSETS_MS = {'WCH2015': 5.5, 'WCH2017': 4.8, 'WCH2019': 3.0, 'OG2020': -6.9, 'WCH2022': -18.4, 'WCH2023': -1.1, 'WIC2024': -7.1, 'OG2024': -2.9, 'WIC2025': 1.3, 'WCH2025': 15.5}
ROUND_ORDER = {'PR': 0, 'R1': 1, 'RP': 2, 'SF': 3, 'F': 4}
MILESTONE_NS = [25, 50, 100, 200]

def load_starts():
    rows = []
    with open(DATA_CSV, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows

def champ_rank(c):
    return CHAMP_ORDER.index(c)

def sort_key(r):
    return (*scheduled_key(r['race_id']),r['start_id'])

def median_ci_nonparam(vals):
    n = len(vals)
    if n == 0:
        return (np.nan, np.nan, np.nan)
    s = np.sort(vals)
    med = float(np.median(s))
    if n < 6:
        return (med, float(s[0]), float(s[-1]))
    z = 1.96
    j = max(0, int(math.floor(n / 2.0 - z * math.sqrt(n) / 2.0)) - 1)
    k = min(n - 1, int(math.ceil(n / 2.0 + z * math.sqrt(n) / 2.0)))
    return (med, float(s[j]), float(s[k]))

def process_championship(target, all_rows, athlete_db):
    target_rank = champ_rank(target)
    earlier = [c for c in CHAMP_ORDER if champ_rank(c) < target_rank]
    starts = [r for r in all_rows if r['championship'] == target]
    starts.sort(key=sort_key)
    diffs = []
    timeline = []
    checkpoints = {}
    prev_date = None

    def snapshot(label, t):
        checkpoints[label] = dict(t)

    def save_eod(date):
        pts = [t for t in timeline if t['date'] == date]
        if pts:
            snapshot(f'eod_{date}', pts[-1])
    for r in starts:
        if r['ruling'] != 'valid' or not r['rt']:
            continue
        try:
            rt_ms = float(r['rt']) * 1000.0
        except ValueError:
            continue
        athlete = r['athlete']
        etype = r['event_type']
        date = r['date']
        rnd = r['round']
        if prev_date and date != prev_date:
            save_eod(prev_date)
        prev_date = date
        prior_rts = []
        for ec in earlier:
            key = (athlete, etype, ec)
            if key in athlete_db:
                prior_rts.extend(athlete_db[key])
        if not prior_rts:
            continue
        prior_mean_ms = np.mean(prior_rts) * 1000.0
        diff = rt_ms - prior_mean_ms
        diffs.append(diff)
        med, ci_lo, ci_hi = median_ci_nonparam(np.array(diffs))
        n = len(diffs)
        entry = {'n': n, 'date': date, 'round': rnd, 'event': r['event'], 'sex': r['sex'], 'race_id': r['race_id'], 'time_seconds': scheduled_key(r['race_id'])[1], 'diff': diff, 'median': med, 'ci_lo': ci_lo, 'ci_hi': ci_hi}
        timeline.append(entry)
        for cp in MILESTONE_NS:
            if n == cp and f'n{cp}' not in checkpoints:
                snapshot(f'n{cp}', entry)
    if prev_date:
        save_eod(prev_date)
    if not timeline:
        return None
    final_med = timeline[-1]['median']
    final_n = timeline[-1]['n']
    within_5 = converge_at(timeline, final_med, 5.0)
    within_3 = converge_at(timeline, final_med, 3.0)
    flag = first_flag(timeline)
    fs_dates = sorted({r['date'] for r in starts if r['ruling'] == 'FS' and r['date']})
    if target == 'WCH2022':
        before_f_jul17 = [t for t in timeline if t['date'] < '2022-07-17' or (t['date'] == '2022-07-17' and t['time_seconds'] < scheduled_key('WCH2022-110mH-M-F-H1')[1])]
        if before_f_jul17:
            snapshot('before_110mH_F_jul17', before_f_jul17[-1])
        before_sf_jul17 = [t for t in timeline if t['date'] < '2022-07-17' or (t['date'] == '2022-07-17' and t['time_seconds'] < scheduled_key('WCH2022-100m-W-SF-H1')[1])]
        if before_sf_jul17:
            snapshot('before_SF_jul17', before_sf_jul17[-1])
    if target == 'WCH2025':
        day1 = [t for t in timeline if t['date'] <= '2025-09-13']
        if day1:
            snapshot('tokyo_after_day1', day1[-1])
    return {'timeline': timeline, 'checkpoints': checkpoints, 'final_median': final_med, 'final_n': final_n, 'within_5': within_5, 'within_3': within_3, 'flag': flag, 'fs_dates': fs_dates}

def converge_at(tl, final, tol):
    best = None
    for t in tl:
        if abs(t['median'] - final) <= tol:
            if best is None:
                best = t['n']
        else:
            best = None
    return best
MIN_FLAG_N = 25

def first_flag(tl):
    for t in tl:
        if t['n'] < MIN_FLAG_N:
            continue
        if abs(t['median']) > 10 and (t['ci_lo'] > 0 or t['ci_hi'] < 0):
            return {'n': t['n'], 'date': t['date'], 'median': t['median'], 'ci_lo': t['ci_lo'], 'ci_hi': t['ci_hi']}
    return None

def write_csv(path, header, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow(r)
    print(f'  Saved {path}')

def write_summary(results):
    rows = []
    for c in TARGET_CHAMPS:
        if c not in results:
            continue
        r = results[c]
        fp = r['flag']
        rows.append([c, CHAMP_LABELS.get(c, c), f'{LMM_OFFSETS_MS[c]:+.1f}', f"{r['final_median']:+.1f}", r['final_n'], r['within_5'] or '', r['within_3'] or '', fp['n'] if fp else 'never', fp['date'] if fp else '', f"{fp['median']:+.1f}" if fp else '', f"[{fp['ci_lo']:+.1f}, {fp['ci_hi']:+.1f}]" if fp else ''])
    write_csv(os.path.join(HERE, 'table_summary.csv'), ['championship', 'label', 'lmm_offset_ms', 'live_final_median_ms', 'n_diffs', 'within_5ms_at_n', 'within_3ms_at_n', 'flag_at_n', 'flag_date', 'flag_median_ms', 'flag_95ci'], rows)

def write_checkpoints(results):
    rows = []
    for c in TARGET_CHAMPS:
        if c not in results:
            continue
        r = results[c]
        final = r['final_median']
        for cpname in sorted(r['checkpoints']):
            cp = r['checkpoints'][cpname]
            rows.append([c, CHAMP_LABELS.get(c, c), cpname, cp['n'], cp['date'], f"{cp['median']:+.1f}", f"[{cp['ci_lo']:+.1f}, {cp['ci_hi']:+.1f}]", f"{cp['median'] - final:+.1f}"])
    write_csv(os.path.join(HERE, 'table_checkpoints.csv'), ['championship', 'label', 'checkpoint', 'n', 'date', 'median_ms', '95ci', 'dist_from_final'], rows)

def write_eugene_detail(results):
    r = results['WCH2022']
    final = r['final_median']
    rows = []
    for cpname in sorted(r['checkpoints']):
        cp = r['checkpoints'][cpname]
        rows.append([cpname, cp['n'], cp['date'], f"{cp['median']:+.1f}", f"[{cp['ci_lo']:+.1f}, {cp['ci_hi']:+.1f}]", f"{cp['median'] - final:+.1f}"])
    write_csv(os.path.join(HERE, 'table_eugene_detail.csv'), ['checkpoint', 'n', 'date', 'median_ms', '95ci', 'dist_from_final'], rows)

def write_flag_table(results):
    rows = []
    for c in TARGET_CHAMPS:
        if c not in results:
            continue
        r = results[c]
        fp = r['flag']
        is_true_pos = abs(LMM_OFFSETS_MS[c]) > 10
        if fp:
            outcome = 'true positive' if is_true_pos else 'false alarm'
        else:
            outcome = 'correct silence' if not is_true_pos else 'miss'
        rows.append([c, CHAMP_LABELS.get(c, c), f'{LMM_OFFSETS_MS[c]:+.1f}', 'yes' if fp else 'no', fp['n'] if fp else '', fp['date'] if fp else '', f"{fp['median']:+.1f}" if fp else '', f"[{fp['ci_lo']:+.1f}, {fp['ci_hi']:+.1f}]" if fp else '', outcome])
    write_csv(os.path.join(HERE, 'table_flag_rule.csv'), ['championship', 'label', 'lmm_offset_ms', 'flag_fires', 'at_n', 'at_date', 'median_at_flag', 'ci_at_flag', 'outcome'], rows)

def plot_live(results):
    fig, ax = plt.subplots(figsize=(14, 7))
    palette = {'WCH2022': '#d45500', 'WCH2025': '#8b0000'}
    other_color = '#b0b0b0'
    for c in TARGET_CHAMPS:
        if c not in results:
            continue
        r = results[c]
        tl = r['timeline']
        if not tl:
            continue
        ns = [t['n'] for t in tl]
        meds = [t['median'] for t in tl]
        col = palette.get(c, other_color)
        lw = 2.5 if c in palette else 0.9
        alpha = 1.0 if c in palette else 0.45
        zorder = 10 if c in palette else 1
        label = CHAMP_LABELS.get(c, c) if c in palette else None
        ax.plot(ns, meds, color=col, linewidth=lw, alpha=alpha, zorder=zorder, label=label)
        if c in palette:
            ci_lo = [t['ci_lo'] for t in tl]
            ci_hi = [t['ci_hi'] for t in tl]
            ax.fill_between(ns, ci_lo, ci_hi, color=col, alpha=0.12, zorder=zorder - 1)
    if 'WCH2022' not in results:
        eugene_tl, eugene_fs = ([], [])
    else:
        eugene_tl = results['WCH2022']['timeline']
        eugene_fs = results['WCH2022']['fs_dates']
    for fs_date in eugene_fs:
        pts = [t for t in eugene_tl if t['date'] == fs_date]
        if pts:
            xn = pts[-1]['n']
            ax.axvline(xn, color='#d45500', linewidth=1.3, linestyle=':', alpha=0.7, zorder=15)
            ax.text(xn + 1, ax.get_ylim()[0] if ax.get_ylim()[0] else -25, f'DQ {fs_date}', fontsize=7.5, color='#d45500', rotation=90, va='bottom', ha='left')
    ax.axhline(0, color='#666666', linewidth=1, linestyle='-')
    ax.axhspan(-10, 10, color='#e8e8e8', alpha=0.4, zorder=0, label='within +/- 10 ms')
    ax.set_xlabel('Starts with prior-championship history (cumulative)', fontsize=12)
    ax.set_ylabel('Running median difference from prior history (ms)', fontsize=12)
    ax.set_title('Live calibration monitor: could a championship detect its own offset?', fontsize=13, fontweight='bold', pad=12)
    ax.legend(loc='upper left', fontsize=9)
    plt.tight_layout()
    path = os.path.join(HERE, 'fig_live_estimate.png')
    fig.savefig(path, dpi=200, bbox_inches='tight')
    plt.close(fig)
    print(f'  Saved {path}')

def main():
    print('Sequential alarm: live calibration monitor simulation')
    print(f'  Reading {DATA_CSV}')
    all_rows = load_starts()
    print(f'  Loaded {len(all_rows)} starts')
    athlete_db = {}
    for r in all_rows:
        if r['ruling'] != 'valid' or not r['rt']:
            continue
        try:
            rt = float(r['rt'])
        except ValueError:
            continue
        key = (r['athlete'], r['event_type'], r['championship'])
        athlete_db.setdefault(key, []).append(rt)
    results = {}
    for c in TARGET_CHAMPS:
        print(f'\n  Processing {c} ({CHAMP_LABELS.get(c, c)})...')
        res = process_championship(c, all_rows, athlete_db)
        if res:
            results[c] = res
            fp = res['flag']
            print(f"    final median: {res['final_median']:+.1f} ms  (LMM offset: {LMM_OFFSETS_MS[c]:+.1f})  n={res['final_n']}  within 5: {res['within_5'] or '—'}  within 3: {res['within_3'] or '—'}  flag: {(fp['n'] if fp else 'never')}")
    print('\n--- Writing outputs ---')
    write_summary(results)
    write_checkpoints(results)
    write_eugene_detail(results)
    write_flag_table(results)
    plot_live(results)
    print('\nAll Sequential alarm outputs complete.')
if __name__ == '__main__':
    main()
