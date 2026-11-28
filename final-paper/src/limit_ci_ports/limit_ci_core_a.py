from pathlib import Path
import os,sys,json,hashlib,time,datetime,warnings
ROOT=Path(os.environ['LIMIT_BOOTSTRAP_OUTPUT'])
for k in ['TEMP','TMP','TMPDIR','MPLCONFIGDIR']:os.environ[k]=str(ROOT/'tmp')
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
import numpy as np,pandas as pd
BASE=Path(os.environ['LIMIT_REPO_ROOT'])
MODEL=Path(os.environ['REPRO_OUTPUT_DIR'])/'model'
INPUTS={}
def read(p):
 p=Path(p).resolve();assert BASE.resolve() in p.parents or ROOT in p.parents,p
 INPUTS[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return pd.read_csv(p,keep_default_na=False)
def save(name,d):
 if not isinstance(d,pd.DataFrame):d=pd.DataFrame(d)
 with (ROOT/name).open('x',encoding='utf-8',newline='') as f:d.to_csv(f,index=False,float_format='%.15g')
def js(name,obj):
 with (ROOT/name).open('x',encoding='utf-8') as f:json.dump(obj,f,indent=2,default=lambda x:x.item() if hasattr(x,'item') else str(x));f.write('\n')
def log(s):print(datetime.datetime.now(datetime.timezone.utc).isoformat()+' '+s,flush=True)
def get_sample():
 raw=read(BASE/'data/starts.csv');legal=read(MODEL/'legal_starts.csv');raw['rt_s']=pd.to_numeric(raw.rt,errors='coerce');selected=raw[raw.ruling.eq('valid')&raw.rt_s.between(.1,.3)].copy()
 assert len(selected)==len(legal)==6408
 # Verify the exact row order against the fitted sample before attaching clusters.
 for left,right in [('race_id','race_id'),('championship','comp_year'),('sex','sex'),('event','event'),('round','round')]:assert np.array_equal(selected[left].to_numpy(),legal[right].to_numpy()),(left,right)
 assert np.array_equal(selected.rt_s.to_numpy(),legal.rt_s.to_numpy())
 selected['cluster']=selected.athlete.astype(str)
 missing=selected.cluster.eq('');selected.loc[missing,'cluster']='missing_'+selected.loc[missing,'start_id']
 selected['rt_s']=legal.rt_s.to_numpy()
 return selected[selected.sex.eq('M')].copy(),int(missing.sum())
def fit(x):
 import rtdist_verified as R
 with warnings.catch_warnings():
  warnings.simplefilter('ignore')
  with np.errstate(all='ignore'):return R.fit_family(x,'exgauss',.1,.3,start=None)
