"""Pooled Welch and exact championship-label randomization on identical splits."""
from pathlib import Path
import os,json,itertools,math
import numpy as np
import pandas as pd
from scipy import stats
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
DESIGNS=[(1,1),(2,2),(2,6),(3,3),(5,5),(9,9)];DRAWS=10000;SEED=2026112603
def reference(means,a,b):
    n=len(means)
    def subsets(k):
        ix=np.array(list(itertools.combinations(range(n),k)),dtype=np.int16)
        return np.bitwise_or.reduce(np.left_shift(np.int64(1),ix),axis=1),means[ix].mean(axis=1)
    ma,va=subsets(a);mb,vb=subsets(b);blocks=[]
    for i,(mask,value)in enumerate(zip(ma,va)):
        keep=(mask&mb)==0
        if a==b:keep&=np.arange(len(mb))>i
        blocks.append(np.abs(vb[keep]-value))
    values=np.concatenate(blocks);values.sort()
    assignments=math.comb(n,a)*math.comb(n-a,b)
    assert len(values)*(2 if a==b else 1)==assignments
    return values,assignments
def main():
    dest=OUT/'research_randomization';dest.mkdir()
    d=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False);d['rt_ms']=1000*pd.to_numeric(d.rt,errors='coerce');d=d[d.ruling.eq('valid')&d.rt_ms.between(100,300)]
    g=d.groupby('championship').rt_ms.agg(['size','sum',lambda z:float(np.square(z).sum()),'mean']);g.columns=['n','total','square','mean']
    dates=pd.to_datetime(d.date.replace('',pd.NA),errors='coerce').groupby(d.championship).min();g['year']=[int(dates[c].year)if pd.notna(dates[c])else int(c[-4:])for c in g.index];g['day']=[int(dates[c].dayofyear)if pd.notna(dates[c])else 0 for c in g.index];g=g.sort_values(['year','day'])
    assert len(d)==6408 and len(g)==18
    names=g.index.to_numpy();n=g.n.to_numpy();s=g.total.to_numpy();q=g.square.to_numpy();means=g['mean'].to_numpy();rng=np.random.default_rng(SEED);tables=[];summaries=[]
    g.reset_index().to_csv(dest/'championships.csv',index=False,lineterminator='\n')
    for ka,kb in DESIGNS:
        order=rng.permuted(np.tile(np.arange(18),(DRAWS,1)),axis=1);A=np.sort(order[:,:ka],axis=1);B=np.sort(order[:,ka:ka+kb],axis=1)
        def moments(ix):
            nn=n[ix].sum(axis=1);ss=s[ix].sum(axis=1);qq=q[ix].sum(axis=1);return nn,ss/nn,(qq-ss*ss/nn)/(nn-1)
        na,xa,va=moments(A);nb,xb,vb=moments(B);variance=va/na+vb/nb;df=variance**2/((va/na)**2/(na-1)+(vb/nb)**2/(nb-1));pooled=2*stats.t.sf(np.abs(xb-xa)/np.sqrt(variance),df)
        observed=np.abs(means[A].mean(axis=1)-means[B].mean(axis=1));null,total=reference(means,ka,kb);checked=(len(null)-np.searchsorted(null,observed-1e-10,side='left'))/len(null)
        label=f'{ka}v{kb}';tables.append(pd.DataFrame(dict(design=label,draw=np.arange(1,DRAWS+1),A=[';'.join(names[ix])for ix in A],B=[';'.join(names[ix])for ix in B],naive_p=pooled,championship_mean_difference_ms=observed,championship_randomization_p=checked)))
        summaries.append(dict(design=label,random_labelings=DRAWS,naive_significant=int(sum(pooled<.05)),naive_percent=100*np.mean(pooled<.05),checked_significant=int(sum(checked<.05)),checked_percent=100*np.mean(checked<.05),exact_null_labelings=total))
    allrows=pd.concat(tables,ignore_index=True);allrows.to_csv(dest/'labelings.csv',index=False,lineterminator='\n');pd.DataFrame(summaries).to_csv(dest/'designs.csv',index=False,lineterminator='\n')
    result=dict(labelings=len(allrows),naive_significant=int(sum(allrows.naive_p<.05)),checked_significant=int(sum(allrows.championship_randomization_p<.05)),naive_percent=100*np.mean(allrows.naive_p<.05),checked_percent=100*np.mean(allrows.championship_randomization_p<.05),seed=SEED,draws_per_design=DRAWS,reference='Exact two-sided absolute difference of equal-weight championship means; all 18 championships and A/B/unused labels. Symmetric assignments represented once with exact multiplicity two.')
    (dest/'summary.json').write_text(json.dumps(result,indent=2)+'\n');pd.DataFrame([dict(metric='research.'+k,value=float(v),source='research_randomization/summary.json#'+k,scope='random-label diagnostic')for k,v in result.items()if isinstance(v,(int,float,np.number))]).to_csv(dest/'metrics.csv',index=False,lineterminator='\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
