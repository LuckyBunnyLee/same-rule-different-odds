import os
from pathlib import Path
"""Offline, read-only input reconstruction and shared numerical helpers for review-analysis."""
import os, sys
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[v]='1'
sys.dont_write_bytecode=True
from pathlib import Path
import json, hashlib, csv, io
import numpy as np
import pandas as pd
from scipy import stats
from _repo_lmm import fit_lmm
BASE=Path(os.environ['AF_REPO_ROOT'])
OUT=Path(__file__).resolve().parent
RAW=Path(os.environ['AF_REPO_ROOT'])/'data/keys/fiore_rows.csv'
REPRO=Path(os.environ['AF_REPRO_OUTPUT'])
PAPER=Path(os.environ['AF_REPO_ROOT'])/'data/paper_numbers.csv'
def read(rel): return pd.read_csv(BASE/rel,keep_default_na=False)
def output(rel): return pd.read_csv(REPRO/rel,keep_default_na=False)
def load_starts():
    d=read('data/starts.csv')
    d['rt_ms']=1000*pd.to_numeric(d.rt,errors='coerce')
    d['year']=d.championship.str[-4:].astype(int)
    assert d.start_id.is_unique
    return d

def legal(d): return d[d.ruling.eq('valid') & d.rt_ms.between(100,300)].copy()
def offsets(): return output('model/offsets.csv').set_index('championship').offset_ms
def fit_offsets(d):
    d=d.reset_index(drop=True).copy()
    champs=sorted(d.championship.unique())
    X=[np.ones(len(d)),d.sex.eq('W').to_numpy(float)]
    names=['Intercept','sex_W']
    for col,ref in [('round','R1'),('event_type','flat')]:
        for level in sorted(set(d[col])-{ref}):
            X.append(d[col].eq(level).to_numpy(float));names.append(col+'_'+level)
    last=d.championship.eq(champs[-1]).to_numpy(float)
    ix=[]
    for c in champs[:-1]:
        ix.append(len(names));names.append('champ_'+c)
        X.append(d.championship.eq(c).to_numpy(float)-last)
    X=np.column_stack(X)
    assert np.linalg.matrix_rank(X)==X.shape[1]
    a=np.where(d.athlete.ne(''),d.athlete.astype(str)+'|'+d.sex,'anon_'+d.start_id.astype(str))
    fit=fit_lmm(d.rt_ms.to_numpy(),X,names,dict(race=d.race_id.to_numpy(),athlete=a),method='ML')
    L=np.zeros((len(champs),len(names)))
    for j in range(len(champs)-1):L[j,ix[j]]=1
    L[-1,ix]=-1
    off=pd.Series(L@fit.beta,index=champs)
    se=pd.Series(np.sqrt(np.diag(L@fit.cov_beta@L.T)),index=champs)
    return off,se,fit
def pair_inputs(d):
    calls=d[((d.ruling.eq('valid')&d.rt_ms.ge(100))|(d.ruling.eq('FS')&d.rt_ms.lt(100)))&np.isfinite(d.rt_ms)&d.athlete.ne('')].copy()
    tab=output('athletes/pairs/pair_summary_sorted_b.csv')
    sets=[]
    keys=['athlete','sex','event','round']
    for r in tab.itertuples():
        a=calls[calls.championship.eq(r.champ_fast)]
        b=calls[calls.championship.eq(r.champ_slow)]
        m=a[keys+['rt_ms']].merge(b[keys+['rt_ms']],on=keys,suffixes=('_a','_b'))
        med=(m.rt_ms_b-m.rt_ms_a).groupby(m.athlete).median()
        assert len(med)==r.n_athletes
        assert abs(med.median()-r.median_gap_ms)<1e-9
        sets.append(set(m.athlete))
    return tab,sets
def slope_r(x,y,w=None):
    x=np.asarray(x,float);y=np.asarray(y,float)
    w=np.ones(len(x)) if w is None else np.asarray(w,float)
    if w.sum()==0:return np.nan,np.nan
    xc=x-np.average(x,weights=w);yc=y-np.average(y,weights=w)
    xx=np.sum(w*xc*xc);yy=np.sum(w*yc*yc);xy=np.sum(w*xc*yc)
    return (xy/xx if xx>1e-14 else np.nan,xy/np.sqrt(xx*yy) if xx*yy>1e-14 else np.nan)
def save_check(letter,rows,summary):
    """Exclusive creation; subsequent progress snapshots have new names."""
    for i,r in enumerate(rows,1):
        r['row_id']=r.get('row_id',letter.upper()+str(i).zfill(4))
    frame=pd.DataFrame(rows)
    cols=['row_id']+[c for c in frame.columns if c!='row_id']
    with (OUT/('check_'+letter+'.csv')).open('x',encoding='utf-8',newline='') as f:
        frame[cols].to_csv(f,index=False,float_format='%.15g',lineterminator='\n')
    suffix='' if letter=='a' else '-'+letter
    with (OUT/('PROGRESS'+suffix+'.md')).open('x',encoding='utf-8') as f:
        f.write('# Progress through check '+letter.upper()+'\n\n'+summary+'\n\n')
        f.write('Completed checks: '+', '.join(chr(c).upper() for c in range(ord('a'),ord(letter)+1))+'.\n')
        f.write('Output: check_'+letter+'.csv. The matching script is check_'+letter+'.py.\n')
        f.write('This is a new snapshot; prior progress files remain untouched.\n')
    print('Completed',letter.upper(),'; rows',len(frame),';',summary,flush=True)
def poisson_binom_prefix(p,k):
    q=np.zeros(k+1);q[0]=1.
    for x in p:
        q[1:]=q[1:]*(1-x)+q[:-1]*x
        q[0]*=1-x
    return q
def max_occupancy_tail(p,n,cap=4,finite_counts=None):
    import math
    if finite_counts is None:
        poly=np.array([1.])
        for x in p:
            poly=np.convolve(poly,np.array([x**k/math.factorial(k) for k in range(cap)]))[:n+1]
        return float(1-math.factorial(n)*poly[n]) if len(poly)>n else 1.
    from math import comb
    poly=[1]
    for N in finite_counts:
        term=[comb(int(N),k) for k in range(cap)]
        nxt=[0]*min(n+1,len(poly)+cap-1)
        for i,v in enumerate(poly):
            for k,z in enumerate(term):
                if i+k<=n:nxt[i+k]+=v*z
        poly=nxt
    return float(1-poly[n]/comb(int(np.sum(finite_counts)),n)) if len(poly)>n else 1.
