"""Scale comparisons and point-fitted sex-specific limits from local starts."""
from pathlib import Path
import os,json
import numpy as np
import pandas as pd
import rtdist as R
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    dest=OUT/'scales';dest.mkdir()
    model=json.loads((OUT/'model/model.json').read_text());off=pd.read_csv(OUT/'model/offsets.csv');ref=json.loads((OUT/'model/reference.json').read_text())['M_exgauss']['params']
    fixed=model['fixed_variance_ms2'];random=sum(model['var_comp'].values())+model['sigma2'];total=random+fixed
    variance=[dict(component=k,variance_ms2=v,total_share_pct=100*v/total) for k,v in model['var_comp'].items()]+[dict(component='residual',variance_ms2=model['sigma2'],total_share_pct=100*model['sigma2']/total),dict(component='sex_event_round_together',variance_ms2=fixed,total_share_pct=100*fixed/total)]
    pd.DataFrame(variance).to_csv(dest/'variance.csv',index=False)
    p=R.cdf('exgauss',ref,(100-off.offset_ms)/1000)
    off['risk_to_median']=p/np.median(p);off['early_legal_pct']=100*(1-np.clip((100-off.offset_ms-80)/20,0,1));off.to_csv(dest/'directions.csv',index=False)
    counts=dict(championships=len(off),beyond5=int(off.offset_ms.abs().gt(5).sum()),fast5=int(off.offset_ms.lt(-5).sum()),slow5=int(off.offset_ms.gt(5).sum()),risk_at_least3=int(off.risk_to_median.ge(3).sum()),early_majority=int(off.early_legal_pct.gt(50).sum()),championship_share_pct=100*model['var_comp']['comp_year']/total,fixed_share_pct=100*fixed/total,variance_ratio=model['var_comp']['comp_year']/fixed)
    raw=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False);raw['rt_ms']=1000*pd.to_numeric(raw.rt,errors='coerce');v=raw[raw.ruling.eq('valid')&raw.rt_ms.between(100,300)].copy()
    comparisons=[]
    for label,g in [('all',v),('men_R1_100m',v[v.sex.eq('M')&v['round'].eq('R1')&v.event.eq('100m')])]:
        a=g[g.championship.eq('WCH2022')].rt_ms;b=g[g.championship.eq('WCH2025')].rt_ms
        comparisons.append(dict(sample=label,fast_median_ms=a.median(),slow_n=len(b),slow_min_ms=b.min(),slow_readings_above_fast_median=int(b.gt(a.median()).sum())))
    pd.DataFrame(comparisons).to_csv(dest/'median_ranks.csv',index=False)
    fits=[];limits=[]
    for c,g in v.groupby('championship',sort=True):
        row=dict(championship=c)
        for sex,code in [('M','men'),('W','women')]:
            z=g[g.sex.eq(sex)];f=R.fit_family(z.rt_ms.to_numpy()/1000,'exgauss',.1,.3)
            q=1000*R.quantile('exgauss',f.params,.001);row[code+'_limit_ms']=q;row[code+'_starts']=len(z)
            fits.append(dict(championship=c,sex=sex,limit_ms=q,**f.as_dict()))
        row['gap_ms']=row['women_limit_ms']-row['men_limit_ms'];limits.append(row)
    table=pd.DataFrame(limits);table.to_csv(dest/'sex_limits.csv',index=False)
    (dest/'point_fits.json').write_text(json.dumps(fits,indent=2,default=lambda x:x.item())+'\n')
    counts.update(women_gap_at_least12=int(table.gap_ms.ge(12).sum()),women_gap_reversed=int(table.gap_ms.lt(0).sum()),women_limit_min=table.women_limit_ms.min(),women_limit_max=table.women_limit_ms.max())
    rules=pd.read_csv(ROOT/'data/literature/rule_changes.csv');inv=pd.read_csv(ROOT/'data/literature/inventory.csv');rules=rules.merge(inv[['study_id','design_classes']],on='study_id',validate='many_to_one')
    rules[['finding_id','design_classes','reported_direction']].to_csv(dest/'rule_change_designs.csv',index=False)
    counts.update(rule_findings=len(rules),rule_findings_era=int(rules.design_classes.str.split(';').map(lambda x:'E' in x).sum()),rule_findings_within=int(rules.design_classes.str.split(';').map(lambda x:'W' in x).sum()))
    (dest/'summary.json').write_text(json.dumps(counts,indent=2)+'\n');print(json.dumps(counts),flush=True)
if __name__=='__main__':main()
