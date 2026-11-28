import os
from pathlib import Path
from _inputs import *
SEED=2026112703;B=20000
v=legal(load_starts());o=offsets()
d=v[~v.championship.eq('WCH2022')].reset_index(drop=True)
X=d.rt_ms.to_numpy()-d.championship.map(o).to_numpy()
L=100-d.championship.map(o).to_numpy()
assert np.all(X>=L-1e-9)
profile=output('shape_evidence/profile/percentile-shifts.csv').set_index('percentile')
cut=100-o['WCH2022'];median=profile.loc[50,'shift']
thresholds=[('median_offset',cut),('printed_cutoff',118.4)]
for q in [10,25]:
    # Transport the difference between paired quantile and median shifts to the same offset origin.
    thresholds.append(('percentile_'+str(q),cut+profile.loc[q,'shift']-median))
    thresholds.append(('tokyo_anchor_'+str(q),100-o['WCH2025']+profile.loc[q,'shift']))
h=np.array([t for _,t in thresholds])
keys=np.where(d.athlete.ne(''),d.athlete.astype(str)+'|'+d.sex,'unlinked_'+d.start_id.astype(str))
codes,levels=pd.factorize(keys,sort=True);K=len(levels)
orderx=np.argsort(X,kind='stable');orderl=np.argsort(L,kind='stable')
xs=X[orderx];ls=L[orderl]
event,first,count=np.unique(xs[xs<h.max()],return_index=True,return_counts=True)
last=first+count-1;entry=np.searchsorted(ls,event,side='right')-1
last_before=np.searchsorted(event,h,side='left')-1
subset=L<=100+1e-10
def evaluate(w):
    # Exact weighted left-truncation risk sets: L <= event <= X.
    wx=w[:,orderx];wl=w[:,orderl]
    cx=np.cumsum(wx,axis=1);cl=np.cumsum(wl,axis=1)
    prev=np.where(first[None,:]>0,cx[:,np.maximum(first-1,0)],0)
    deaths=cx[:,last]-prev
    arrivals=np.where(entry[None,:]>=0,cl[:,np.maximum(entry,0)],0)
    risk=arrivals-prev
    hazard=np.divide(deaths,risk,out=np.zeros_like(deaths,dtype=float),where=risk>0)
    assert hazard.max()<=1+1e-9
    F=1-np.cumprod(1-np.clip(hazard,0,1),axis=1)
    lb=np.where(last_before[None,:]>=0,F[:,np.maximum(last_before,0)],0)
    den=w.sum(axis=1)
    plain=np.column_stack([w[:,X<t].sum(axis=1)/den for t in h])
    sr=w[:,subset].sum(axis=1)
    restricted=np.divide(w[:,subset&(X<cut)].sum(axis=1),sr,out=np.full(len(w),np.nan),where=sr>0)
    return lb,plain,restricted
point=evaluate(np.ones((1,len(d))))
rng=np.random.default_rng(SEED)
boot_lb=[];boot_plain=[];boot_restricted=[]
for start in range(0,B,100):
    n=min(100,B-start);m=rng.multinomial(K,np.full(K,1/K),size=n)
    w=m[:,codes].astype(float)
    ll,pp,rr=evaluate(w);boot_lb.append(ll);boot_plain.append(pp);boot_restricted.append(rr)
    if (start+100)%2000==0:print('Athlete bootstrap',start+100,'of',B,flush=True)
bl=np.concatenate(boot_lb);bp=np.concatenate(boot_plain);br=np.concatenate(boot_restricted)
rows=[dict(row_id='C_settings',kind='metadata',seed=SEED,draws=B,donor_championships=d.championship.nunique(),donor_starts=len(d),bootstrap_clusters=K,identified_athletes=d.loc[d.athlete.ne(''),'athlete'].nunique(),unlinked_starts=int(d.athlete.eq('').sum())),
dict(row_id='C_printed',kind='printed',count=108,n=5921,per1000=18,cutoff_ms=118.4),
dict(row_id='C_support',kind='summary',minimum_truncation_ms=L.min(),minimum_observation_ms=X.min(),maximum_truncation_ms=L.max(),highest_upper_truncation_ms=float(np.max(300-d.championship.map(o))),lowest_upper_truncation_ms=float(np.min(300-d.championship.map(o))))]
for j,(name,t) in enumerate(thresholds):
    lo,hi=np.quantile(bl[:,j],[.025,.975]);pl,ph=np.quantile(bp[:,j],[.025,.975])
    rows.append(dict(row_id='C_'+name,kind='summary',variant=name,cutoff_ms=t,count=int((X<t).sum()),n=len(d),per1000=1000*point[1][0,j],low_per1000=1000*pl,high_per1000=1000*ph,lb_per1000=1000*point[0][0,j],lb_low_per1000=1000*lo,lb_high_per1000=1000*hi,source='shape_evidence/profile/percentile-shifts.csv' if 'anchor' in name or 'percentile' in name else 'model/offsets.csv'))
lo,hi=np.nanquantile(br,[.025,.975])
rows.append(dict(row_id='C_restricted',kind='summary',variant='entry_at_or_below_100',championships=d.loc[subset,'championship'].nunique(),count=int((subset&(X<cut)).sum()),n=int(subset.sum()),per1000=1000*point[2][0],low_per1000=1000*lo,high_per1000=1000*hi))
for q in [10,25,50]:
    z=profile.loc[q]
    rows.append(dict(row_id='C_profile_'+str(q),kind='source_value',percentile=q,shift_ms=z['shift'],low_ms=z['low'],high_ms=z['high'],source_file='shape_evidence/profile/percentile-shifts.csv',source_csv_row=int(np.flatnonzero(profile.index.to_numpy()==q)[0])+1,source_row='percentile='+str(q)))
for c,g in d.groupby('championship'):
    rows.append(dict(row_id='C_champ_'+c,kind='championship',championship=c,n=len(g),truncation_ms=100-o[c],count=int(((g.rt_ms-o[c])<cut).sum()),eligible_restricted=(100-o[c]<=100+1e-10)))
for i in range(B):
    z=dict(row_id='C_boot_'+str(i+1).zfill(5),kind='bootstrap_draw',draw=i+1,restricted=br[i])
    for j,(name,_) in enumerate(thresholds):z['lb_'+name]=bl[i,j];z['plain_'+name]=bp[i,j]
    rows.append(z)
save_check('c',rows,'Left-truncation product-limit, athlete bootstrap, restricted donor count and fast-percentile sensitivity completed.')
