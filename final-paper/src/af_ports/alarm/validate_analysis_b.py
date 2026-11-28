import os
from pathlib import Path
from pathlib import Path
import os,sys,json,hashlib,importlib.util
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['MPLCONFIGDIR']=str(ROOT/'tmp');os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
OUT=ROOT/sys.argv[1];os.environ['ALARM_OUTPUT_DIR']=str(OUT);os.environ['REPRO_OUTPUT_DIR']=str(OUT)
import runtime_guard
from alarm_engine_b import *
cfg,lines,_=read_design();settings=pd.read_csv(ROOT/'settings.csv');shifts=np.array(cfg['shifts_ms']);line=pd.read_csv(OUT/'line-results-c.csv');champ=pd.read_csv(OUT/'championship-results-c.csv');maximum=0.;comparisons=0;counts_checked=0
for scheme in cfg['schemes']:
 for c in cfg['championships']:
    union=np.zeros((cfg['replications'],len(settings)),bool)
    for item in [x for x in lines if x['championship']==c]:
        folder='prefixes-c' if scheme=='pooled_whole_race' else 'prefixes';f=np.load(OUT/folder/(scheme+'-'+item['line_id']+'.npz'));prefix=f['prefix'];first=f['first'];union|=first[:,:,0]>=0
        # Independently scan stored prefix values for deterministic alarm decisions.
        for b in range(8):
         for s,row in settings.iterrows():
          ci=0 if row.confidence==.95 else 1
          for d,shift in enumerate(shifts):
            expected=-1
            for r,n in enumerate(item['cumulative']):
                m=prefix[b,r,0]+shift;lo=prefix[b,r,1+2*ci]+shift;hi=prefix[b,r,2+2*ci]+shift
                if n>=row.N and abs(m)>row['T'] and (lo>0 or hi<0):expected=r;break
            assert first[b,s,d]==expected;comparisons+=1
    for s,row in settings.iterrows():
        given=champ[champ.scheme.eq(scheme)&champ.championship.eq(c)&champ.setting.eq(row.setting)&champ.shift_ms.eq(0)].alarm_count.iloc[0]
        assert int(union[:,s].sum())==given;counts_checked+=1
assert len(line)==len(lines)*len(cfg['schemes'])*len(settings)*len(shifts)
assert (line.alarm_count>=line.day1_count).all() and line.alarm_p.between(0,1).all() and line.day1_p.between(0,1).all()

# Consequence identities against the repository's own scoring function.
repo=Path(os.environ['AF_REPO_ROOT']);sys.path.insert(0,str(repo/'src'))
spec=importlib.util.spec_from_file_location('repository_prospective',repo/'src/prospective.py');P=importlib.util.module_from_spec(spec);spec.loader.exec_module(P)
ref=load_json(Path(os.environ['AF_REPRO_OUTPUT'])/'model/reference.json');comp=pd.read_csv(Path(os.environ['AF_REPRO_OUTPUT'])/'impact/tables/field_composition.csv').head(8)
rng=np.random.default_rng(2026112802);B=100;offset=np.zeros((B,1));cut=rng.integers(75,126,size=(B,len(comp))).astype(float);lo=cut-rng.uniform(0,12,size=cut.shape);hi=cut+rng.uniform(0,12,size=cut.shape);active=np.ones_like(cut,bool)
result=P.score_from_limits(comp,ref,offset,cut,lo,hi,active);wrong=np.zeros(B);wrong_fallback=np.zeros(B);reviews=np.zeros(B)
for sex in ['M','W']:
    mask=comp.sex.eq(sex).to_numpy();shift=comp.loc[mask,'composition_ms'].to_numpy();a=P.cdf(ref,sex,lo[:,mask]-shift);b=P.cdf(ref,sex,hi[:,mask]-shift);fallback=P.cdf(ref,sex,np.minimum(100,hi[:,mask])-shift)
    wrong+=a.sum(axis=1);reviews+=(b-a).sum(axis=1);wrong_fallback+=(a+np.clip(fallback-a,0,b-a)).sum(axis=1)
error=max(float(abs(wrong-result['wrong']).max()),float(abs(wrong_fallback-result['wrong_current_fallback']).max()),float(abs(reviews-result['review']).max()));assert error<1e-12

pinchecks=[]
for pin in load_json(ROOT/'INPUTS.json'):
    p=Path(pin['path']);assert hashlib.sha256(p.read_bytes()).hexdigest()==pin['sha256'];pinchecks.append(dict(row_id=pin['row_id'],unchanged=True,path=pin['path']))
save_csv(OUT/'input-preservation.csv',pinchecks)
access=[load_json(p) for p in OUT.glob('access-*.json')]
assert all(v['network_attempts']==0 and v['blocked_outside_writes']==0 and v['blocked_deletes']==0 for v in access)
save_json(OUT/'validation.json',dict(row_id='VALIDATION001',passed=True,kernel_check=load_json(OUT/'kernel-check.json'),independent_alarm_decisions_checked=comparisons,joint_null_championship_counts_checked=counts_checked,repository_cost_formula_max_error=error,record_validation=load_json(OUT/'record-validation.json'),input_files_unchanged=len(pinchecks),network_attempts=0,outside_write_attempts=0,deletion_attempts=0,source_repository_unchanged='All pinned input hashes match; writes are restricted to fresh files inside the reproduction repository.',cost_validation_seed=2026112802))
with (ROOT/('PROGRESS-'+Path(__file__).stem+'.md')).open('x',encoding='utf-8') as f:f.write('\nIndependent checks pass: kernel/direct-sort agreement, a separate scan of sampled alarm decisions, every joint null championship count, repository consequence-formula agreement, original record controls and unchanged input hashes. No network, outside-folder write or deletion attempts.\n')
print('Validation PASS;',comparisons,'alarm decisions;',counts_checked,'joint counts; cost error',error)
