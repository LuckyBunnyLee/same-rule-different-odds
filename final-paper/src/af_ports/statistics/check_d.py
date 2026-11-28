import os
from pathlib import Path
from _inputs import *
SEED=2026112704
d=load_starts();d=d[d.year.ge(2010)].copy()
d['near']=d.ruling.eq('FS')&d.rt_ms.ge(90)&d.rt_ms.lt(100)
d['missing']=d.ruling.eq('FS')&~np.isfinite(d.rt_ms)
assert d.championship.nunique()==12 and d.near.sum()==4 and d.missing.sum()==8
fp=output('split_evidence/field_probabilities.csv')
d=d.merge(fp,on=['start_id','championship'],validate='one_to_one')
assert len(d)==len(fp)
counts=d.groupby('championship').size()
p=counts/counts.sum()
rows=[dict(row_id='D_settings',kind='metadata',seed=SEED,championships=len(counts),total_starts=len(d),recorded_readings=int((d.ruling.eq('FS')&d.rt_ms.notna()).sum()),missing_readings=int(d.missing.sum()),near_limit_recorded=int(d.near.sum())),
dict(row_id='D_printed',kind='printed',any_championship_reciprocal=1100,joint_probability_ratio=15000)]
for c,g in d.groupby('championship'):
    rows.append(dict(row_id='D_champ_'+c,kind='championship',championship=c,starts=len(g),recorded_near=int(g.near.sum()),missing_false_start_readings=int(g.missing.sum()),worst_case_near=int(g.near.sum()+g.missing.sum()),fitted_expectation=float(g.fitted_offsets.sum()),null_expectation=float(g.no_championship_offsets.sum())))
for scenario in ['recorded','all_missing_near']:
    k=d.groupby('championship').near.sum().astype(int)
    if scenario=='all_missing_near':k+=d.groupby('championship').missing.sum().astype(int)
    n=int(k.sum());N=int(counts.sum())
    equal=max_occupancy_tail(p.to_numpy(),n,4)
    finite=max_occupancy_tail(None,n,4,counts.to_numpy())
    logs={};pblogs={}
    for model in ['fitted_offsets','no_championship_offsets']:
        logp=0.;logpb=0.
        for c,g in d.groupby('championship'):
            q=g[model].to_numpy(float);kk=int(k[c]);lam=q.sum()
            logp+=stats.poisson.logpmf(kk,lam)
            mass=poisson_binom_prefix(q,kk)[kk]
            logpb+=np.log(mass)
        logs[model]=logp;pblogs[model]=logpb
        rows.append(dict(row_id='D_'+scenario+'_'+model,kind='probability',variant=scenario,model=model,near_calls=n,poisson_joint=np.exp(logp),poisson_binomial_joint=np.exp(logpb),log_poisson_joint=logp,log_poisson_binomial_joint=logpb))
    rows.append(dict(row_id='D_'+scenario,kind='summary',variant=scenario,near_calls=n,any_championship_at_least4_multinomial=equal,any_championship_at_least4_without_replacement=finite,poisson_joint_ratio=np.exp(logs['fitted_offsets']-logs['no_championship_offsets']),poisson_binomial_joint_ratio=np.exp(pblogs['fitted_offsets']-pblogs['no_championship_offsets'])))
save_check('d',rows,'Missing false-start readings were tabulated by championship; recorded and all-missing-near worst-case allocations were evaluated.')
