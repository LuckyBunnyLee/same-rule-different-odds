import os
from pathlib import Path
"""Local-only review-analysis I/O and statistical helpers; new files only."""
from pathlib import Path
import os,sys,json,hashlib
ROOT=Path(__file__).resolve().parent
UP=Path(os.environ['AF_REPO_ROOT'])
for key in ['TEMP','TMP','TMPDIR']:os.environ[key]=str(ROOT/'tmp')
os.environ['MPLCONFIGDIR']=str(ROOT/'tmp/matplotlib')
os.environ['PYTHONDONTWRITEBYTECODE']='1'
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[key]='1'
sys.dont_write_bytecode=True
import numpy as np
import pandas as pd
from scipy import stats,optimize
ALLOWED_FILES={UP/'src'/name for name in ['lanes.py','lanes_uncertainty.py','force.py','finishing.py']}
ALLOWED_FILES|={UP/'DATA.md',UP/'data/derived/rt_waveform.csv',UP/'DATA.md'}
ALLOWED_DIRS=[ROOT,UP/'data/lanes']+[Path(os.environ['AF_REPRO_OUTPUT'])/name for name in ['lanes','finishing','line_shifts']]
READS={}
def read(path,csv=True):
    p=Path(path).resolve()
    assert p in ALLOWED_FILES or any(p.is_relative_to(d)for d in ALLOWED_DIRS),str(p)
    raw=p.read_bytes();READS[str(p)]=hashlib.sha256(raw).hexdigest()
    return pd.read_csv(p)if csv else raw.decode('utf-8-sig')
def save(frame,name):
    if not isinstance(frame,pd.DataFrame):frame=pd.DataFrame(frame)
    p=ROOT/name;assert p.resolve().is_relative_to(ROOT)
    with p.open('x',encoding='utf-8',newline='')as f:frame.to_csv(f,index=False,float_format='%.15g',lineterminator='\n')
    return frame
def js(value,name):
    with(ROOT/name).open('x',encoding='utf-8')as f:json.dump(value,f,indent=2)
def text(value,name):
    with(ROOT/name).open('x',encoding='utf-8')as f:f.write(value)
def codes(x):return pd.factorize(x,sort=True)[0]
def center(x,g):
    x=np.asarray(x,float);g=np.asarray(g)
    if x.ndim==2:return np.column_stack([center(x[:,i],g)for i in range(x.shape[1])])
    return x-(np.bincount(g,weights=x)/np.bincount(g))[g]
def slope(d,y='rt_ms',boot=0,seed=2026112801):
    g=codes(d.race_id);x=center(d.lane,g);yy=center(d[y],g)
    den=x@x;b=x@yy/den;e=yy-b*x;G=len(set(g));n=len(d);K=G+1
    score=np.bincount(g,weights=x*e)
    se=np.sqrt(np.sum(score**2)/den**2*G/(G-1)*(n-1)/(n-K))
    crit=stats.t.ppf(.975,G-1)
    r=dict(n=n,races=G,b=b,se_race=se,lo=b-crit*se,hi=b+crit*se,df=G-1)
    if boot:
        sx=np.bincount(g,weights=x*x);sy=np.bincount(g,weights=x*yy)
        ind=np.random.default_rng(seed).integers(0,G,(boot,G))
        draws=sy[ind].sum(1)/sx[ind].sum(1)
        r.update(lo_boot=np.quantile(draws,.025),hi_boot=np.quantile(draws,.975),bootstrap=boot,seed=seed)
        return r,draws
    return r
