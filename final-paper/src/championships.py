from pathlib import Path
import os,json
import numpy as np
import pandas as pd
import patsy
from scipy import stats
import common as C,systematic as S,lmm as L,rtdist as R

OUT=Path(os.environ['REPRO_OUTPUT_DIR'])/'model'
ROOT=Path(__file__).resolve().parents[1]
def js(name,x):
    (OUT/name).write_text(json.dumps(x,indent=2,default=lambda z:z.tolist() if hasattr(z,'tolist') else z.item())+'\n',encoding='utf-8')
def csv(name,x):x.to_csv(OUT/name,index=False,lineterminator='\n')
def fit_job(z):
    role,label,family,x,lo,hi,start=z
    f=S._fit(x,family,lo,hi,start=start)
    return dict(role=role,label=label,**f.as_dict())
def main():
    OUT.mkdir(parents=True)
    v,_=S.h2_sample(False)
    assert len(v)==6408 and not v.is_fs.any()
    model=L.fit_formula(S.FX_NOCHAMP+' + C(comp_year, Sum)',v,'rt_ms',['race_id','athlete_id2'],method='ML')
    levels=sorted(v.comp_year.unique());ix=[i for i,n in enumerate(model.names) if n.startswith('C(comp_year, Sum)')]
    contrast=np.zeros((len(levels),len(model.names)))
    for i in range(len(levels)):
        if i<len(ix):contrast[i,ix[i]]=1
        else:contrast[i,ix]=-1
    offsets=contrast @ model.beta;cov=contrast @ model.cov_beta @ contrast.T;se=np.sqrt(np.diag(cov))
    off=pd.DataFrame(dict(championship=levels,offset_ms=offsets,se_ms=se,offset=offsets,se=se,lo_ms=offsets-1.95996398454*se,hi_ms=offsets+1.95996398454*se))
    csv('offsets.csv',off)
    X=patsy.dmatrix(model.design_info,v,return_type='dataframe').to_numpy()
    ci=[i for i,n in enumerate(model.names) if n.startswith(('C(round','C(event_type'))]
    v['composition_ms']=X[:,ci]@model.beta[ci];v['offset_ms']=v.comp_year.map(dict(zip(levels,offsets)))
    csv('legal_starts.csv',v[['race_id','comp_year','sex','event','round','event_type','rt_s','rt_ms','composition_ms','offset_ms']])
    reml=L.fit_formula(S.FX_NOCHAMP,v,'rt_ms',['comp_year','race_id','athlete_id2'],method='REML')
    share,sl,sh=L.ratio_ci(reml,['comp_year'],['comp_year','race_id','athlete_id2']);u,ul,uh=L.sd_ci(reml,'comp_year')
    reml_X=patsy.dmatrix(reml.design_info,v,return_type='dataframe').to_numpy()
    fixed_variance_ms2=float(np.var(reml_X @ reml.beta,ddof=1))
    rounds={'R1':0.};events={'flat':0.}
    for n,b in zip(model.names,model.beta):
        if n.startswith('C(round'):rounds[n.split('[T.')[1][:-1]]=float(b)
        if n.startswith('C(event_type'):events[n.split('[T.')[1][:-1]]=float(b)
    js('model.json',dict(fixed_variance_ms2=fixed_variance_ms2,n=len(v),ML_converged=model.converged,REML_converged=reml.converged,offset_range_ms=float(np.ptp(offsets)),variance_share=share,variance_share_ci=[sl,sh],u=u,u_ci=[ul,uh],covariance=cov,rounds=rounds,events=events,var_comp=reml.var_comp,sigma2=reml.sigma2))
    print('Location model and variance components complete.',flush=True)
    d,_,_=S.h1_sample(False);D=S.design_arrays(d)
    hold=S.naive_block(D['W'],d.rt_s.to_numpy(),D,2000,np.random.default_rng(20260928+101),'Ready Time')
    js('hold.json',hold);csv('hold_rows.csv',d[['race_id','comp_year','rt_ms','foreperiod_s']])
    csv('hold_correlations.csv',pd.DataFrame([{'estimator':k,'r':hold[k]['r'],'95% low':hold[k]['boot_lo'],'95% high':hold[k]['boot_hi']} for k in ['pooled','centred']]))
    audio=pd.read_csv(ROOT/'data/derived/foreperiods.csv')
    audio=audio[(audio.attempt_status=='valid')&audio.foreperiod_s.notna()].sort_values(['race_id','attempt']).drop_duplicates('race_id',keep='last')
    audio['comp']=audio.race_id.str.split('-').str[0]
    sdb,sdw=S.reml_between_within_sd(audio.foreperiod_s,audio.comp)
    sd={k:round(float(np.sqrt(reml.var_comp[k])),3) for k in ['comp_year','race_id','athlete_id2']}
    par=dict(hold_mean_s=float(audio.foreperiod_s.mean()),sd_hold_between_s=sdb,sd_hold_within_s=sdw,sd_champ_ms=sd['comp_year'],sd_race_ms=sd['race_id'],sd_athlete_ms=sd['athlete_id2'],sd_residual_ms=round(float(np.sqrt(reml.sigma2)),3))
    rng=np.random.default_rng(20260928+171);sim=[]
    for _,row in pd.read_csv(ROOT/'data/haugen_design.csv').iterrows():
        design=row.to_dict();p={**par,'hold_mean_s':float(design['hold_mean_s']),'sd_hold_between_s':sdb if pd.isna(design['sd_hold_between_s']) else float(design['sd_hold_between_s']),'sd_hold_within_s':sdw if pd.isna(design['sd_hold_within_s']) else float(design['sd_hold_within_s'])}
        rs=S.sim_haugen(design,p,10000,rng);sim.append(dict(subgroup=design['subgroup'],**S.summarize_r(rs)))
    csv('hold_simulation.csv',pd.DataFrame(sim))
    from types import SimpleNamespace
    hn,ht,he={},{},{}
    S.run_h5(SimpleNamespace(fiore_params=ROOT/'data/fiore2025_params.csv',fiore_venue_pdf=None),hn,ht,he)
    js('published_model.json',dict(numbers=hn,extra=he));csv('published_model.csv',ht['h5_fiore'])
    print('Hold analyses and published-model calculation complete.',flush=True)
    jobs=[];families=['exgauss','slognorm','swald']
    for champ,a in v[v.sex=='M'].groupby('comp_year',sort=True,observed=True):
        for family in families:jobs.append(('championship',champ,family,a.rt_s.to_numpy(),.1,.3,None))
    male=None
    for sex,a in v.groupby('sex',sort=True,observed=True):
        shift=(a.offset_ms+a.composition_ms).to_numpy()/1000;x=a.rt_s.to_numpy()-shift;lo=.1-shift;hi=.3-shift
        for family in families:jobs.append(('reference',sex,family,x,lo,hi,None))
        if sex=='M':male=(x,lo,hi,a.race_id.to_numpy())
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=4) as pool:points=list(pool.map(fit_job,jobs))
    js('point_fits.json',points)
    refs={(z['label'],z['family']):z for z in points if z['role']=='reference'}
    js('reference.json',{sex+'_exgauss':refs[(sex,'exgauss')] for sex in ['M','W']})
    limits=pd.DataFrame([dict(championship=z['label'],family=z['family'],barrier_ms=1000*R.quantile(z['family'],z['params'],.001),converged=z['converged']) for z in points if z['role']=='championship'])
    csv('limits.csv',limits);csv('mens_limits.csv',limits[limits.family=='exgauss'])
    x,lo,hi,races=male;groups=[np.flatnonzero(races==r) for r in sorted(set(races))];rng=np.random.default_rng(20260928+13)
    selections=[np.concatenate([groups[k] for k in rng.integers(0,len(groups),len(groups))]) for _ in range(200)]
    jobs=[('bootstrap',i,f,x[ix],lo[ix],hi[ix],refs[('M',f)]['params']) for f in families for i,ix in enumerate(selections)]
    boots=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for i,z in enumerate(pool.map(fit_job,jobs),1):
            boots.append(z)
            if i%100==0:print(f'Reference bootstrap {i}/600',flush=True)
    js('bootstrap.json',boots)
    errors=np.random.default_rng(20260928+701).standard_normal((200,25,len(levels)))*se[None,None,:]
    probs=[];summary=[]
    for family in families:
        p=refs[('M',family)]['params'];current=R.cdf(family,p,(100-offsets)/1000);guard=R.cdf(family,p,(100-1.645*u-offsets)/1000)
        bs=[z for z in boots if z['family']==family]
        cal=np.array([R.cdf(family,z['params'],(100-errors[i])/1000) for i,z in enumerate(bs)]).reshape(-1,len(levels))
        ratio=cal.max(axis=1)/np.median(cal,axis=1)
        for i,c in enumerate(levels):
            for pol,values in [('P0',current),('P1',guard),('P2',np.median(cal,axis=0))]:probs.append(dict(family=family,championship=c,policy=pol,modeled_per_1000=1000*values[i]))
        summary.append(dict(family=family,Eugene_per1000=1000*current[levels.index('WCH2022')],median_per1000=1000*np.median(current),probability_ratio=current.max()/np.median(current),guard_cut=current.max()/guard.max(),calibration_gap=np.median(ratio),bootstrap_converged=sum(z['converged'] for z in bs)))
    csv('probabilities.csv',pd.DataFrame(probs));csv('shape_summary.csv',pd.DataFrame(summary))
    print('Three-family tail and 600 bootstrap fits complete.',flush=True)
if __name__=='__main__':main()
