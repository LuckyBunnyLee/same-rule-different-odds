import os
from pathlib import Path
"""Offline setup for the championship-held-out wind analysis. Exclusive writes; anonymous inputs."""
import sys,os,ast,json,hashlib,importlib.util,csv
from pathlib import Path
import pandas as pd
WORK=Path(sys.argv[1]).resolve()
assert WORK.is_relative_to(Path(os.environ['AF_STAGE_ROOT']))
SOURCE=Path(os.environ['AF_REPO_ROOT'])
def write(path,data):
    with path.open('xb') as f:f.write(data if isinstance(data,bytes) else data.encode('utf-8'))
def dump(path,data):write(path,json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
code=WORK/'src-a';code.mkdir(exist_ok=True)
names=['wind_all.py','wind_pairs.py','wind_variants.py','wind_rules.py','wind_repetition.py','wind_stakes.py','wind_rounding.py','wind_support.py']
for name in names:
    if (code/name).exists(): assert (code/name).read_bytes()==(SOURCE/'src'/name).read_bytes()
    else: write(code/name,(SOURCE/'src'/name).read_bytes())
(WORK/'support-output-a').mkdir(exist_ok=True)
os.environ['REPRO_OUTPUT_DIR']=str(WORK/'support-output-a')
spec=importlib.util.spec_from_file_location('wind_support_a',code/'wind_support.py'); s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
s.BASE=SOURCE
d=s.load_marks();z,conflicts,ambiguous=s.athlete_sample(d)
assert all(d.athlete_id.astype(str).str.fullmatch(r'[A-Za-z0-9_-]+'))
for label,df in [('eligible-starts-a',d),('repeat-starts-a',z)]:
    fields=[c for c in ['mark_id','athlete_id','race_id','comp','year','championship','event','sex','round','round_cell','athlete_champ_event','heat','lane','place','qual','time_s','wind','correction_s','still_air_s'] if c in df]
    with (WORK/(label+'.csv')).open('x',encoding='utf-8',newline='') as f:df[fields].to_csv(f,index=False,float_format='%.15g')
order={'PR':0,'R1':1,'RP':2,'R2':3,'SF':4,'F':5};rows=[]
import itertools
for key,a in z.groupby('athlete_champ_event'):
    a=a.assign(round_order=a['round'].map(order)).sort_values('round_order')
    for (_,i),(_,j) in itertools.combinations(a.iterrows(),2):
        pred=s.corr(i.event,(i.time_s+j.time_s)/2,i.wind)-s.corr(j.event,(i.time_s+j.time_s)/2,j.wind)
        rows.append(dict(pair_id=f'P{len(rows)+1:05d}',athlete_id=i.athlete_id,championship=i.championship,event=i.event,sex=i.sex,mark_i=i.mark_id,mark_j=j.mark_id,race_i=i.race_id,race_j=j.race_id,round_i=i['round'],round_j=j['round'],transition=i.event+'|'+i.sex+'|'+i['round']+'>'+j['round'],time_i_s=i.time_s,time_j_s=j.time_s,wind_i=i.wind,wind_j=j.wind,dw=j.wind-i.wind,published_pred=pred,y=j.time_s-i.time_s))
p=pd.DataFrame(rows)
assert len(p)==2095 and p.athlete_id.nunique()==618 and len(z)==2979
with (WORK/'pairs-a.csv').open('x',encoding='utf-8',newline='') as f:p.to_csv(f,index=False,float_format='%.15g')
coverage=[]
for champ in sorted(p.championship.unique()):
    train=p[p.championship!=champ];test=p[p.championship==champ]
    for transition,a in test.groupby('transition'):
        b=train[train.transition==transition];coverage.append(dict(held_out=champ,transition=transition,test_pairs=len(a),training_pairs=len(b),training_athletes=b.athlete_id.nunique()))
with (WORK/'training-cell-coverage-a.csv').open('x',encoding='utf-8',newline='') as f:pd.DataFrame(coverage).to_csv(f,index=False)
summaries=[]
for label,events in [('100m',['100m']),('110mH',['110mH']),('100mH',['100mH']),('hurdles',['100mH','110mH']),('200m',['200m']),('ALL',s.EVENTS),('STRAIGHT_ONLY',['100m','100mH','110mH'])]:
    a=p[p.event.isin(events)].copy();r,_=s.regress(a,'y',['published_pred'],['transition'])
    adj=a.y-a.groupby('transition').y.transform('mean');big=a.dw.abs()>=1-1e-9
    summaries.append(dict(scope=label,pairs=len(a),athletes=a.athlete_id.nunique(),published_in_sample_slope=r['b'],athlete_se=r['se'],lo=r['lo'],hi=r['hi'],lo4=f"{r['lo']:.4f}",hi4=f"{r['hi']:.4f}",large_wind_pairs=int(big.sum()),faster_favourable=int((adj[big]*a.loc[big,'published_pred'].map(lambda x:1 if x>0 else -1 if x<0 else 0)>0).sum())))
with (WORK/'baseline-pair-metrics-a.csv').open('x',encoding='utf-8',newline='') as f:pd.DataFrame(summaries).to_csv(f,index=False,float_format='%.15g')
replay=Path(os.environ['AF_REPRO_OUTPUT'])/'wind_all'
for name in ['rounds.csv','summary.csv','candidate_membership.csv','changed_place_pairs.csv','analysis_marks.csv']:
    df=pd.read_csv(replay/name,keep_default_na=False)
    assert not any('name' in c.lower() for c in df.columns)
    with (WORK/('source-'+name)).open('x',encoding='utf-8',newline='') as f:df.to_csv(f,index=False)
ref=Path(os.environ['AF_REPRO_OUTPUT'])/'wind_extended'
for rel in ['pairs/direct-estimates.csv','pairs/calibration.csv','pairs/plain-count.csv','pairs/round-adjustments.csv','variants/sensitivity.csv','rules/uncertainty-rollup.csv','rules/record-rollup.csv']:
    df=pd.read_csv(ref/rel,keep_default_na=False)
    with (WORK/('source-'+rel.replace('/','-'))).open('x',encoding='utf-8',newline='') as f:df.to_csv(f,index=False)
inputs=[SOURCE/'src'/n for n in names]+[SOURCE/'data/wind'/n for n in ['marks.csv','race_metadata.csv','figure_final_pairs.csv','scoring.csv']]+[Path(os.environ['AF_REPRO_OUTPUT'])/'wind_all'/n for n in ['rounds.csv','summary.csv','candidate_membership.csv','changed_place_pairs.csv','analysis_marks.csv']]+[ref/rel for rel in ['pairs/direct-estimates.csv','pairs/calibration.csv','pairs/plain-count.csv','pairs/round-adjustments.csv','variants/sensitivity.csv','rules/uncertainty-rollup.csv','rules/record-rollup.csv']]
dump(WORK/'input-hashes-a.json',{str(path):sha(path) for path in inputs})
dump(WORK/'setup-a.json',{'pairs':len(p),'athletes':int(p.athlete_id.nunique()),'repeat_starts':len(z),'eligible_starts':len(d),'ambiguous_ids_excluded':len(ambiguous),'championships':sorted(p.championship.unique()),'missing_training_cells':sum(r['training_pairs']==0 for r in coverage),'minimum_training_pairs':min(r['training_pairs'] for r in coverage),'name_policy':'Only anonymous source IDs, no athlete-name columns. Source files contain anonymous identifiers.','dependency':'wind_support.py is the directly imported loader/FE dependency of the named analysis scripts; copied and run locally. Its BASE points only to the allowed input data.'})
print(json.dumps({'pairs':len(p),'athletes':int(p.athlete_id.nunique()),'repeat_starts':len(z),'missing_training_cells':sum(r['training_pairs']==0 for r in coverage),'minimum_training_pairs':min(r['training_pairs'] for r in coverage),'ambiguous_ids_excluded':len(ambiguous)}))
print(pd.DataFrame(summaries).to_string(index=False))
case=d[(d.comp=='WCH')&(d.year==2019)&(d.event=='110mH')&(d['round']=='SF')&(~d.qual.eq('Q'))].sort_values(['time_s','mark_id'])
print('Untied mismatch numeric diagnostic (no identifiers or names):')
print(case[['time_s','qual','heat','place','wind']].head(10).to_string(index=False))
