from pathlib import Path
import json
import numpy as np
import pandas as pd
import os
ROOT = Path(__file__).resolve().parents[1]

def csv_new(p, d):
    d.to_csv(p, index=False, lineterminator='\n')

def make(out):
    out = Path(out)
    d = pd.read_csv(ROOT / 'data/lanes/rt_waveform_lanes.csv', encoding='utf-8-sig')
    d = d[d.red_minus_onset_ms.notna() & d.onset_5pct_s.notna()].copy()
    d['championship'] = d.race_id.str.split('-').str[0]
    rng = np.random.default_rng(20260928 + 997)
    rows = []
    drawrows = []
    for c, g in d.groupby('championship', sort=True):
        groups = [z for _, z in g.groupby('race_id', sort=True)]
        ons = []
        dets = []
        for i in range(5000):
            k = rng.integers(0, len(groups), len(groups))
            on = np.concatenate([1000 * groups[j].onset_5pct_s.to_numpy() for j in k])
            de = np.concatenate([groups[j].red_minus_onset_ms.to_numpy() for j in k])
            om = float(np.median(on))
            dm = float(np.median(de))
            ons.append(om)
            dets.append(dm)
            drawrows.append(dict(championship=c, draw=i, onset_median_ms=om, detection_position_median_ms=dm))
        rows.append(dict(championship=c, lanes=len(g), races=len(groups), push_onset_median_ms=float(np.median(1000 * g.onset_5pct_s)), push_onset_low_ms=float(np.quantile(ons, 0.025)), push_onset_high_ms=float(np.quantile(ons, 0.975)), detection_position_median_ms=float(np.median(g.red_minus_onset_ms)), detection_position_low_ms=float(np.quantile(dets, 0.025)), detection_position_high_ms=float(np.quantile(dets, 0.975))))
    table = pd.DataFrame(rows).sort_values('push_onset_median_ms').reset_index(drop=True)
    csv_new(out / 'force_trace_medians_and_intervals.csv', table)
    csv_new(out / 'force_trace_bootstrap_draws.csv', pd.DataFrame(drawrows))
    return table
if __name__ == '__main__':
    make(Path(os.environ['REPRO_OUTPUT_DIR']) / 'model')
