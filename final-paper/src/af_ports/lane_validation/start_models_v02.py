import os
from pathlib import Path
"""Start-level models, executed only after authorization of the two raw files."""
from common_v01 import *
from geometry_v01 import delay,source_fit

def load_starts():
    grant=ROOT/'authorization-v01.json'
    assert grant.exists(),'Awaiting authorization of the two unlisted input paths.'
    allowed=json.loads(grant.read_text(encoding='utf-8'))['read_paths']
    required=[str(UP/'data/derived/rt_athletes.csv'),str(UP/'data/derived/races.csv')]
    assert sorted(allowed)==sorted(required)
    ALLOWED_FILES.update(Path(p).resolve()for p in allowed)
    d=read(UP/'data/derived/rt_athletes.csv')
    metadata=read(UP/'data/derived/races.csv')
    hist=read(UP/'data/lanes/historical.csv')
    fields=['race_id','comp','year','event','sex','round','heat','lane','rt_s','result','status','athlete_id']
    d=pd.concat([d[fields],hist[fields]],ignore_index=True)
    d['rt_ms']=pd.to_numeric(d.rt_s,errors='coerce')*1000
    d['lane']=pd.to_numeric(d.lane,errors='coerce')
    d['line']=d.event.map({'100m':'100m_line','100mH':'100m_line','110mH':'110mH_line','200m':'200m_stagger','60m':'60m_line','60mH':'60m_line'})
    d['champ']=d.comp+d.year.astype(str)
    d=d[d.rt_ms.between(100,300)&~d.status.isin(['FS','DNS'])&d.result.ne('DNS')&d.lane.notna()&d.line.notna()].copy()
    d=d.merge(metadata[['race_id','date','sched_start_local']],on='race_id',how='left',validate='many_to_one')
    d['finish_ms']=pd.to_numeric(d.result,errors='coerce')*1000
    t=d[d.champ.eq('WCH2025')&d.line.eq('100m_line')].copy()
    assert len(t)==279 and t.race_id.nunique()==35
    assert not t.athlete_id.isna().any()
    return d,t

def fe_fit(d,covariates=['lane'],athlete_fe=False,outcome='rt_ms'):
    d=d.dropna(subset=[outcome,'race_id','athlete_id']+covariates).reset_index(drop=True)
    fac=[pd.get_dummies(d.race_id,dtype=float).to_numpy()]
    if athlete_fe:fac.append(pd.get_dummies(d.athlete_id,dtype=float).to_numpy())
    F=np.column_stack(fac);rankF=np.linalg.matrix_rank(F)
    z=d[[outcome]+covariates].to_numpy(float,copy=True)
    z-=F@np.linalg.lstsq(F,z,rcond=1e-9)[0]
    y=z[:,0];x=z[:,1:];rank=np.linalg.matrix_rank(x,tol=1e-8)
    assert rank==len(covariates),'A control is absorbed or unidentifiable.'
    inv=np.linalg.inv(x.T@x);beta=inv@x.T@y;e=y-x@beta
    n=len(d);K=rankF+rank
    def variance(keys):
        g=codes(keys);G=len(set(g));scores=np.zeros((G,len(covariates)))
        np.add.at(scores,g,x*e[:,None])
        raw=inv@(scores.T@scores)@inv
        return raw*G/(G-1)*(n-1)/(n-K),G,raw*G/(G-1)
    vr,gr,_=variance(d.race_id);va,ga,va_repository=variance(d.athlete_id)
    vi,gi,_=variance(d.race_id.astype(str)+'|'+d.athlete_id.astype(str))
    vt=vr+va-vi
    result=dict(n=n,races=gr,athletes=ga,parameters=K,residual_df=n-K,b=beta[0],
      athlete_FE=athlete_fe,controls=';'.join(covariates),two_way_covariance_negative=bool(vt[0,0]<0),
      se_athlete_repository_convention=np.sqrt(va_repository[0,0]))
    for label,var,df in [('race',vr,gr-1),('athlete',va,ga-1),('two_way',vt,min(gr,ga)-1)]:
        se=np.sqrt(var[0,0])if var[0,0]>=0 else np.nan;crit=stats.t.ppf(.975,df)
        result.update({f'se_{label}':se,f'lo_{label}':beta[0]-crit*se,f'hi_{label}':beta[0]+crit*se,f'df_{label}':df})
    return result

def bootstrap_slopes(d,B,seed):
    g=codes(d.race_id);x=center(d.lane,g);y=center(d.rt_ms,g)
    sx=np.bincount(g,weights=x*x);sy=np.bincount(g,weights=x*y);G=len(sx)
    ids=np.random.default_rng(seed).integers(0,G,(B,G))
    return sy[ids].sum(1)/sx[ids].sum(1)
