"""Independent checks of the new arithmetic and selected randomization draws."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D,getcontext
from math import comb
import os,csv,json,itertools
import numpy as np
import pandas as pd
from scipy.stats import ttest_ind
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR']);getcontext().prec=45
def read(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
# Split rows: independent exact fractions, matching final marks without adding RT.
splits=read(ROOT/'data/external/finish_splits_2017.csv');marks={r['mark_id']:r for r in read(ROOT/'data/wind/marks.csv')};speeds=json.loads((OUT/'finishing_speeds/summary.json').read_text())
for r in splits:assert sum(F(r[f'{i}_{i+10}_s'])for i in range(0,100,10))==F(r['report_finish_s'])==F(marks[r['mark_id']]['result'])
for sex in ['M','W']:
    z=[F(r['90_100_s'])for r in splits if r['sex']==sex];v=F(10)*len(z)/sum(z);assert abs(float(v)-speeds[sex]['speed_mps'])<1e-12
# Invert exact integer-combination hypergeometric tails independently of SciPy.
estimates=read(OUT/'capture_recapture/estimates.csv')
for r in estimates:
    overlap=int(r['overlap']);accepted=[]
    for N in range(76-overlap,101):
        denominator=comb(N,36);mass={x:F(comb(40,x)*comb(N-40,36-x),denominator)for x in range(max(0,76-N),37)}
        if sum(p for x,p in mass.items()if x<=overlap)>=F(1,40)and sum(p for x,p in mass.items()if x>=overlap)>=F(1,40):accepted.append(N)
    assert [min(accepted),max(accepted)]==[int(r['ci95_total_low']),int(r['ci95_total_high'])]
    expected=F(40*36,overlap)if r['method']=='Lincoln-Petersen'else F(41*37,overlap+1)-1;assert abs(float(expected)-float(r['estimated_total']))<1e-12
links={r['search_id']for r in read(ROOT/'data/literature/search_overlap_links.csv')};probable={r['id']for r in read(ROOT/'data/literature/search_audit.csv')if r['id']not in links and r['in_original_40']=='likely-match'};assert probable=={r['id']for r in read(OUT/'capture_recapture/probable_flags.csv')}
# All pooled tests must also match the earlier independent legacy implementation.
labels=pd.read_csv(OUT/'research_randomization/labelings.csv');legacy=pd.read_csv(OUT/'literature/placebos/all_random_splits.csv');assert len(labels)==len(legacy)==60000
assert np.max(np.abs(labels.naive_p-legacy.p_welch))<1e-10
raw=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False);raw['ms']=1000*pd.to_numeric(raw.rt,errors='coerce');raw=raw[raw.ruling.eq('valid')&raw.ms.between(100,300)];means=raw.groupby('championship').ms.mean();direct=0
null=np.array([abs(means[a]-means[b])for a in means.index for b in means.index if a!=b])
for design,z in labels.groupby('design',sort=False):
    for r in z.iloc[[0,-1]].itertuples():
        A=r.A.split(';');B=r.B.split(';');p=ttest_ind(raw[raw.championship.isin(A)].ms,raw[raw.championship.isin(B)].ms,equal_var=False).pvalue;assert abs(p-r.naive_p)<1e-10;direct+=1
    if design=='1v1':
        for r in z.itertuples():assert abs(np.mean(null>=abs(means[r.A]-means[r.B])-1e-10)-r.championship_randomization_p)<1e-12
# Decimal certificate envelopes, separate from the primary Fraction implementation.
def adjusted(event,t,w):return t-D('.0449')*w+D('.009459')*t*w-D('.0042')*w*w if event=='100m'else t+D('.090'if event=='200m'else'.093')*w-D('.010')*w*w
def interval(r):
    event=r['event'];low=r['w']-D('.10');high=r['w'];values=[]
    for t in [r['t']-D('.01'),r['t']]:
        a=-D('.0449')+D('.009459')*t if event=='100m'else D('.090'if event=='200m'else'.093');b=D('.0042'if event=='100m'else'.010');vertex=a/(2*b)
        for w in [low,high]+([vertex]if low<=vertex<=high else[]):values.append(adjusted(event,t,w))
    return min(values),max(values)
field={r['mark_id']:dict(r,t=D(r['time_s']),w=D(r['wind']))for r in read(OUT/'wind_all/analysis_marks.csv')};pairs=read(OUT/'wind_rounding/pairs.csv');certain=final=0
for r in pairs:
    a=field[r['incoming_id']];b=field[r['outgoing_id']]
    if a['race_id']!=b['race_id']:upper=interval(a)[1]-interval(b)[0]
    else:
        gap=a['t']-b['t']+D('.01');upper=max(gap*(1+D('.009459')*w)for w in [a['w']-D('.10'),a['w']])if a['event']=='100m'else gap
    assert abs(float(-1000*upper)-float(r['minimum_advantage_ms']))<1e-9;assert(upper<=0)==(r['certain']=='True');certain+=upper<=0;final+=upper<=0 and r['round']=='SF'
summary=json.loads((OUT/'wind_rounding/summary.json').read_text());assert certain==summary['certain_pair_changes']and final==summary['certain_pair_final_changes']
dest=OUT/'updated_checks';dest.mkdir();result=dict(passed=True,split_rows_checked=len(splits),hypergeometric_estimates_checked=len(estimates),provisional_flags_count=len(probable),legacy_pooled_tests_checked=len(labels),direct_start_level_Welch_checks=direct,exact_1v1_randomization_checks=10000,decimal_wind_pair_checks=len(pairs),certain_wind_changes=certain,certain_final_changes=final)
(dest/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
