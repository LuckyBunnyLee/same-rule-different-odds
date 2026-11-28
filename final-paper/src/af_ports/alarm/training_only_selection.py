import os
from pathlib import Path
from pathlib import Path
import os,sys,importlib.util,csv,json,hashlib,time
import numpy as np,pandas as pd
from scipy import stats,special
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['PYTHONDONTWRITEBYTECODE']='1';os.environ['NUMBA_NUM_THREADS']='8';sys.dont_write_bytecode=True
OUT=ROOT/sys.argv[1];os.environ['ALARM_OUTPUT_DIR']=str(OUT)
import runtime_guard
from alarm_engine_b import *
cfg=load_json(ROOT/'CONFIG-c.json');source=Path(os.environ['AF_REPO_ROOT']);training_path=Path(os.environ['AF_REPRO_OUTPUT'])/'start_selection/selection-input-f.csv'
spec=importlib.util.spec_from_file_location('strict_training_rule',source/'src/day_rule.py');D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)
raw=list(csv.DictReader(training_path.open(encoding='utf-8-sig')));prepared,hist=D.prepare(raw,cfg['training']);clock=D.read_schedule();settings=pd.read_csv(ROOT/'settings.csv');lines=[]
for c in cfg['training']:
 for line in sorted({r['line'] for r in prepared[c]}):
    grouped={}
    for r in prepared[c]:
        if r['line']==line:grouped.setdefault(r['race_id'],[]).append(r)
    races=[]
    for rid,rs in sorted(grouped.items(),key=lambda v:clock[v[0]]):races.append(dict(diffs=np.array([r['difference_ms'] for r in rs if r['difference_ms'] is not None],float),all_starts=len(rs),race_id=rid,date=rs[0]['date']))
    values=np.concatenate([r['diffs'] for r in races]);counts=np.array([len(r['diffs']) for r in races],np.int64)
    lines.append(dict(index=len(lines),championship=c,line=line,races=races,values=values,center=float(np.median(values)),counts=counts,cumulative=counts.cumsum()))
pool_levels,blocks=pooled_blocks(lines);nullrows=[]
for scheme_index,scheme in enumerate(cfg['schemes']):
 for c in cfg['training']:
    union=np.zeros((cfg['replications'],len(settings)),bool)
    for item in [x for x in lines if x['championship']==c]:
        rng=np.random.Generator(np.random.PCG64DXSM(np.random.SeedSequence([cfg['seed'],100+scheme_index,item['index']])));n=len(item['values']);B=cfg['replications']
        if scheme_index==0:
            v=item['values']-item['center'];levels=np.unique(v);lookup=np.searchsorted(levels,v).astype(np.int32);codes=lookup[rng.permuted(np.broadcast_to(np.arange(n,dtype=np.int32),(B,n)),axis=1)]
        else:
            levels=pool_levels;codes=np.empty((B,n),np.int32);pos=0
            for k in item['counts']:
                if k:
                    pool=blocks[int(k)];codes[:,pos:pos+k]=pool[rng.integers(0,len(pool),size=B)];pos+=k
        prefix=prefix_statistics(codes,levels,item['cumulative'],rank_table(item['cumulative']));first=first_alarms(prefix,item['cumulative'],settings.N.to_numpy(np.int64),settings['T'].to_numpy(float),(settings.confidence.to_numpy()>.97).astype(np.int64),np.array([0.]));union|=first[:,:,0]>=0
    for s,row in settings.iterrows():
        k=int(union[:,s].sum());upper=float(special.betaincinv(k+1,cfg['replications']-k,1-.05/(len(settings)*len(cfg['schemes'])*len(cfg['training'])))) if k<cfg['replications'] else 1.
        nullrows.append(dict(scheme=scheme,championship=c,setting=row.setting,N=int(row.N),T=int(row['T']),confidence=float(row.confidence),alarm_count=k,replications=cfg['replications'],any_alarm_p=k/cfg['replications'],simultaneous_upper=upper,simultaneous_upper_4dp=f'{upper:.4f}'))
null=save_csv(OUT/'strict-training-null-calibration.csv',nullrows);record=[]
for row in settings.to_dict('records'):
    alpha=.025 if row['confidence']==.95 else .005
    def rank(n,a=alpha):
        if n<6:return None
        k=int(stats.binom.ppf(a,n,.5));return (k-1,n-k) if k>0 else None
    D.interval_ranks=rank;t,a=D.replay(prepared,cfg['training'],int(row['N']),int(row['T']));m=D.metrics(t)[0];near=[r for r in t if r['championship']=='WCH2022' and r['ruling']=='FS' and 90<=r['reading_ms']<100]
    record.append(dict(setting=row['setting'],N=row['N'],T=row['T'],confidence=row['confidence'],new_legal_flags=m['new_legal_flags'],eugene_cleared=sum(r['outcome']=='no timing flag' for r in near),reviews=m['reviews'],null_upper=float(null[null.setting.eq(row['setting'])].simultaneous_upper.max())))
training=save_csv(OUT/'strict-training-selection-input.csv',record);locks=[]
for family,conf in [('extended_all',None),('extended_95',.95),('extended_99',.99),('paper_grid',.95)]:
    pool=training[training.null_upper.le(.05)&training.new_legal_flags.eq(0)]
    if conf is not None:pool=pool[pool.confidence.eq(conf)]
    if family=='paper_grid':pool=pool[pool.N.isin([15,25,40])&pool['T'].isin([5,10,15])]
    assert len(pool)>0
    selected=pool.sort_values(['eugene_cleared','T','N','confidence'],ascending=False).iloc[0]
    locks.append(dict(family=family,setting=selected.setting,N=int(selected.N),T=int(selected['T']),confidence=float(selected.confidence),training_eugene_cleared=int(selected.eugene_cleared),training_new_legal_flags=int(selected.new_legal_flags),training_null_upper=float(selected.null_upper),eligible_settings=len(pool)))
lock=save_csv(OUT/'strict-training-selection-lock.csv',locks)
save_json(OUT/'strict-training-protocol.json',dict(row_id='TRAINPROTOCOL001',passed=True,training_source_sha256=hashlib.sha256(training_path.read_bytes()).hexdigest(),training_championships=cfg['training'],source_files_read=['selection-input-f.csv','data/derived/races.csv (schedule metadata)','CONFIG-c.json','settings.csv','copied day_rule.py'],held_out_outcomes_read=False,pooled_null_source='Only the four training championships; each training line centered at its own final median, whole source races matched by returning-start count.',selection='Training-only simultaneous null cap; no legal flags; most Eugene clearances; largest T; largest N; higher confidence for an otherwise exact tie.',seed=cfg['seed'],seed_components='[seed,100+scheme_index,training_line_index]',replications_per_training_line_scheme=cfg['replications'],lock_sha256=hashlib.sha256((OUT/'strict-training-selection-lock.csv').read_bytes()).hexdigest(),lock_written_time_ns=time.time_ns()))
print(lock.to_string(index=False));print('Training-only selection locked; no later outcomes read.',flush=True)
