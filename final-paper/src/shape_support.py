"""Shared matching, centering and output helpers for reaction-time evidence."""
from pathlib import Path
import os,sys,json,hashlib
import numpy as np,pandas as pd
from scipy import stats,sparse
from scipy.sparse.linalg import lsmr
BASE=Path(__file__).resolve().parents[1]
ROOT=Path(os.environ['REPRO_OUTPUT_DIR'])/'shape_evidence'
ROOT.mkdir(exist_ok=True)
HASHES={}
def read(path):
 path=Path(path);HASHES[path.name]=hashlib.sha256(path.read_bytes()).hexdigest();return pd.read_csv(path,keep_default_na=False)
def raw_starts():
 d=read(BASE/'data/starts.csv');d['rt_ms']=pd.to_numeric(d.rt,errors='coerce')*1000;return d
def legal_starts(d):return d[d.ruling.eq('valid')&d.rt_ms.between(100,300)].copy()
def save(path,d):
 if not isinstance(d,pd.DataFrame):d=pd.DataFrame(d)
 with Path(path).open('x',encoding='utf-8',newline='') as f:d.to_csv(f,index=False,float_format='%.12g')
def js(path,d):
 with Path(path).open('x',encoding='utf-8') as f:json.dump(d,f,indent=2,default=lambda z:z.item() if hasattr(z,'item') else str(z));f.write('\n')
def table(headers,rows):return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])+'\n'
def fit_slope(x,y):
 xx=x-x.mean();return float(xx@(y-y.mean())/(xx @ xx))
def athlete_fe_residual(d):
 groups=[pd.factorize(d.athlete,sort=True)[0],pd.factorize(d.cell,sort=True)[0]]
 X=sparse.hstack([sparse.csr_matrix((np.ones(len(g)),(np.arange(len(g)),g)),shape=(len(g),g.max()+1)) for g in groups],format='csr')
 sol=lsmr(X,d.rt_ms.to_numpy(),atol=1e-12,btol=1e-12,maxiter=20000);assert sol[1] in [1,2,4,5]
 fitted=X @ sol[0];err=d.rt_ms.to_numpy()-fitted;assert np.max(np.abs(X.T @ err))<1e-5
 return fitted,err
