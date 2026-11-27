import os, sys, json
os.environ['TEMP'] = os.environ['TMP'] = os.environ['TMPDIR'] = os.path.join(os.path.dirname(__file__), 'tmp')
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True
from pathlib import Path
import numpy as np
import pandas as pd
HERE = Path(__file__).resolve().parents[1]
DATA_RT = HERE / 'data/derived/rt_athletes.csv'
OUT = Path(os.environ['REPRO_OUTPUT_DIR']) / 'athletes/margins'
FIG = OUT / 'figures'
SPRINT_HURDLES = ['100m', '200m', '110mH', '100mH']

def load():
    df = pd.read_csv(DATA_RT, keep_default_na=False)
    df['result_f'] = pd.to_numeric(df.result, errors='coerce')
    df['rt_f'] = pd.to_numeric(df.rt_s, errors='coerce')
    sp = df[df.event.isin(SPRINT_HURDLES)].copy()
    return sp

def medal_margins(sp):
    fi = sp[(sp['round'] == 'F') & (sp.status == 'OK') & sp.result_f.notna()]
    rows = []
    for rid, grp in fi.groupby('race_id'):
        grp = grp.sort_values('result_f').reset_index(drop=True)
        n = len(grp)
        evt = f'{grp.comp.iloc[0]}{grp.year.iloc[0]}-{grp.event.iloc[0]}-{grp.sex.iloc[0]}'
        row = dict(race_id=rid, event_label=evt, comp=grp.comp.iloc[0], year=grp.year.iloc[0], event=grp.event.iloc[0], sex=grp.sex.iloc[0], n_finishers=n)
        if n >= 2:
            row['gold_silver_ms'] = round((grp.result_f.iloc[1] - grp.result_f.iloc[0]) * 1000, 1)
        if n >= 4:
            row['bronze_fourth_ms'] = round((grp.result_f.iloc[3] - grp.result_f.iloc[2]) * 1000, 1)
            row['rt_bronze'] = grp.rt_f.iloc[2] if pd.notna(grp.rt_f.iloc[2]) else None
            row['rt_fourth'] = grp.rt_f.iloc[3] if pd.notna(grp.rt_f.iloc[3]) else None
        rows.append(row)
    return pd.DataFrame(rows)

def qualifying_margins(sp):
    sf = sp[(sp['round'] == 'SF') & (sp.status == 'OK') & sp.result_f.notna()]
    fi = sp[(sp['round'] == 'F') & (sp.status == 'OK')]
    rows = []
    for (c, y, e, s), grp in sf.groupby(['comp', 'year', 'event', 'sex']):
        grp = grp.sort_values('result_f').reset_index(drop=True)
        n_finalists = len(fi[(fi.comp == c) & (fi.year == y) & (fi.event == e) & (fi.sex == s)])
        if n_finalists == 0 or len(grp) <= n_finalists:
            continue
        last_q = grp.result_f.iloc[n_finalists - 1]
        first_out = grp.result_f.iloc[n_finalists]
        rows.append(dict(event_label=f'{c}{y}-{e}-{s}', comp=c, year=y, event=e, sex=s, n_finalists=n_finalists, n_semifinalists=len(grp), q_margin_ms=round((first_out - last_q) * 1000, 1)))
    return pd.DataFrame(rows)

def compare_margins(margins_ms, thresholds):
    results = {}
    valid = margins_ms[np.isfinite(margins_ms)]
    n = len(valid)
    for t in thresholds:
        below = int((valid < t).sum())
        at_or_below = int((valid <= t).sum())
        results[t] = dict(n=n, below=below, pct_below=round(100 * below / n, 1) if n else 0)
    return results

def rt_swap_analysis(medal_df):
    has_data = medal_df.dropna(subset=['bronze_fourth_ms', 'rt_bronze', 'rt_fourth'])
    n_total = len(has_data)
    flips = 0
    details = []
    for _, r in has_data.iterrows():
        margin_s = r.bronze_fourth_ms / 1000
        rt_diff_s = abs(r.rt_fourth - r.rt_bronze)
        rt_diff_ms = rt_diff_s * 1000
        would_flip = r.bronze_fourth_ms < rt_diff_ms
        if would_flip:
            flips += 1
        details.append(dict(event_label=r.event_label, margin_ms=r.bronze_fourth_ms, rt_diff_ms=round(rt_diff_ms, 1), would_flip=would_flip))
    return (flips, n_total, pd.DataFrame(details))

def plot_margins(gs_ms, bf_ms, q_ms, out_png, out_pdf):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    fig, axes = plt.subplots(1, 3, figsize=(16, 6.5))
    fig.patch.set_facecolor('white')
    marks = [(18, '#2a9d8f', 'Eugene offset (18 ms)'), (28, '#e9c46a', 'Lane gap, Tokyo 100 m (28 ms)'), (34, '#e76f51', 'Eugene–Tokyo span (34 ms)')]
    datasets = [(gs_ms, 'Gold to silver', axes[0]), (bf_ms, 'Bronze to fourth', axes[1]), (q_ms, 'Last qualifier to first out', axes[2])]
    for data, title, ax in datasets:
        valid = data[np.isfinite(data)]
        bins = np.arange(0, max(valid.max() + 10, 220), 10)
        ax.hist(valid, bins=bins, color='#adb5bd', edgecolor='white', linewidth=0.5, alpha=0.85)
        med = np.median(valid)
        ax.axvline(med, color='#495057', linewidth=1.5, linestyle='-')
        for ms, color, _ in marks:
            ax.axvline(ms, color=color, linewidth=2, linestyle='--', alpha=0.9)
        below_34 = 100 * (valid < 34).mean()
        ax.text(0.97, 0.97, f'n = {len(valid)}\n{below_34:.0f}% under 34 ms', transform=ax.transAxes, ha='right', va='top', fontsize=9, color='#495057', bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='#dee2e6', alpha=0.9))
        ax.set_xlabel('Margin (ms)', fontsize=10)
        ax.set_ylabel('Number of races', fontsize=10)
        ax.set_title(title, fontsize=12, fontweight='bold', pad=8)
    handles = [Line2D([0], [0], color='#495057', linewidth=1.5, linestyle='-', label=f'Median')]
    for ms, color, label in marks:
        handles.append(Line2D([0], [0], color=color, linewidth=2, linestyle='--', label=label))
    fig.legend(handles=handles, loc='lower center', ncol=4, fontsize=9, frameon=True, fancybox=True, edgecolor='#dee2e6', bbox_to_anchor=(0.5, -0.02))
    fig.suptitle('Sprint and hurdles margins at World Championships and Olympics\nvs. the timing differences between championships', fontsize=14, fontweight='bold', y=1.01)
    fig.tight_layout(rect=[0, 0.06, 1, 0.97])
    fig.savefig(out_png, dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(out_pdf, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'  Saved {out_png}')

def main():
    OUT.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    print('Loading data...')
    sp = load()
    print(f'  Sprint/hurdles rows: {len(sp)}')
    print('\n(1) Medal margins...')
    mdf = medal_margins(sp)
    mdf.to_csv(OUT / 'medal_margins.csv', index=False, lineterminator='\n')
    gs = mdf.gold_silver_ms.dropna().values
    bf = mdf.bronze_fourth_ms.dropna().values
    print(f'  Gold-silver: {len(gs)} finals, median {np.median(gs):.0f} ms, mean {np.mean(gs):.0f} ms')
    print(f'  Bronze-4th:  {len(bf)} finals, median {np.median(bf):.0f} ms, mean {np.mean(bf):.0f} ms')
    print('\n  Qualifying margins...')
    qdf = qualifying_margins(sp)
    qdf.to_csv(OUT / 'qualifying_margins.csv', index=False, lineterminator='\n')
    q = qdf.q_margin_ms.values
    print(f'  Qualifying: {len(q)} events, median {np.median(q):.0f} ms, mean {np.mean(q):.0f} ms')
    for name, arr in [('gold_silver', gs), ('bronze_fourth', bf), ('qualifying', q)]:
        shares = {}
        for t in [10, 20, 34]:
            below = int((arr < t).sum())
            at = int((arr <= t).sum())
            shares[f'below_{t}ms'] = below
            shares[f'at_or_below_{t}ms'] = at
            shares[f'pct_below_{t}ms'] = round(100 * below / len(arr), 1)
        print(f'\n  {name} (n={len(arr)}):')
        print(f'    median = {np.median(arr):.0f} ms')
        for t in [10, 20, 34]:
            print(f"    < {t} ms: {shares[f'below_{t}ms']} of {len(arr)} ({shares[f'pct_below_{t}ms']:.0f}%)")
    print('\n\n(2) Comparisons...')
    thresholds = [18, 28, 34]
    comparisons = {}
    for name, arr in [('gold_silver', gs), ('bronze_fourth', bf), ('qualifying', q)]:
        c = compare_margins(arr, thresholds)
        comparisons[name] = c
        for t in thresholds:
            print(f"  {name}: {t} ms > margin in {c[t]['below']} of {c[t]['n']} ({c[t]['pct_below']:.0f}%)")
    print('\n(3) RT swap analysis...')
    flips, n_total, swap_df = rt_swap_analysis(mdf)
    swap_df.to_csv(OUT / 'rt_swap_detail.csv', index=False, lineterminator='\n')
    print(f'  Finals with RT data for bronze and 4th: {n_total}')
    print(f'  Swapping RTs would flip the medal in {flips} of {n_total} ({100 * flips / n_total:.0f}%)')
    flip_rows = swap_df[swap_df.would_flip]
    if len(flip_rows) > 0:
        print('  Flips:')
        print(flip_rows.to_string(index=False))
    print('\n(4) Figure...')
    plot_margins(gs, bf, q, FIG / 'fig_margins-d.png', FIG / 'fig_margins-d.pdf')
    summary = dict(gold_silver=dict(n=len(gs), median=round(float(np.median(gs)), 1), mean=round(float(np.mean(gs)), 1)), bronze_fourth=dict(n=len(bf), median=round(float(np.median(bf)), 1), mean=round(float(np.mean(bf)), 1)), qualifying=dict(n=len(q), median=round(float(np.median(q)), 1), mean=round(float(np.mean(q)), 1)), comparisons=comparisons, rt_swap=dict(flips=flips, n_total=n_total, pct=round(100 * flips / n_total, 1) if n_total else 0))
    with open(OUT / 'summary_d.json', 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2)
        f.write('\n')
    print('\nDone.')
if __name__ == '__main__':
    main()
