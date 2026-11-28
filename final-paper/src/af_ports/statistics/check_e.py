import os
from pathlib import Path
from _inputs import *
from math import comb
SEED=2026112705;B=200000
d=load_starts();d=d[d.year.ge(2010)].copy()
cnt=d.groupby('championship').size();N=int(cnt.sum());e=int(cnt['WCH2022']);p=cnt.to_numpy()/N
any_multi=float(np.sum(p**4));named_multi=(e/N)**4
any_finite=sum(comb(int(x),4) for x in cnt)/comb(N,4)
named_finite=comb(e,4)/comb(N,4)
rng=np.random.default_rng(SEED)
sim=rng.multivariate_hypergeometric(cnt.to_numpy(),4,size=B)
mx=sim.max(axis=1);hits=int((mx>=4).sum())
lo=stats.beta.ppf(.025,hits,B-hits+1) if hits else 0.
hi=stats.beta.ppf(.975,hits+1,B-hits) if hits<B else 1.
rows=[dict(row_id='E_settings',kind='metadata',seed=SEED,draws=B,championships=len(cnt),total_starts=N,Eugene_starts=e,near_calls=4),
dict(row_id='E_printed',kind='printed',any_championship_reciprocal=1100,joint_ratio=15000,expected_Eugene=5.1,expected_other11=1.8),
dict(row_id='E_equal_risk',kind='summary',any_multinomial=any_multi,named_Eugene_multinomial=named_multi,any_without_replacement=any_finite,named_Eugene_without_replacement=named_finite,reciprocal_any_multinomial=1/any_multi,reciprocal_named_multinomial=1/named_multi,reciprocal_any_without_replacement=1/any_finite,reciprocal_named_without_replacement=1/named_finite),
dict(row_id='E_permutation',kind='summary',p_value=(hits+1)/(B+1),uncorrected_frequency=hits/B,low=lo,high=hi,exceedances=hits,draws=B)]
for k in range(1,5):rows.append(dict(row_id='E_max_'+str(k),kind='permutation_frequency',maximum_count=k,draws=int((mx==k).sum()),frequency=float((mx==k).mean())))
fp=output('split_evidence/field_probabilities.csv');mask=fp.championship.eq('WCH2022')
for model in ['fitted_offsets','no_championship_offsets']:
    pe=fp.loc[mask,model].to_numpy(float);po=fp.loc[~mask,model].to_numpy(float)
    le=pe.sum();ll=po.sum()
    pr_ge=stats.poisson.sf(3,le);pr_zero=stats.poisson.pmf(0,ll)
    pb_ge=1-poisson_binom_prefix(pe,3).sum()
    pb_zero=np.exp(np.log1p(-po).sum())
    rows.append(dict(row_id='E_'+model,kind='model_probability',model=model,lambda_Eugene=le,lambda_other11=ll,poisson_Eugene_at_least4=pr_ge,poisson_other11_zero=pr_zero,poisson_joint_at_least4_and_zero=pr_ge*pr_zero,poisson_Eugene_exactly4=stats.poisson.pmf(4,le),poisson_joint_exactly4_and_zero=stats.poisson.pmf(4,le)*pr_zero,poisson_binomial_Eugene_at_least4=pb_ge,poisson_binomial_other11_zero=pb_zero,poisson_binomial_joint_exactly4_and_zero=poisson_binom_prefix(pe,4)[4]*pb_zero))
rows.append(dict(row_id='E_rounded_expectations',kind='model_probability',lambda_Eugene=5.1,lambda_other11=1.8,poisson_Eugene_at_least4=stats.poisson.sf(3,5.1),poisson_other11_zero=stats.poisson.pmf(0,1.8)))
model=[z for z in rows if z.get('model')=='fitted_offsets'][0];null=[z for z in rows if z.get('model')=='no_championship_offsets'][0]
rows.append(dict(row_id='E_split_ratio',kind='summary',poisson_joint_ratio=model['poisson_joint_exactly4_and_zero']/null['poisson_joint_exactly4_and_zero'],poisson_binomial_joint_ratio=model['poisson_binomial_joint_exactly4_and_zero']/null['poisson_binomial_joint_exactly4_and_zero']))
save_check('e',rows,'Any-championship versus named-Eugene probabilities, finite-slot permutations and fitted count probabilities completed.')
