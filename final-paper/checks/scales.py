"""Separate CSV arithmetic and independent SciPy CDF checks for scale statements."""
from pathlib import Path
import os,csv,json,math
from scipy.stats import exponnorm
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def read(p):
    with p.open(encoding='utf-8') as f:return list(csv.DictReader(f))
counts=json.loads((OUT/'scales/summary.json').read_text());raw=read(ROOT/'data/starts.csv')
legal=[r for r in raw if r['ruling']=='valid' and r['rt'] and .1<=float(r['rt'])<=.3]
import statistics
a=[1000*float(r['rt']) for r in legal if r['championship']=='WCH2022'];b=[1000*float(r['rt']) for r in legal if r['championship']=='WCH2025']
assert statistics.median(a)==136 and sum(x>136 for x in b)==491 and len(b)==513
off=read(OUT/'model/offsets.csv');assert sum(abs(float(r['offset_ms']))>5 for r in off)==counts['beyond5']==10
limits=read(OUT/'scales/sex_limits.csv');assert sum(float(r['gap_ms'])>=12 for r in limits)==counts['women_gap_at_least12']==2 and sum(float(r['gap_ms'])<0 for r in limits)==counts['women_gap_reversed']==7
fits=json.loads((OUT/'scales/point_fits.json').read_text());residual=[]
for r in fits:
    p=r['params'];q=r['limit_ms']/1000;residual.append(abs(exponnorm.cdf(q,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma'])-.001))
assert max(residual)<1e-8
model=json.loads((OUT/'model/model.json').read_text());fixed=model['fixed_variance_ms2'];total=math.fsum(model['var_comp'].values())+model['sigma2']+fixed
assert abs(100*fixed/total-counts['fixed_share_pct'])<1e-10 and abs(100*model['var_comp']['comp_year']/total-counts['championship_share_pct'])<1e-10
result=dict(passed=True,legal_start_rank_checked=True,point_quantiles_checked=len(fits),maximum_cdf_residual=max(residual),variance_denominator_includes_fixed_effects=True,point_gap_counts_checked=True)
(OUT/'scales/independent_validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
