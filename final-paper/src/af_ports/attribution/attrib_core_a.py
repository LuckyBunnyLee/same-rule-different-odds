import os
from pathlib import Path
from pathlib import Path
import os,sys
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR','MPLCONFIGDIR']:os.environ[k]=str(ROOT/'tmp')
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[k]='1'
os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
import json,hashlib,datetime
import numpy as np,pandas as pd
from scipy import stats
BASE=Path(os.environ['AF_REPO_ROOT'])
VER=Path(os.environ['AF_REPRO_OUTPUT'])
HIST=Path(os.environ['AF_REPO_ROOT'])/'data/keys/fiore_rows.csv'
PAPER=Path(os.environ['AF_REPO_ROOT'])/'data/paper_numbers.csv'
HASHES={}
def track(p):
 p=Path(p).resolve();assert BASE.resolve() in p.parents or p==HIST.resolve() or p==PAPER.resolve() or ROOT in p.parents or Path(os.environ['AF_REPRO_OUTPUT']).resolve() in p.parents,p
 HASHES[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return p
def read(p):return pd.read_csv(track(p),keep_default_na=False)
def loadjs(p):return json.loads(track(p).read_text(encoding='utf-8'))
def save(name,d):
 p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
 if not isinstance(d,pd.DataFrame):d=pd.DataFrame(d)
 with p.open('x',encoding='utf-8',newline='') as f:d.to_csv(f,index=False,float_format='%.15g')
def js(name,obj):
 p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:json.dump(obj,f,indent=2,default=lambda x:x.item() if hasattr(x,'item') else str(x));f.write('\n')
def progress(stage,message):
 with (ROOT/('PROGRESS-'+stage+'.md')).open('x',encoding='utf-8') as f:f.write(message+'\n')
 js('INPUTS-'+stage+'.json',HASHES)
 print(stage+': '+message,flush=True)

def sources():
 sys.path.insert(0,str(BASE/'src'));os.environ['REPRO_OUTPUT_DIR']=str(VER)
 for name in ['policy_integrals.py','prospective.py','replay_clock.py','impact.py','common_nine.py']:track(BASE/'src'/name)
 import policy_integrals as B,prospective as P
 return B,P
def load_field():
 raw=read(BASE/'data/starts.csv');comp=read(VER/'impact/tables/field_composition.csv');raw=raw.merge(comp[['start_id','composition_ms']],on='start_id',validate='one_to_one');raw['rt_ms']=pd.to_numeric(raw.rt,errors='coerce')*1000;return raw
def table(headers,rows):return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])+'\n'
