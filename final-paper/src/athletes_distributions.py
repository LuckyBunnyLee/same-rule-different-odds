import os, sys, json
os.environ['TEMP'] = os.environ['TMP'] = os.environ['TMPDIR'] = os.path.join(os.path.dirname(__file__), 'tmp')
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True
from pathlib import Path
import numpy as np
import pandas as pd
HERE = Path(__file__).resolve().parents[1]
DATA = HERE / 'data'
OUT = Path(os.environ['REPRO_OUTPUT_DIR']) / 'athletes/distributions'
FIG = OUT / 'figures'
KEYS = ['athlete', 'sex', 'event', 'round']
NICE = {'WCH1999': 'Seville 1999', 'WCH2001': 'Edmonton 2001', 'WCH2003': 'Paris 2003', 'WCH2005': 'Helsinki 2005', 'WCH2007': 'Osaka 2007', 'WCH2009': 'Berlin 2009', 'WCH2011': 'Daegu 2011', 'WCH2013': 'Moscow 2013', 'WCH2015': 'Beijing 2015', 'WCH2017': 'London 2017', 'WCH2019': 'Doha 2019', 'WCH2022': 'Eugene 2022', 'WCH2023': 'Budapest 2023', 'WCH2025': 'Tokyo 2025', 'OG2020': 'Tokyo 2020', 'OG2024': 'Paris 2024', 'WIC2024': 'Glasgow 2024', 'WIC2025': 'Nanjing 2025'}
YEAR = {'WCH1999': 1999, 'WCH2001': 2001, 'WCH2003': 2003, 'WCH2005': 2005, 'WCH2007': 2007, 'WCH2009': 2009, 'WCH2011': 2011, 'WCH2013': 2013, 'WCH2015': 2015, 'WCH2017': 2017, 'WCH2019': 2019, 'OG2020': 2021, 'WCH2022': 2022, 'WCH2023': 2023, 'OG2024': 2024, 'WIC2024': 2024.3, 'WIC2025': 2025.2, 'WCH2025': 2025}

def load_all():
    raw = pd.read_csv(DATA / 'starts.csv', keep_default_na=False)
    raw['rt_ms'] = pd.to_numeric(raw.rt, errors='coerce') * 1000
    offsets = pd.read_csv(Path(os.environ['REPRO_OUTPUT_DIR']) / 'model/offsets.csv')
    return (raw, offsets)

def valid_starts(raw):
    return raw[(raw.ruling == 'valid') & np.isfinite(raw.rt_ms)].copy()

def classifiable_identified(raw):
    classifiable = ((raw.ruling == 'valid') & (raw.rt_ms >= 100) | (raw.ruling == 'FS') & (raw.rt_ms < 100)) & np.isfinite(raw.rt_ms)
    identified = raw.athlete != ''
    return raw[classifiable & identified].copy()

def match_pair(calls, cA, cB):
    sA = calls[calls.championship == cA]
    sB = calls[calls.championship == cB]
    cols = KEYS + ['championship', 'start_id', 'rt_ms', 'event_type']
    pairs = sA[cols].merge(sB[cols], on=KEYS, suffixes=('_fast', '_slow'))
    pairs['gap_ms'] = pairs.rt_ms_slow - pairs.rt_ms_fast
    return pairs

def plot_histograms(pairs, cA, cB, out_png, out_pdf):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    nA, nB = (NICE[cA], NICE[cB])
    rtA = pairs.rt_ms_fast.values
    rtB = pairs.rt_ms_slow.values
    medA, medB = (np.median(rtA), np.median(rtB))
    fig, ax = plt.subplots(figsize=(10, 5.5))
    fig.patch.set_facecolor('white')
    bins = np.arange(90, 240, 5)
    ax.hist(rtA, bins=bins, alpha=0.55, color='#e76f51', edgecolor='white', linewidth=0.5, label=f'{nA}  (median {medA:.0f} ms)')
    ax.hist(rtB, bins=bins, alpha=0.55, color='#264653', edgecolor='white', linewidth=0.5, label=f'{nB}  (median {medB:.0f} ms)')
    ax.axvline(medA, color='#e76f51', linestyle='--', linewidth=1.8)
    ax.axvline(medB, color='#264653', linestyle='--', linewidth=1.8)
    shift = medB - medA
    ax.annotate(f'{shift:.0f} ms shift', xy=((medA + medB) / 2, ax.get_ylim()[1] * 0.85), ha='center', fontsize=11, fontweight='bold', color='#2a9d8f')
    ax.set_xlabel('Recorded reaction time (ms)', fontsize=11)
    ax.set_ylabel('Number of starts', fontsize=11)
    ax.set_title(f'Same 87 athletes, same event and round:\nthe whole distribution shifts, not just the tail', fontsize=13, fontweight='bold', pad=12)
    ax.legend(fontsize=10, loc='upper right')
    ax.text(0.02, 0.95, f'{len(pairs)} matched performances from 87 athletes.\nNo model adjustment — raw recorded reactions.', transform=ax.transAxes, va='top', fontsize=8, color='#666')
    fig.tight_layout()
    fig.savefig(out_png, dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(out_pdf, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'  Saved {out_png}')
    return dict(median_fast=round(medA, 1), median_slow=round(medB, 1), shift=round(shift, 1), n_pairs=len(pairs))

def round_label(r):
    if r in ('PR', 'R1'):
        return 'Heats'
    elif r == 'SF':
        return 'Semifinals'
    elif r == 'FI':
        return 'Finals'
    return r

def event_label(e, et):
    if et == 'hurdles':
        return 'Hurdles'
    return e

def subgroup_analysis(pairs, cA, cB):
    rows = []
    pairs = pairs.copy()
    pairs['round_label'] = pairs['round'].map(round_label)
    pairs['event_label'] = pairs.apply(lambda r: event_label(r.event, r.event_type_fast), axis=1)
    groups = [('Sex: Men', pairs[pairs.sex == 'M']), ('Sex: Women', pairs[pairs.sex == 'W'])]
    for ev in sorted(pairs.event_label.unique()):
        groups.append((f'Event: {ev}', pairs[pairs.event_label == ev]))
    for rd in ['Heats', 'Semifinals', 'Finals']:
        sub = pairs[pairs.round_label == rd]
        if len(sub) > 0:
            groups.append((f'Round: {rd}', sub))
    for label, sub in groups:
        if len(sub) < 3:
            continue
        gaps = sub.gap_ms.values
        ath_meds = sub.groupby('athlete').gap_ms.median()
        med = float(np.median(gaps))
        q25, q75 = (float(np.quantile(gaps, 0.25)), float(np.quantile(gaps, 0.75)))
        rows.append(dict(group=label, n_pairs=len(sub), n_athletes=len(ath_meds), median_gap=round(med, 1), q25_gap=round(q25, 1), q75_gap=round(q75, 1), pct_faster=round(100 * (ath_meds > 0).mean(), 1)))
    return pd.DataFrame(rows)

def plot_subgroups(all_subs, pair_labels, out_png, out_pdf):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    n_panels = len(all_subs)
    fig, axes = plt.subplots(1, n_panels, figsize=(5.5 * n_panels, 7), sharey=True)
    fig.patch.set_facecolor('white')
    if n_panels == 1:
        axes = [axes]
    colors = ['#2a9d8f', '#e76f51', '#264653']
    for idx, (sub_df, label, color) in enumerate(zip(all_subs, pair_labels, colors)):
        ax = axes[idx]
        y = np.arange(len(sub_df))
        ax.errorbar(sub_df.median_gap, y, xerr=[sub_df.median_gap - sub_df.q25_gap, sub_df.q75_gap - sub_df.median_gap], fmt='o', color=color, capsize=4, markersize=7, linewidth=1.5, capthick=1.2)
        ax.axvline(0, color='#ccc', linewidth=0.8)
        grand = sub_df.median_gap.median()
        ax.axvline(grand, color=color, linewidth=1.2, linestyle='--', alpha=0.5, label=f'Grand median = {grand:.0f} ms')
        ax.set_yticks(y)
        ax.set_yticklabels(sub_df.group, fontsize=9)
        ax.set_xlabel('Median gap (ms)\nfaster-reading meet →', fontsize=10)
        ax.set_title(label, fontsize=11, fontweight='bold')
        ax.legend(fontsize=8, loc='lower right')
        for i, row in sub_df.iterrows():
            ax.text(row.q75_gap + 1, y[i], f'n={row.n_pairs}', va='center', fontsize=7, color='#888')
    fig.suptitle('The shift is similar across sex, event and round:\na timing setting moves the whole field, not one group', fontsize=13, fontweight='bold', y=1.02)
    fig.tight_layout()
    fig.savefig(out_png, dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(out_pdf, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'  Saved {out_png}')

def plot_timeline(valid, offsets, out_png, out_pdf):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    outdoor = [c for c in offsets.championship if not c.startswith('WIC')]
    stats = []
    for ch in outdoor:
        sub = valid[valid.championship == ch]
        if len(sub) == 0:
            continue
        rts = sub.rt_ms.values
        stats.append(dict(championship=ch, year=YEAR.get(ch, 2020), n=len(rts), median=float(np.median(rts)), q25=float(np.quantile(rts, 0.25)), q75=float(np.quantile(rts, 0.75)), mean=float(np.mean(rts))))
    sdf = pd.DataFrame(stats).sort_values('year')
    fastest = sdf.loc[sdf['median'].idxmin()]
    slowest = sdf.loc[sdf['median'].idxmax()]
    fig, ax = plt.subplots(figsize=(13, 6))
    fig.patch.set_facecolor('white')
    ax.fill_between(sdf.year, sdf.q25, sdf.q75, alpha=0.18, color='#2a9d8f', label='Middle half (IQR)')
    ax.plot(sdf.year, sdf['median'], 'o-', color='#2a9d8f', markersize=7, linewidth=1.5, label='Median', zorder=3)
    ax.plot(fastest.year, fastest['median'], 's', color='#e76f51', markersize=12, zorder=4, markeredgecolor='white', markeredgewidth=1.5)
    ax.annotate(f"{NICE[fastest.championship]}\n{fastest['median']:.0f} ms", xy=(fastest.year, fastest['median']), xytext=(fastest.year - 2.5, fastest['median'] - 8), fontsize=9, fontweight='bold', color='#e76f51', arrowprops=dict(arrowstyle='->', color='#e76f51', lw=1.2))
    ax.plot(slowest.year, slowest['median'], 's', color='#264653', markersize=12, zorder=4, markeredgecolor='white', markeredgewidth=1.5)
    ax.annotate(f"{NICE[slowest.championship]}\n{slowest['median']:.0f} ms", xy=(slowest.year, slowest['median']), xytext=(slowest.year + 0.8, slowest['median'] + 6), fontsize=9, fontweight='bold', color='#264653', arrowprops=dict(arrowstyle='->', color='#264653', lw=1.2))
    swing = sdf[sdf.championship.isin(['WCH2022', 'WCH2023', 'WCH2025'])]
    for _, r in swing.iterrows():
        ax.plot(r.year, r['median'], 'o', color='#e76f51', markersize=10, zorder=5, markeredgecolor='white', markeredgewidth=1)
    ax.set_xlabel('Year', fontsize=11)
    ax.set_ylabel('Recorded reaction time (ms)', fontsize=11)
    ax.set_title('Raw championship medians 1999–2025: the fastest and slowest\nreadings are both within the last four years', fontsize=13, fontweight='bold', pad=12)
    ax.legend(fontsize=9, loc='upper left')
    ax.text(0.98, 0.04, 'Outdoor world championships and Olympic Games only.\nRaw valid recorded reactions, no model adjustment.\nOrange circles: the three consecutive World Championships (2022, 2023, 2025).', transform=ax.transAxes, ha='right', va='bottom', fontsize=7.5, color='#666')
    ax.set_xlim(1997.5, 2026.5)
    fig.tight_layout()
    fig.savefig(out_png, dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(out_pdf, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'  Saved {out_png}')
    return sdf

def main():
    OUT.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    print('Loading data...')
    raw, offsets = load_all()
    valid = valid_starts(raw)
    calls = classifiable_identified(raw)
    offset_map = offsets.set_index('championship').offset.to_dict()
    print('\n(1) Eugene-Tokyo overlaid histograms...')
    pairs_et = match_pair(calls, 'WCH2022', 'WCH2025')
    assert len(pairs_et) == 152
    n_ath = pairs_et.athlete.nunique()
    assert n_ath == 87
    hist_stats = plot_histograms(pairs_et, 'WCH2022', 'WCH2025', FIG / 'fig_histograms-c.png', FIG / 'fig_histograms-c.pdf')
    print(f'  {json.dumps(hist_stats)}')
    print('\n(2) Subgroup analysis for top 3 pairs...')
    top3 = [('WCH2022', 'WCH2025', 'Eugene 2022 vs Tokyo 2025\n(34 ms offset gap)'), ('WCH2022', 'WCH2015', 'Eugene 2022 vs Beijing 2015\n(24 ms offset gap)'), ('WCH2022', 'WCH2017', 'Eugene 2022 vs London 2017\n(23 ms offset gap)')]
    all_subs = []
    pair_labels = []
    for cA, cB, label in top3:
        p = match_pair(calls, cA, cB)
        sub = subgroup_analysis(p, cA, cB)
        sub.to_csv(OUT / f'subgroups_{cA}_{cB}.csv', index=False, lineterminator='\n')
        all_subs.append(sub)
        pair_labels.append(label)
        print(f'  {NICE[cA]} vs {NICE[cB]}: {len(sub)} subgroups')
        print(sub[['group', 'n_pairs', 'median_gap', 'pct_faster']].to_string(index=False))
    plot_subgroups(all_subs, pair_labels, FIG / 'fig_subgroups-c.png', FIG / 'fig_subgroups-c.pdf')
    print('\n(3) Timeline 1999-2025...')
    tl = plot_timeline(valid, offsets, FIG / 'fig_timeline-c.png', FIG / 'fig_timeline-c.pdf')
    tl.to_csv(OUT / 'timeline_stats.csv', index=False, lineterminator='\n')
    print(tl[['championship', 'year', 'n', 'median', 'mean']].to_string(index=False))
    fastest_ch = tl.loc[tl['median'].idxmin(), 'championship']
    slowest_ch = tl.loc[tl['median'].idxmax(), 'championship']
    fastest_med = tl.loc[tl['median'].idxmin(), 'median']
    slowest_med = tl.loc[tl['median'].idxmax(), 'median']
    print(f'\n  Fastest raw median: {NICE[fastest_ch]} ({fastest_med:.0f} ms)')
    print(f'  Slowest raw median: {NICE[slowest_ch]} ({slowest_med:.0f} ms)')
    swing = tl[tl.championship.isin(['WCH2022', 'WCH2023', 'WCH2025'])]
    print(f'  Consecutive Worlds swing:')
    for _, r in swing.iterrows():
        print(f"    {NICE[r.championship]}: median {r['median']:.0f} ms")
    print('\n(4) Raw means per championship...')
    all_champs = sorted(offsets.championship)
    mean_rows = []
    for ch in all_champs:
        sub = valid[valid.championship == ch]
        if len(sub) == 0:
            continue
        mean_rows.append(dict(championship=ch, name=NICE.get(ch, ch), n_valid=len(sub), mean_rt_ms=round(float(sub.rt_ms.mean()), 1), median_rt_ms=round(float(sub.rt_ms.median()), 1)))
    means = pd.DataFrame(mean_rows).sort_values('mean_rt_ms')
    means.to_csv(OUT / 'raw_means.csv', index=False, lineterminator='\n')
    print(means.to_string(index=False))
    summary = dict(histogram=hist_stats, fastest_raw_median=dict(championship=fastest_ch, name=NICE[fastest_ch], median_ms=round(fastest_med, 1)), slowest_raw_median=dict(championship=slowest_ch, name=NICE[slowest_ch], median_ms=round(slowest_med, 1)))
    with open(OUT / 'summary_c.json', 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2)
        f.write('\n')
    print('\nDone.')
if __name__ == '__main__':
    main()
