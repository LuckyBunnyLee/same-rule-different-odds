"""Point-model probability of four near-limit readings at one championship and none elsewhere."""
from pathlib import Path
import os,json,math
import numpy as np,pandas as pd
from scipy import stats
from evidence_contract import validate
ROOT=Path(__file__).resolve().parents[1];OUTPUT=Path(os.environ['REPRO_OUTPUT_DIR']);OUT=OUTPUT/'split_evidence'
def main():
    OUT.mkdir(exist_ok=False);raw=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False);raw=raw[raw.championship.str[-4:].astype(int).ge(2010)].copy();raw['rt_ms']=1000*pd.to_numeric(raw.rt,errors='coerce')
    model=json.loads((OUTPUT/'model/model.json').read_text());refs=json.loads((OUTPUT/'model/reference.json').read_text());off=pd.read_csv(OUTPUT/'model/offsets.csv').set_index('championship');raw['composition_ms']=raw['round'].map(model['rounds'])+raw.event_type.map(model['events']);eug=raw.championship.eq('WCH2022').to_numpy();observed=raw.rt_ms.ge(90)&raw.rt_ms.lt(100)
    assert raw.championship.nunique()==12 and int(observed.sum())==4 and raw.loc[observed,'championship'].eq('WCH2022').all()
    def pb(prob,k):
        dp=np.zeros(k+1);dp[0]=1
        for p in prob:dp[1:]=dp[1:]*(1-p)+dp[:-1]*p;dp[0]*=1-p
        return float(dp[k])
    result=[];fields={};metrics=[]
    def add(key,value):metrics.append(dict(metric='evidence.split.'+key,value=float(value),source='split_evidence/probabilities.csv#'+key,scope='point model with independent counts/starts'))
    for name in ['fitted_offsets','no_championship_offsets']:
        prob=np.zeros(len(raw))
        for sex in ['M','W']:
            mask=raw.sex.eq(sex).to_numpy();g=raw.loc[mask];alpha=g.championship.map(off.offset_ms).to_numpy()if name=='fitted_offsets'else np.zeros(len(g));shift=alpha+g.composition_ms.to_numpy();p=refs[sex+'_exgauss']['params'];dist=stats.exponnorm(p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma']);prob[mask]=dist.cdf((100-shift)/1000)-dist.cdf((90-shift)/1000)
        fields[name]=prob;le=float(prob[eug].sum());lo=float(prob[~eug].sum());joint=float(stats.poisson.pmf(4,le)*stats.poisson.pmf(0,lo));exact=pb(prob[eug],4)*float(np.exp(np.log1p(-prob[~eug]).sum()));total4=pb(prob,4)
        row=dict(model=name,lambda_Eugene=le,lambda_other11=lo,poisson_joint=joint,poisson_conditional=(le/(le+lo))**4,poisson_binomial_joint=exact,poisson_binomial_conditional=exact/total4);result.append(row)
        for key in ['lambda_Eugene','lambda_other11','poisson_joint','poisson_binomial_joint']:add(name+'.'+key,row[key])
    add('joint_ratio',result[0]['poisson_joint']/result[1]['poisson_joint']);add('recorded_Eugene',int(observed[eug].sum()));add('recorded_other11',int(observed[~eug].sum()));add('other11_slots',int((~eug).sum()));add('other_championships',raw.loc[~eug,'championship'].nunique())
    later=raw[observed&raw['round'].isin(['SF','F'])]
    assert len(later)==3 and later.championship.eq('WCH2022').all()
    add('recorded_final_semifinal_max_below_limit_ms',float((100-later.rt_ms).max()))
    assert abs(math.exp(-(result[0]['lambda_Eugene']+result[0]['lambda_other11']))*result[0]['lambda_Eugene']**4/math.factorial(4)-result[0]['poisson_joint'])<1e-14
    pd.DataFrame(result).to_csv(OUT/'probabilities.csv',index=False,lineterminator='\n');pd.DataFrame(dict(start_id=raw.start_id,championship=raw.championship,**fields)).to_csv(OUT/'field_probabilities.csv',index=False,lineterminator='\n');pd.DataFrame(metrics).to_csv(OUT/'metrics.csv',index=False,lineterminator='\n');validate('split',metrics,OUT)
if __name__=='__main__':main()
