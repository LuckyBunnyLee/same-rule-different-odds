import os
from pathlib import Path
"""Shared offline wind analysis; new files only, anonymous identifiers only."""
import os,json,hashlib,importlib.util
from pathlib import Path
import numpy as np,pandas as pd
from scipy import stats
WORK=Path(__file__).resolve().parent
assert WORK.is_relative_to(Path(os.environ['AF_STAGE_ROOT']))
os.environ['REPRO_OUTPUT_DIR']=str(WORK/'support-output-a')
spec=importlib.util.spec_from_file_location('local_wind_support',WORK/'src-a/wind_support.py'); support=importlib.util.module_from_spec(spec);spec.loader.exec_module(support)
EVENTS=['100m','200m','100mH','110mH']
SCOPES={'100m':['100m'],'110mH':['110mH'],'100mH':['100mH'],'hurdles':['100mH','110mH'],'200m':['200m'],'ALL':EVENTS,'STRAIGHT_ONLY':['100m','100mH','110mH']}
FAMILIES=['100m','200m','hurdles']
def family(event):return 'hurdles' if event in ('100mH','110mH') else event
def load(name):return pd.read_csv(WORK/name,keep_default_na=False)
def save(name,rows):
    d=rows.copy() if isinstance(rows,pd.DataFrame) else pd.DataFrame(rows)
    assert not any('name' in str(c).lower() for c in d.columns),'No name columns'
    if 'row_id' not in d:d.insert(0,'row_id',np.arange(1,len(d)+1))
    with (WORK/name).open('x',encoding='utf-8',newline='') as f:d.to_csv(f,index=False,float_format='%.17g')
    return d
def dump(name,value):
    with (WORK/name).open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,allow_nan=False,default=lambda x:x.item() if hasattr(x,'item') else str(x));f.write('\n')
def write(name,text):
    with (WORK/name).open('x',encoding='utf-8') as f:f.write(text)
def coefficient_design(z,events):
    a=z[z.event.isin(events)].copy();groups=a.athlete_champ_event;rounds=pd.get_dummies(a.round_cell,dtype=float)
    y=a.time_s-a.groupby('athlete_champ_event').time_s.transform('mean')
    w=a.wind-a.groupby('athlete_champ_event').wind.transform('mean')
    D=rounds-rounds.groupby(groups).transform('mean')
    return a,np.column_stack((w.to_numpy(),D.to_numpy())),y.to_numpy()
def fit_design(a,X,y,mask):
    xx=X[mask];yy=y[mask];frame=a.loc[mask]
    coef=np.linalg.lstsq(xx,yy,rcond=1e-11)[0];inverse=np.linalg.pinv(xx.T@xx,rcond=1e-12);err=yy-xx@coef
    ids,g=np.unique(frame.athlete_id,return_inverse=True);score=np.zeros((len(ids),X.shape[1]));np.add.at(score,g,xx*err[:,None])
    K=support.fe_rank([frame.athlete_champ_event,frame.round_cell])+1;n=len(frame);G=len(ids)
    cov=inverse@(score.T@score)@inverse*G/(G-1)*(n-1)/(n-K)
    se=float(np.sqrt(max(cov[0,0],0)));crit=stats.t.ppf(.975,G-1)
    return dict(beta=float(coef[0]),se=se,lo=float(coef[0]-crit*se),hi=float(coef[0]+crit*se),training_starts=n,training_athletes=G,parameter_rank=K),inverse,xx,err,frame
def replay_sets(a,k,values):
    ids=a.mark_id.to_numpy();order=np.lexsort((ids,values));point=set(ids[order[:k]]);threshold=values[order[k-1]]
    strict=set(ids[values<threshold-1e-9]);tied=set(ids[np.abs(values-threshold)<=1e-9]);slots=k-len(strict)
    return point,strict,tied,slots
def replay_bounds(a,k,values,old):
    point,strict,tied,slots=replay_sets(a,k,values)
    lo=len(strict-old)+max(0,slots-len(tied&old));hi=len(strict-old)+min(slots,len(tied-old))
    certain_loss=old-(strict|tied);possible_loss=old-strict
    if slots==len(tied):possible_loss=certain_loss
    return dict(changed=len(point-old),low=lo,high=hi,point=point,certain_loss=certain_loss,possible_loss=possible_loss,boundary_tie=slots<len(tied))
