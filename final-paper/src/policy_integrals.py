from pathlib import Path
import os, sys
R = Path(__file__).resolve().parent
for k in ('TEMP', 'TMP', 'TMPDIR'):
    os.environ[k] = os.environ.get('TMPDIR',str(R/'tmp'))
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True
os.environ['MPLCONFIGDIR'] = os.environ.get('TMPDIR',str(R/'tmp'))
for k in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[k] = '1'
import argparse, hashlib, json, time, importlib.util
import numpy as np
import pandas as pd
from scipy import stats
NAMES = {'current': 'Current rule', 'guard': 'Uniform 15 ms guard', 'calibration': 'Meet calibration + error', 'installation': 'Installation + official review', 'targeted': 'Targeted review alone'}
CAUSES = {'timing': 1.0, 'mixed': 0.5, 'response': 0.0}

def F(p, x):
    return stats.exponnorm.cdf(np.asarray(x) / 1000, p['tau'] / p['sigma'], loc=p['mu'], scale=p['sigma'])

def odds(p):
    return p / np.maximum(1 - p, 1e-300)

def probabilities(policy, p, shift, bias, estimate, se, measurement, guard):
    dist = lambda t: F(p, t - shift)
    early = lambda t: np.clip((np.asarray(t) - bias - 80) / 20, 0, 1)
    Lt = 99.5 + np.minimum(0, estimate - 1.96 * se)
    Ut = 100.5 + np.maximum(0, estimate + 1.96 * se)

    def endpoints(cdf):
        if policy in ['current', 'guard', 'calibration']:
            cut = 100 if policy == 'current' else 100 - guard if policy == 'guard' else 100 + estimate
            a = cdf(cut)
            return (a, 1 - a, np.zeros_like(estimate))
        if policy == 'targeted':
            a = cdf(Lt)
            v = 1 - cdf(Ut)
            return (a, v, np.maximum(0, 1 - a - v))
        t = 100 + measurement - 2 - 0.5
        v = 100 + measurement + 2 + 0.5
        a = cdf(np.minimum(80, Lt)) + np.where(np.minimum(100, t) > 80, cdf(np.minimum(100, t)) - cdf(80), 0)
        keep = np.where(np.maximum(100, v) < 120, cdf(120) - cdf(np.maximum(100, v)), 0) + 1 - cdf(np.maximum(120, Ut))
        a = np.clip(a, 0, 1)
        keep = np.clip(keep, 0, 1)
        return (a, keep, np.maximum(0, 1 - a - keep))
    wrong, valid, review = endpoints(dist)
    invflag, invkeep, invreview = endpoints(early)
    current = dist(100)
    invcurrent = 1 - early(100)
    isreview = policy in ['targeted', 'installation']
    return dict(wrong=wrong, review=review, invalid_retained=invkeep, invalid_review=invreview, wrong_unresolved=current if isreview else wrong, wrong_50=(wrong + current) / 2 if isreview else wrong, invalid_unresolved=invcurrent if isreview else invkeep, invalid_50=(invkeep + invcurrent) / 2 if isreview else invkeep, at_risk_review=np.maximum(0, current - wrong) if isreview else np.zeros_like(estimate))

def prediction(raw, off, ref, out):
    rows = []
    for champ, g in raw.groupby('championship', sort=True):
        for lo, hi in [(90, 100), (80, 90)]:
            expected = 0.0
            display = 0.0
            standard = 0.0
            for (sex, c), cell in g.groupby(['sex', 'composition_ms'], sort=True):
                p = ref[sex + '_exgauss']['params']
                o = float(off.loc[champ, 'offset'])
                expected += len(cell) * float(F(p, hi - o - c) - F(p, lo - o - c))
                display += len(cell) * float(F(p, hi - 0.5 - o - c) - F(p, lo - 0.5 - o - c))
                standard += len(cell) * float(F(p, hi - o) - F(p, lo - o))
            rt = pd.to_numeric(g.rt, errors='coerce') * 1000
            observed = int(((rt >= lo) & (rt < hi)).sum())
            interval = stats.poisson.ppf([0.025, 0.975], expected).astype(int)
            rows.append(dict(championship=champ, band=f'{lo}-{hi - 1}', field=len(g), expected=expected, poisson_low=int(interval[0]), poisson_high=int(interval[1]), recorded=observed, expected_display_bins=display, expected_sex_only_standardized=standard, recorded_inside_poisson_interval=bool(interval[0] <= observed <= interval[1]), missing_readings=int(rt.isna().sum())))
    d = pd.DataFrame(rows)
    csv(out / 'tables/predicted_recorded_counts.csv', d)
    totals = []
    for band, b in d.groupby('band'):
        for label, cells in [('all18', b), ('Eugene', b[b.championship == 'WCH2022']), ('other17', b[b.championship != 'WCH2022'])]:
            lam = float(cells.expected.sum())
            ci = stats.poisson.ppf([0.025, 0.975], lam).astype(int)
            totals.append(dict(band=band, group=label, expected=lam, recorded=int(cells.recorded.sum()), poisson_low=int(ci[0]), poisson_high=int(ci[1]), probability_zero=float(np.exp(-lam))))
    csv(out / 'tables/prediction_totals.csv', pd.DataFrame(totals))
    assert int(d[d.band == '90-99'].recorded.sum()) == 4
    assert int(d[(d.band == '90-99') & (d.championship != 'WCH2022')].recorded.sum()) == 0
    return d

def csv(path,df):
    df.to_csv(path,index=False,lineterminator='\n')
def composition_fit(raw,out):
    model=json.loads((Path(os.environ['REPRO_OUTPUT_DIR'])/'model/model.json').read_text())
    raw=raw.copy()
    raw['composition_ms']=raw['round'].map(model['rounds'])+raw.event_type.map(model['events'])
    assert raw.composition_ms.notna().all()
    csv(out/'tables/field_composition.csv',raw[['start_id','championship','sex','event','round','event_type','ruling','composition_ms']])
    return raw
