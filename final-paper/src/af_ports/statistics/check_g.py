import os
from pathlib import Path
from _inputs import *
SEED=2026112707;B=20000
first=read('data/literature/search_audit.csv')
second=read('data/literature/second_coding.csv')
d=first.merge(second,on='id',suffixes=('_first','_second'),validate='one_to_one')
d=d[d.basis_second.eq('abstract')].copy()
assert len(d)==27
a=d.exposed_first.eq('yes').to_numpy()
b=d.exposed_second.eq('yes').to_numpy()
assert a.sum()==22 and b.sum()==26
def kappa(x,y):
    agree=np.mean(x==y,axis=-1);pa=np.mean(x,axis=-1);pb=np.mean(y,axis=-1)
    chance=pa*pb+(1-pa)*(1-pb)
    return np.divide(agree-chance,1-chance,out=np.full_like(chance,np.nan,dtype=float),where=1-chance>1e-12),agree,chance
k,agreement,chance=kappa(a,b)
rng=np.random.default_rng(SEED);ix=rng.integers(0,len(d),size=(B,len(d)))
kb,ab,_=kappa(a[ix],b[ix]);good=np.isfinite(kb)
lo,hi=np.quantile(kb[good],[.025,.975]);al,ah=np.quantile(ab,[.025,.975])
rows=[dict(row_id='G_settings',kind='metadata',seed=SEED,draws=B,studies=len(d),first_exposed=int(a.sum()),second_exposed=int(b.sum()),second_unclear=int(d.exposed_second.eq('unclear').sum())),
dict(row_id='G_printed',kind='printed',studies=27,first_exposed=22,second_exposed=26),
dict(row_id='G_summary',kind='summary',agreement=agreement,agreement_low=al,agreement_high=ah,kappa=k,kappa_low=lo,kappa_high=hi,expected_agreement=chance,valid_bootstraps=int(good.sum()),undefined_bootstraps=int((~good).sum()))]
for x in [True,False]:
    for y in [True,False]:
        rows.append(dict(row_id='G_cell_'+('Y'if x else'N')+('Y'if y else'N'),kind='contingency',first='exposed'if x else'not_exposed',second='exposed'if y else'not_coded_exposed',count=int(((a==x)&(b==y)).sum())))
for z in d.itertuples():
    rows.append(dict(row_id='G_study_'+str(z.id),kind='study_pair',study_id=z.id,first_code=z.exposed_first,second_code=z.exposed_second,agreement=(z.exposed_first=='yes')==(z.exposed_second=='yes'),direction=(str(z.exposed_first)+' -> '+str(z.exposed_second)) if (z.exposed_first=='yes')!=(z.exposed_second=='yes') else 'agreement'))
complete=d[d.exposed_second.isin(['yes','no'])];cc,aa,ee=kappa(complete.exposed_first.eq('yes').to_numpy(),complete.exposed_second.eq('yes').to_numpy())
rows.append(dict(row_id='G_complete_case',kind='sensitivity',studies=len(complete),agreement=aa,kappa=cc,expected_agreement=ee))
for i,(z,q) in enumerate(zip(kb,ab),1):rows.append(dict(row_id='G_boot_'+str(i).zfill(5),kind='bootstrap_draw',kappa=z,agreement=q))
save_check('g',rows,'Paired-coder table, disagreement directions, agreement and kappa with study-bootstrap intervals completed; the unclear code is disclosed.')
