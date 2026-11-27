"""Independent exponential-spacing sampler and pair-inversion check."""
from pathlib import Path
import csv,os,json,hashlib,math
import numpy as np
from scipy.integrate import quad

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
N=200000

def read(p):
    with p.open(encoding='utf-8') as f:return list(csv.DictReader(f))

def main():
    dest=OUT/'medals/independent';dest.mkdir()
    data=read(ROOT/'data/wind/marks.csv');groups={}
    for r in data:
        if r['comp'] not in ['WCH','OG'] or r['round']!='F' or r['status']!='OK' or r['event'] not in ['100m','100mH','110mH']:continue
        if r['comp']=='WCH' and r['year']=='2019' and r['event']=='110mH' and r['sex']=='M':continue
        groups.setdefault(r['race_id'],[]).append(r)
    assert len(groups)==31
    primary={(r['race_id'],float(r['g_ms'])):r for r in read(OUT/'medals/per_final.csv')}
    results=[];max_error=0.;exact_half=[]
    for key,records in sorted(groups.items()):
        records=sorted(records,key=lambda r:(int(r['place']),int(r['lane'])))
        rank=np.array([int(r['place']) for r in records]);lane=np.array([int(r['lane']) for r in records]);upper=np.array([round(float(r['result'])*100)*10 for r in records],float)
        rng=np.random.default_rng(int.from_bytes(hashlib.sha256(('independent-spacing|'+key).encode()).digest()[:8],'big'))
        true=np.empty((N,len(records)))
        for value in sorted(set(upper)):
            members=np.flatnonzero(upper==value);members=members[np.argsort(rank[members],kind='stable')]
            # Dirichlet spacings generate ordered uniforms without sorting uniform draws.
            exp=rng.exponential(size=(N,len(members)+1));points=np.cumsum(exp[:,:-1],axis=1)/exp.sum(axis=1)[:,None]
            for place in sorted(set(rank[members])):
                positions=np.flatnonzero(rank[members]==place);ids=members[positions];block=value-10+10*points[:,positions]
                if len(ids)>1:block=np.take_along_axis(block,np.argsort(rng.random((N,len(ids))),axis=1),axis=1)
                true[:,ids]=block
        pairs={kind:[] for kind in ['winner','order','set']}
        for i in range(len(records)):
            for j in range(len(records)):
                if rank[j]<=rank[i]:continue
                if rank[i]==1:pairs['winner'].append((i,j))
                if rank[i]<=3:pairs['order'].append((i,j))
                if rank[i]<=3<rank[j]:pairs['set'].append((i,j))
        for i,j in pairs['order']:assert np.all(true[:,i]<=true[:,j])
        for g in [2.5,3.8,5.2]:
            row=dict(race_id=key,g_ms=g)
            for kind,ps in pairs.items():
                changed=np.zeros(N,dtype=bool);possible=[]
                for i,j in ps:
                    delta=g*(lane[i]-lane[j]);changed|=true[:,i]+delta>true[:,j]
                    if delta>max(0.,upper[j]-upper[i]-10)+1e-10:possible.append((i,j,delta))
                value=float(changed.mean());method='independent spacing Monte Carlo'
                # Resolve exact threshold cases by direct area integration, not a simulated coin flip.
                if abs(value-.5)<.01 and len(possible)==1:
                    i,j,delta=possible[0]
                    if upper[i]!=upper[j] and sum(upper==upper[i])==sum(upper==upper[j])==1:
                        f=lambda t:np.clip((t+delta-(upper[j]-10))/10,0,1)/10
                        value=float(quad(f,upper[i]-10,upper[i],epsabs=1e-12,points=[upper[i]])[0])
                        if abs(value-.5)<1e-10:value=.5;exact_half.append(dict(race_id=key,g_ms=g,kind=kind))
                        method='independent quadrature'
                expected=float(primary[key,g]['p_'+kind]);error=abs(value-expected)
                tolerance=6*math.sqrt(max(value*(1-value),1/N)/N)+.001
                assert error<=tolerance,(key,g,kind,value,expected,error,tolerance)
                assert (value>=.5)==(expected>=.5-1e-12),(key,g,kind,value,expected)
                max_error=max(max_error,error);row['p_'+kind]=value;row['method_'+kind]=method
            results.append(row)
        print('Checked '+key,flush=True)
    with (dest/'per_final.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,results[0].keys(),lineterminator='\n');w.writeheader();w.writerows(results)
    summary=[]
    for g in [2.5,3.8,5.2]:
        z=[r for r in results if r['g_ms']==g];row=dict(g_ms=g)
        for kind in ['winner','order','set']:
            row['expected_'+kind]=math.fsum(r['p_'+kind] for r in z);row['p50_'+kind]=sum(r['p_'+kind]>=.5 for r in z)
        summary.append(row)
    with (dest/'summary.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,summary[0].keys(),lineterminator='\n');w.writeheader();w.writerows(summary)
    result=dict(passed=True,finals=len(groups),draws_per_final=N,per_final_slope_rows=len(results),maximum_probability_difference=max_error,exact_half_probability_cases=exact_half,method='Independent standard-library CSV selection, exponential spacings and pairwise medal-category inversions; direct quadrature settles exact 0.5 cases. No primary replay helpers imported.')
    (dest/'validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
