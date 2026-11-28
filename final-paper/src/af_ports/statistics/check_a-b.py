import os
from pathlib import Path
"""Second, stricter draft of A: identified ten-championship training only, plus node-bootstrap intervals. Originals are retained."""
from _inputs import *
SEED=2026112711;B=20000
d=load_starts();v=legal(d)
tab,matched=pair_inputs(d)
old=pd.read_csv(OUT/'check_a.csv',low_memory=False)
recent=v[v.year.ge(2015)&v.athlete.ne('')].copy()
assert recent.championship.nunique()==10
rows=[dict(row_id='A_settings',kind='metadata',seed=SEED,draws=B,championships=10,pairs=len(tab),confidence_level=.95),
dict(row_id='A_printed',kind='printed',slope=1.,correlation=.97,agreeing_pairs=26,pairs=29)]
validation=old[old.row_id.eq('A_fit_validation')].iloc[0]
rows.append(dict(row_id='A_fit_validation',kind='validation',max_difference_ms=float(validation.value),converged=validation.converged))
oldsum=old[old.row_id.eq('A_pair_excluded')].iloc[0]
rows.append(dict(row_id='A_legacy_anonymous_sensitivity',kind='summary',variant='all18_known_identifiers_excluded',slope=float(oldsum.slope),correlation=float(oldsum.correlation),agreeing_pairs=int(oldsum.agreeing_pairs),pairs=len(tab)))
gaplist=[];votes=[]
for i,(q,ids) in enumerate(zip(tab.itertuples(),matched),1):
    sub=recent[~recent.athlete.isin(ids)]
    oo,ss,ff=fit_offsets(sub)
    assert len(oo)==10
    gap=float(oo[q.champ_slow]-oo[q.champ_fast]);gaplist.append(gap)
    agree=(q.faster>q.n_athletes/2 if gap>0 else q.slower>q.n_athletes/2 if gap<0 else False)
    votes.append(agree)
    rows.append(dict(row_id='A_pair_'+str(i).zfill(2),kind='pair',variant='pair_excluded_identified',champ_fast=q.champ_fast,champ_slow=q.champ_slow,original_gap_ms=q.offset_diff,offset_gap_ms=gap,matched_gap_ms=q.median_gap_ms,agree=agree,excluded_athletes=len(ids),training_starts=len(sub),converged=ff.converged))
    print('Strict identified fit',i,'of',len(tab),'complete',flush=True)
appears=d[d.year.ge(2015)&d.athlete.ne('')].groupby('athlete').championship.nunique()
single=set(appears[appears.eq(1)].index)
sub=recent[recent.athlete.isin(single)]
oo,ss,ff=fit_offsets(sub)
assert len(oo)==10
sg=np.array([oo[q.champ_slow]-oo[q.champ_fast] for q in tab.itertuples()])
sv=np.array([q.faster>q.n_athletes/2 if gap>0 else q.slower>q.n_athletes/2 if gap<0 else False for q,gap in zip(tab.itertuples(),sg)])
for c in oo.index:rows.append(dict(row_id='A_single_offset_'+c,kind='offset',championship=c,offset_ms=oo[c],se_ms=ss[c],training_starts=int(sub.championship.eq(c).sum())))
# Resampling entire championship nodes, with edges weighted by the product of endpoint multiplicities.
champs=sorted(set(tab.champ_fast)|set(tab.champ_slow));ix={c:i for i,c in enumerate(champs)}
ia=tab.champ_fast.map(ix).to_numpy();ib=tab.champ_slow.map(ix).to_numpy()
rng=np.random.default_rng(SEED);m=rng.multinomial(len(champs),np.full(len(champs),1/len(champs)),size=B)
W=m[:,ia]*m[:,ib];y=tab.median_gap_ms.to_numpy()
for name,x,vote in [('original',tab.offset_diff.to_numpy(),tab.pct_faster.to_numpy()>50),('pair_excluded',np.array(gaplist),np.array(votes)),('single',sg,sv)]:
    slope,corr=slope_r(x,y);result=[]
    for w in W:
        sl,rr=slope_r(x,y,w)
        share=float(np.average(vote,weights=w)) if w.sum()>0 else np.nan
        result.append((sl,rr,share))
    result=np.asarray(result);good=np.isfinite(result).all(axis=1)
    lo,hi=np.quantile(result[good],[.025,.975],axis=0)
    z=dict(row_id='A_'+name,kind='summary',variant=name,slope=slope,slope_low=lo[0],slope_high=hi[0],correlation=corr,correlation_low=lo[1],correlation_high=hi[1],share_agree=float(np.mean(vote)),share_low=lo[2],share_high=hi[2],agreeing_pairs=int(np.sum(vote)),pairs=len(tab),valid_bootstraps=int(good.sum()),invalid_bootstraps=int((~good).sum()))
    if name=='single':z.update(training_starts=len(sub),training_athletes=sub.athlete.nunique(),converged=ff.converged)
    rows.append(z)
    for j,(sl,rr,share) in enumerate(result,1):rows.append(dict(row_id='A_'+name+'_boot_'+str(j).zfill(5),kind='bootstrap_draw',variant=name,slope=sl,correlation=rr,share_agree=share))
with (OUT/'check_a-b.csv').open('x',encoding='utf-8',newline='') as f:pd.DataFrame(rows).to_csv(f,index=False,float_format='%.15g',lineterminator='\n')
with (OUT/'PROGRESS-h.md').open('x',encoding='utf-8') as f:
    f.write('# Final progress after the stricter A check\n\nAll checks A through G are complete. The stricter final A draft, check_a-b.py and check_a-b.csv, excludes unidentified legacy starts, defines single-championship athletes using every recorded appearance, and adds championship-bootstrap intervals. The original A files are retained unchanged.\n\nThe final check outputs are check_a-b.csv and check_b.csv through check_g.csv. Prior progress snapshots remain untouched. Final synthesis and verification follow.\n')
print('Final A draft complete; summary rows A_original, A_pair_excluded and A_single.',flush=True)
