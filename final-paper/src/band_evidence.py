"""Exact legal-start band counts and conservative exact share-ratio intervals."""
from pathlib import Path
from fractions import Fraction
import os,csv
import pandas as pd
from scipy import stats
from evidence_contract import validate
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])/'band_evidence'
def main():
    OUT.mkdir(exist_ok=False);rows=[]
    for r in csv.DictReader((ROOT/'data/starts.csv').open(encoding='utf-8')):
        try:t=Fraction(r['rt'])*1000
        except(ValueError,ZeroDivisionError):continue
        if r['ruling']=='valid'and 100<=t<=300:rows.append(dict(r,reading_ms=t))
    def interval(k,n):return(0. if k==0 else stats.beta.ppf(.0125,k,n-k+1),1. if k==n else stats.beta.ppf(.9875,k+1,n-k))
    result=[];metrics=[]
    def add(key,value):metrics.append(dict(metric='evidence.band.'+key,value=float(value),source='band_evidence/bands.csv#'+key,scope='observed legal-start bands'))
    for target in ['WCH2022','WCH2025']:
        a=[r for r in rows if r['championship']==target];b=[r for r in rows if r['championship']!=target]
        for kind in ['band','cumulative']:
            for upper in range(110,201,10):
                lower=upper-10 if kind=='band'else 100;k=sum(lower<=r['reading_ms']<upper for r in a);j=sum(lower<=r['reading_ms']<upper for r in b);la,ua=interval(k,len(a));lb,ub=interval(j,len(b));ratio=(k/len(a))/(j/len(b))if j else float('inf');low=la/ub;high=ua/lb if lb else float('inf')
                result.append(dict(target=target,kind=kind,lo_ms=lower,hi_ms=upper,target_k=k,target_n=len(a),other_k=j,other_n=len(b),ratio=ratio,low=low,high=high))
                if target=='WCH2022'and kind=='band'and upper<=140:
                    for name,value in [('target_k',k),('target_n',len(a)),('other_k',j),('other_n',len(b)),('ratio',ratio),('low',low),('high',high)]:add(str(lower)+'_'+str(upper)+'.'+name,value)
                if target=='WCH2025'and kind=='band'and upper==110:add('Tokyo_under110',k);add('Tokyo_legal_n',len(a))
    pd.DataFrame(result).to_csv(OUT/'bands.csv',index=False,lineterminator='\n');pd.DataFrame(metrics).to_csv(OUT/'metrics.csv',index=False,lineterminator='\n');validate('band',metrics,OUT)
if __name__=='__main__':main()
