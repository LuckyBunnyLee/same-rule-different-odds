import os, sys, json
os.environ['TEMP'] = os.environ['TMP'] = os.environ['TMPDIR'] = os.path.join(os.path.dirname(__file__), 'tmp')
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True
from pathlib import Path
import numpy as np
import pandas as pd
HERE = Path(__file__).resolve().parents[1]
DATA = HERE / 'data'
OUT = Path(os.environ['REPRO_OUTPUT_DIR']) / 'athletes/pairs'
FIG = OUT / 'figures'
KEYS = ['athlete', 'sex', 'event', 'round']
NICE = {'WCH2022': 'Eugene 2022', 'WIC2024': 'Glasgow 2024', 'OG2020': 'Tokyo 2020', 'OG2024': 'Paris 2024', 'WCH2023': 'Budapest 2023', 'WIC2025': 'Nanjing 2025', 'WCH2019': 'Doha 2019', 'WCH2017': 'London 2017', 'WCH2015': 'Beijing 2015', 'WCH2025': 'Tokyo 2025'}

def load_data():
    raw = pd.read_csv(DATA / 'starts.csv', keep_default_na=False)
    raw['rt_ms'] = pd.to_numeric(raw.rt, errors='coerce') * 1000
    classifiable = ((raw.ruling == 'valid') & (raw.rt_ms >= 100) | (raw.ruling == 'FS') & (raw.rt_ms < 100)) & np.isfinite(raw.rt_ms)
    identified = raw.athlete != ''
    calls = raw[classifiable & identified].copy()
    assert calls.start_id.is_unique
    offsets = pd.read_csv(Path(os.environ['REPRO_OUTPUT_DIR']) / 'model/offsets.csv')
    return (calls, offsets)

def pairwise_analysis(calls, offsets):
    offset_map = offsets.set_index('championship').offset.to_dict()
    champs = sorted(calls.championship.unique())
    rows = []
    for cA in champs:
        for cB in champs:
            if cA == cB:
                continue
            oA, oB = (offset_map[cA], offset_map[cB])
            if oA >= oB:
                continue
            sA = calls[calls.championship == cA]
            sB = calls[calls.championship == cB]
            cols = KEYS + ['championship', 'start_id', 'rt_ms']
            pairs = sA[cols].merge(sB[cols], on=KEYS, suffixes=('_fast', '_slow'))
            if len(pairs) == 0:
                continue
            pairs['gap_ms'] = pairs.rt_ms_slow - pairs.rt_ms_fast
            ath = pairs.groupby('athlete').gap_ms.median().reset_index()
            n = len(ath)
            rows.append(dict(champ_fast=cA, champ_slow=cB, offset_fast=oA, offset_slow=oB, offset_diff=oB - oA, n_pairs=len(pairs), n_athletes=n, faster=int((ath.gap_ms > 0).sum()), tied=int((ath.gap_ms == 0).sum()), slower=int((ath.gap_ms < 0).sum()), pct_faster=100.0 * (ath.gap_ms > 0).sum() / n if n else np.nan, median_gap_ms=float(ath.gap_ms.median())))
    return pd.DataFrame(rows)

def dose_response(pair_df):
    bins = [('20 ms or more', pair_df.offset_diff >= 20), ('10-20 ms', (pair_df.offset_diff >= 10) & (pair_df.offset_diff < 20)), ('5-10 ms', (pair_df.offset_diff >= 5) & (pair_df.offset_diff < 10)), ('Under 5 ms', pair_df.offset_diff < 5)]
    rows = []
    for label, mask in bins:
        sub = pair_df[mask]
        n_pairs = len(sub)
        total_ath = int(sub.n_athletes.sum())
        total_faster = int(sub.faster.sum())
        pct = 100.0 * total_faster / total_ath if total_ath else 0
        pct_range = f'{sub.pct_faster.min():.1f}-{sub.pct_faster.max():.1f}%'
        rows.append(dict(bin=label, n_pairs=n_pairs, total_athletes=total_ath, total_faster=total_faster, pct_faster=round(pct, 1), pair_pct_range=pct_range))
    return pd.DataFrame(rows)

def plot_slope(pair_df, out_png, out_pdf):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    x = pair_df.offset_diff.values
    y = pair_df.median_gap_ms.values
    A = np.vstack([x, np.ones(len(x))]).T
    slope, intercept = np.linalg.lstsq(A, y, rcond=None)[0]
    r = np.corrcoef(x, y)[0, 1]
    fig, ax = plt.subplots(figsize=(8, 7))
    fig.patch.set_facecolor('white')
    lim = max(x.max(), y.max()) * 1.08
    ax.plot([0, lim], [0, lim], color='#bbb', linestyle='--', linewidth=1, label='1 : 1', zorder=1)
    xf = np.array([0, lim])
    ax.plot(xf, slope * xf + intercept, color='#e76f51', linewidth=1.5, label=f'Fit: slope = {slope:.2f}, intercept = {intercept:.1f} ms', zorder=2)
    sizes = pair_df.n_athletes.values
    ax.scatter(x, y, s=sizes * 1.5, c='#2a9d8f', alpha=0.8, edgecolors='white', linewidth=0.5, zorder=3)
    ax.set_xlim(-0.5, lim)
    ax.set_ylim(min(y.min(), -1) - 1, lim)
    ax.set_xlabel('Championship offset difference (ms)', fontsize=11)
    ax.set_ylabel('Median within-athlete gap in recorded reaction (ms)', fontsize=11)
    ax.set_title(f'Recorded reactions move millisecond for millisecond\nwith the championship timing setting  (r\u2009=\u2009{r:.2f},  slope\u2009=\u2009{slope:.2f})', fontsize=13, fontweight='bold', pad=12)
    ax.axhline(0, color='#999', linewidth=0.5)
    ax.legend(fontsize=9, loc='upper left')
    ax.text(0.98, 0.04, 'Each point is one championship pair; bubble size = shared athletes.\nGaps are raw matched differences (no model adjustment).', transform=ax.transAxes, ha='right', va='bottom', fontsize=7.5, color='#666')
    fig.tight_layout()
    fig.savefig(out_png, dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(out_pdf, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'  Saved {out_png}')
    return dict(slope=round(slope, 2), intercept=round(intercept, 1), r=round(r, 2))

def plot_matrix_b(mat, n_mat, champs, offsets, out_png, out_pdf):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    offset_map = offsets.set_index('championship').offset.to_dict()
    order = sorted(champs, key=lambda c: offset_map[c])
    mat_s = mat.loc[order, order]
    n_s = n_mat.loc[order, order]
    labels = [NICE.get(c, c) for c in order]
    offvals = [offset_map[c] for c in order]
    n = len(order)
    fig, ax = plt.subplots(figsize=(13, 11))
    fig.patch.set_facecolor('white')
    data = mat_s.values.astype(float)
    norm = TwoSlopeNorm(vmin=40, vcenter=50, vmax=100)
    im = ax.imshow(data, cmap='RdYlGn', norm=norm, aspect='equal')
    for i in range(n):
        for j in range(n):
            if i == j:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor='#e8e8e8', edgecolor='#ddd', lw=0.5))
            elif j < i:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor='#f0f0f0', edgecolor='#ddd', lw=0.5))
            else:
                v = data[i, j]
                nv = int(n_s.iloc[i, j])
                if np.isnan(v) or nv == 0:
                    ax.text(j, i, '—', ha='center', va='center', fontsize=8, color='#aaa')
                else:
                    color = 'white' if v > 82 or v < 45 else 'black'
                    ax.text(j, i - 0.12, f'{v:.0f}%', ha='center', va='center', fontsize=10, fontweight='bold', color=color)
                    ax.text(j, i + 0.28, f'n\u2009=\u2009{nv}', ha='center', va='center', fontsize=6.5, color=color, alpha=0.65)
    ax.set_xticks(range(n))
    ax.set_xticklabels([f'{l}\n({offvals[i]:+.1f} ms)' for i, l in enumerate(labels)], rotation=50, ha='right', fontsize=8.5)
    ax.set_yticks(range(n))
    ax.set_yticklabels([f'{l}  ({offvals[i]:+.1f} ms)' for i, l in enumerate(labels)], fontsize=8.5)
    ax.set_xlabel('Slower-reading championship', fontsize=11, labelpad=8)
    ax.set_ylabel('Faster-reading championship', fontsize=11, labelpad=8)
    ax.set_title('Same athletes, same event and round:\nshare who recorded faster at the faster-reading meet', fontsize=14, fontweight='bold', pad=14)
    cb = fig.colorbar(im, ax=ax, shrink=0.65, pad=0.02, label='% of athletes faster at faster-reading meet')
    cb.set_ticks([40, 50, 60, 70, 80, 90, 100])
    fig.text(0.5, 0.01, 'Each cell: % of shared athletes (same event and round) whose median matched gap\nfavors the faster-reading meet.  Offsets in parentheses are relative to the average\nchampionship.  Upper triangle only: row reads faster than column.  Athlete identities available from 2015.', ha='center', va='bottom', fontsize=7.5, color='#666')
    fig.subplots_adjust(bottom=0.18, left=0.17, right=0.92, top=0.9)
    fig.savefig(out_png, dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(out_pdf, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'  Saved {out_png}')

def build_matrix(pair_df, offsets):
    champs = sorted(offsets[offsets.championship.isin(set(pair_df.champ_fast) | set(pair_df.champ_slow))].sort_values('offset').championship)
    mat = pd.DataFrame(np.nan, index=champs, columns=champs)
    n_mat = pd.DataFrame(0, index=champs, columns=champs)
    for _, r in pair_df.iterrows():
        mat.loc[r.champ_fast, r.champ_slow] = r.pct_faster
        n_mat.loc[r.champ_fast, r.champ_slow] = r.n_athletes
    return (mat, n_mat, champs)

def main():
    OUT.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    print('Loading data...')
    calls, offsets = load_data()
    print(f'  {len(calls)} identified classifiable starts, {calls.championship.nunique()} championships')
    print('Pairwise analysis...')
    pair_df = pairwise_analysis(calls, offsets)
    pair_df = pair_df.sort_values('offset_diff', ascending=False).reset_index(drop=True)
    pair_df.to_csv(OUT / 'pair_summary_sorted_b.csv', index=False, lineterminator='\n')
    print(f'  {len(pair_df)} championship pairs')
    print('Dose-response table...')
    dr = dose_response(pair_df)
    dr.to_csv(OUT / 'dose_response_b.csv', index=False, lineterminator='\n')
    print(dr.to_string(index=False))
    assert dr.n_pairs.tolist() == [5, 10, 8, 6], f'Unexpected bin counts: {dr.n_pairs.tolist()}'
    assert dr.n_pairs.sum() == 29
    above15 = pair_df[pair_df.offset_diff >= 15]
    n_above15 = len(above15)
    min_pct_above15 = above15.pct_faster.min()
    print(f'  Pairs with offset diff >= 15 ms: {n_above15}, all at {min_pct_above15:.1f}% or higher')
    total_votes = int(pair_df.n_athletes.sum())
    total_faster = int(pair_df.faster.sum())
    headline = dict(n_pairs=len(pair_df), pairs_majority_faster=int((pair_df.pct_faster > 50).sum()), total_athlete_votes=total_votes, total_faster=total_faster, headline_pct_faster=round(100 * total_faster / total_votes, 1), median_pair_pct_faster=round(float(pair_df.pct_faster.median()), 1), pairs_above_15ms=n_above15, min_pct_above_15ms=round(min_pct_above15, 1))
    with open(OUT / 'headline_b.json', 'w', encoding='utf-8') as f:
        json.dump(headline, f, indent=2)
        f.write('\n')
    print(json.dumps(headline, indent=2))
    print('\nSlope figure...')
    slope_stats = plot_slope(pair_df, FIG / 'fig_slope-b.png', FIG / 'fig_slope-b.pdf')
    print(f"  slope={slope_stats['slope']}, intercept={slope_stats['intercept']} ms, r={slope_stats['r']}")
    with open(OUT / 'slope_stats_b.json', 'w', encoding='utf-8') as f:
        json.dump(slope_stats, f, indent=2)
        f.write('\n')
    print('Matrix figure...')
    mat, n_mat, champs = build_matrix(pair_df, offsets)
    plot_matrix_b(mat, n_mat, champs, offsets, FIG / 'fig_matrix-b.png', FIG / 'fig_matrix-b.pdf')
    print('\nDone.')
if __name__ == '__main__':
    main()
