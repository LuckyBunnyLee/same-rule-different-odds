import os
from pathlib import Path
from _inputs import *
SEED=2026112701
d=load_starts();v=legal(d);assert len(v)==6408
tab,matched=pair_inputs(d);o=offsets()
rows=[dict(row_id='A_seed',kind='metadata',metric='seed',value=SEED),
      dict(row_id='A_printed',kind='printed',slope=1.00,correlation=.97,agreeing_pairs=26,pairs=29)]
s,r=slope_r(tab.offset_diff,tab.median_gap_ms)
rows.append(dict(row_id='A_reproduced',kind='summary',variant='original',slope=s,correlation=r,agreeing_pairs=int((tab.pct_faster>50).sum()),pairs=len(tab)))
full,se,fit=fit_offsets(v)
err=float(np.max(np.abs(full-o.loc[full.index])))
assert err<.001,err
rows.append(dict(row_id='A_fit_validation',kind='validation',metric='max_offset_difference_from_repository_ms',value=err,converged=fit.converged))
new=[]
for i,(q,ids) in enumerate(zip(tab.itertuples(),matched)):
    sub=v[~v.athlete.isin(ids)]
    oo,ss,ff=fit_offsets(sub)
    gap=float(oo[q.champ_slow]-oo[q.champ_fast]);new.append(gap)
    # Majority is a strict >half of all shared athletes, including ties in denominator.
    agree=(q.faster>q.n_athletes/2 if gap>0 else q.slower>q.n_athletes/2 if gap<0 else False)
    rows.append(dict(row_id='A_pair_'+str(i+1).zfill(2),kind='pair',variant='pair_excluded',champ_fast=q.champ_fast,champ_slow=q.champ_slow,original_offset_gap=q.offset_diff,offset_gap=gap,matched_gap=q.median_gap_ms,excluded_athletes=len(ids),training_starts=len(sub),agree=agree,converged=ff.converged))
    print('Pair-excluded fit',i+1,'of',len(tab),'complete',flush=True)
s,r=slope_r(new,tab.median_gap_ms)
a=sum(bool(z['agree']) for z in rows if z.get('variant')=='pair_excluded')
rows.append(dict(row_id='A_pair_excluded',kind='summary',variant='pair_excluded',slope=s,correlation=r,agreeing_pairs=a,pairs=len(tab)))
recent=v[v.year.ge(2015)&v.athlete.ne('')].copy()
frequency=recent.groupby('athlete').championship.nunique()
singles=set(frequency[frequency.eq(1)].index)
sub=recent[recent.athlete.isin(singles)]
oo,ss,ff=fit_offsets(sub)
assert len(oo)==10
gaps=np.array([oo[z.champ_slow]-oo[z.champ_fast] for z in tab.itertuples()])
s,r=slope_r(gaps,tab.median_gap_ms)
a=0
for i,(q,gap) in enumerate(zip(tab.itertuples(),gaps)):
    agree=(q.faster>q.n_athletes/2 if gap>0 else q.slower>q.n_athletes/2 if gap<0 else False);a+=agree
    rows.append(dict(row_id='A_single_pair_'+str(i+1).zfill(2),kind='pair',variant='single_championship_athletes',champ_fast=q.champ_fast,champ_slow=q.champ_slow,offset_gap=gap,matched_gap=q.median_gap_ms,agree=agree))
rows.append(dict(row_id='A_single',kind='summary',variant='single_championship_athletes',slope=s,correlation=r,agreeing_pairs=a,pairs=len(tab),training_starts=len(sub),training_athletes=len(singles),championships=len(oo),converged=ff.converged))
for c in oo.index:
    rows.append(dict(row_id='A_single_offset_'+c,kind='offset',variant='single_championship_athletes',championship=c,offset_ms=oo[c],se_ms=ss[c],training_starts=int(sub.championship.eq(c).sum())))
save_check('a',rows,'Non-overlapping-athlete offset fits and single-championship-athlete fits completed; see summary rows A_pair_excluded and A_single.')
