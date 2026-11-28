import os
from pathlib import Path
"""Second C draft adds a common upper-support sensitivity; retains the first draft unchanged."""
from _inputs import *
SEED=2026112703;B=20000
old=pd.read_csv(OUT/'check_c.csv',low_memory=False)
rows=old.to_dict('records')
v=legal(load_starts());o=offsets();d=v[~v.championship.eq('WCH2022')].reset_index(drop=True)
x=d.rt_ms.to_numpy()-d.championship.map(o).to_numpy();l=100-d.championship.map(o).to_numpy()
upper=float(np.min(300-d.championship.map(o)))
keep=x<=upper+1e-10
keys=np.where(d.athlete.ne(''),d.athlete.astype(str)+'|'+d.sex,'unlinked_'+d.start_id.astype(str))
codes,levels=pd.factorize(keys,sort=True);K=len(levels)
X=x[keep];L=l[keep];code=codes[keep];cut=100-o['WCH2022']
sx=np.argsort(X,kind='stable');sl=np.argsort(L,kind='stable')
event,first,count=np.unique(X[sx][X[sx]<cut],return_index=True,return_counts=True)
last=first+count-1;entry=np.searchsorted(L[sl],event,side='right')-1
def lb(w):
    cx=np.cumsum(w[:,sx],axis=1);cl=np.cumsum(w[:,sl],axis=1)
    prev=np.where(first[None,:]>0,cx[:,np.maximum(first-1,0)],0)
    deaths=cx[:,last]-prev
    risk=np.where(entry[None,:]>=0,cl[:,np.maximum(entry,0)],0)-prev
    hz=np.divide(deaths,risk,out=np.zeros_like(deaths),where=risk>0)
    return 1-np.prod(1-np.clip(hz,0,1),axis=1)
point=float(lb(np.ones((1,len(X))))[0])
rng=np.random.default_rng(SEED);boot=[]
for start in range(0,B,100):
    m=rng.multinomial(K,np.full(K,1/K),size=min(100,B-start))
    boot.extend(lb(m[:,code].astype(float)))
boot=np.asarray(boot);lo,hi=np.quantile(boot,[.025,.975])
rows.append(dict(row_id='C_common_upper',kind='summary',variant='common_upper_support',seed=SEED,draws=B,donor_starts=len(d),n=int(keep.sum()),removed_above_common_upper=int((~keep).sum()),minimum_truncation_ms=float(L.min()),common_upper_ms=upper,cutoff_ms=cut,count=int((X<cut).sum()),lb_per1000=1000*point,lb_low_per1000=1000*lo,lb_high_per1000=1000*hi))
for i,z in enumerate(boot,1):rows.append(dict(row_id='C_upper_boot_'+str(i).zfill(5),kind='common_upper_bootstrap',lb=z))
with (OUT/'check_c-b.csv').open('x',encoding='utf-8',newline='') as f:pd.DataFrame(rows).to_csv(f,index=False,float_format='%.15g',lineterminator='\n')
with (OUT/'PROGRESS-i.md').open('x',encoding='utf-8') as f:
    f.write('# Final progress after the C support check\n\nAll checks A through G are complete. The final C draft check_c-b.py and check_c-b.csv retains the first C results and adds a common upper-support product-limit sensitivity, so both lower and upper observation limits are stated explicitly. All prior files remain untouched.\n\nFinal statistical outputs: check_a-b.csv, check_b.csv, check_c-b.csv, check_d.csv, check_e.csv, check_f.csv and check_g.csv. Final synthesis and verification follow.\n')
print('Final C draft complete; common-support row C_common_upper.',flush=True)
