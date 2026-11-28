import os
from pathlib import Path
from _inputs import *
SEED=2026112702;B=20000
tab=output('athletes/pairs/pair_summary_sorted_b.csv');o=offsets()
champs=sorted(set(tab.champ_fast)|set(tab.champ_slow));ix={c:i for i,c in enumerate(champs)}
a=tab.champ_fast.map(ix).to_numpy();b=tab.champ_slow.map(ix).to_numpy()
x=tab.offset_diff.to_numpy();y=tab.median_gap_ms.to_numpy();agree=(tab.pct_faster.to_numpy()>50)
s,r=slope_r(x,y)
rows=[dict(row_id='B_settings',kind='metadata',seed=SEED,draws=B,championships=len(champs),pairs=len(tab)),
dict(row_id='B_original',kind='summary',variant='original',slope=s,correlation=r,agreeing_pairs=int(agree.sum()),pairs=len(tab),share_agree=float(agree.mean()))]
loo=[]
for c in champs:
    keep=~(tab.champ_fast.eq(c)|tab.champ_slow.eq(c))
    sl,rr=slope_r(x[keep],y[keep])
    z=dict(row_id='B_without_'+c,kind='leave_one_out',championship=c,slope=sl,correlation=rr,agreeing_pairs=int(agree[keep].sum()),pairs=int(keep.sum()),share_agree=float(agree[keep].mean()))
    loo.append(z);rows.append(z)
rows.append(dict(row_id='B_loo_range',kind='summary',variant='leave_one_championship_out',slope_low=min(z['slope'] for z in loo),slope_high=max(z['slope'] for z in loo),correlation_low=min(z['correlation'] for z in loo),correlation_high=max(z['correlation'] for z in loo),share_low=min(z['share_agree'] for z in loo),share_high=max(z['share_agree'] for z in loo)))
rng=np.random.default_rng(SEED);ov=o.loc[champs].to_numpy();null=[]
for k in range(B):
    v=rng.permutation(ov);_,rr=slope_r(v[b]-v[a],y);null.append(rr)
null=np.array(null);hits=int((np.abs(null)>=abs(r)-1e-12).sum())
p=(hits+1)/(B+1);ci=stats.beta.ppf([.025,.975], [hits if hits else 1,hits+1],[B-hits+1,B-hits if hits<B else 1])
cp_lo=0 if hits==0 else stats.beta.ppf(.025,hits,B-hits+1)
cp_hi=1 if hits==B else stats.beta.ppf(.975,hits+1,B-hits)
rows.append(dict(row_id='B_permutation',kind='summary',variant='offset_labels',correlation=r,p_value=p,exceedances=hits,draws=B,mc_low=cp_lo,mc_high=cp_hi))
for i,z in enumerate(null,1):rows.append(dict(row_id='B_perm_'+str(i).zfill(5),kind='permutation_draw',value=z))
boots=[];distinct=[]
for k in range(B):
    m=rng.multinomial(len(champs),np.full(len(champs),1/len(champs)))
    w=m[a]*m[b];sl,rr=slope_r(x,y,w);boots.append(sl);distinct.append(int((m>0).sum()))
boots=np.array(boots);good=np.isfinite(boots)
lo,hi=np.quantile(boots[good],[.025,.975])
rows.append(dict(row_id='B_bootstrap',kind='summary',variant='championship_node_bootstrap',slope=s,low=lo,high=hi,draws=B,valid_draws=int(good.sum()),invalid_draws=int((~good).sum())))
for i,(z,k) in enumerate(zip(boots,distinct),1):rows.append(dict(row_id='B_boot_'+str(i).zfill(5),kind='bootstrap_draw',value=z,distinct_championships=k))
M=np.zeros((len(tab),len(champs)));M[np.arange(len(tab)),a]=-1;M[np.arange(len(tab)),b]=1
rows.append(dict(row_id='B_contrasts',kind='summary',championships=len(champs),maximum_contrasts=len(champs)-1,observed_pair_incidence_rank=int(np.linalg.matrix_rank(M)),graph_components=len(champs)-int(np.linalg.matrix_rank(M))))
save_check('b',rows,'Dependence checks completed: leave-one-championship-out ranges, offset-label permutation, championship bootstrap and contrast rank are in check_b.csv.')
