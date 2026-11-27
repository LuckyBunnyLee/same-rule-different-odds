from pathlib import Path
import os,json,importlib
import numpy as np
import pandas as pd
import policy_integrals as B
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    raw=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False);raw['rt_ms']=pd.to_numeric(raw.rt,errors='coerce')*1000
    keep=(((raw.ruling=='valid')&(raw.rt_ms>=100))|((raw.ruling=='FS')&(raw.rt_ms<100)))&np.isfinite(raw.rt_ms)&raw.athlete.ne('')
    d=raw[keep];keys=['athlete','sex','event','round']
    p=d[d.championship=='WCH2022'][keys+['rt_ms']].merge(d[d.championship=='WCH2025'][keys+['rt_ms']],on=keys,suffixes=('_eugene','_tokyo'))
    assert len(p)==152 and p.athlete.nunique()==87
    p.to_csv(OUT/'matched_readings.csv',index=False)
    probs=pd.read_csv(OUT/'model/probabilities.csv');primary=probs[probs.family=='exgauss'].copy()
    # The overview's released calibration dots are exact-offset plug-in rates,
    # distinct from the uncertainty-propagated medians retained in probabilities.csv.
    import rtdist as R
    reference=json.loads((OUT/'model/reference.json').read_text())['M_exgauss']['params']
    primary.loc[primary.policy.eq('P2'),'modeled_per_1000']=1000*R.cdf('exgauss',reference,.1)
    primary.to_csv(OUT/'model/primary_probabilities.csv',index=False)
    fs=raw[raw.ruling=='FS'].copy();fs['record_group']=np.select([fs.rt_ms.isna(),fs.rt_ms<0,fs.rt_ms.between(46,78),fs.rt_ms.between(93,99),fs.rt_ms>=100],['missing','before_gun','46_78','93_99','above_100'],default='other')
    fs.to_csv(OUT/'impact/tables/false_start_records.csv',index=False)
    e=fs[fs.record_group=='93_99'].copy();e['average_setting_ms']=e.rt_ms+18.4;e.to_csv(OUT/'impact/tables/translated_cases.csv',index=False)
    # Same event, sex, round controls, equal weights across other outdoor championships.
    r=pd.read_csv(ROOT/'data/derived/rt_athletes.csv');r['championship']=r.comp+r.year.astype(str);r['rt_ms']=1000*r.rt_s
    r=r[r.rt_ms.between(100,300)&~r.status.isin(['FS','DNS'])&r.year.ge(2015)&r.comp.ne('WIC')].copy()
    r['line']=r.event.map({'100m':'100m_line','100mH':'100m_line','110mH':'110mH_line','200m':'200m_stagger'})
    cells=['event','sex','round'];rows=[]
    for c in ['WCH2022','WCH2025']:
        other=r[r.championship!=c].groupby(cells+['championship']).rt_ms.mean().groupby(cells).mean().rename('reference_ms')
        z=r[r.championship==c].join(other,on=cells);z['difference_ms']=z.rt_ms-z.reference_ms
        for line,a in z.groupby('line'):rows.append(dict(championship=c,line=line,difference_ms=a.difference_ms.mean()))
    pd.DataFrame(rows).to_csv(OUT/'lanes/start_line_comparison.csv',index=False)
    model=json.loads((OUT/'model/model.json').read_text());ref=json.loads((OUT/'model/reference.json').read_text());off=pd.read_csv(OUT/'model/offsets.csv').set_index('championship')
    raw['composition_ms']=raw['round'].map(model['rounds'])+raw.event_type.map(model['events'])
    rows=[]
    for g in [5.,10.,1.645*model['u'],20.,25.]:
        wrong=0.;early=[]
        for c,a in raw.groupby('championship'):
            o=off.loc[c,'offset_ms'];early.append(100*(1-np.clip((100-g-o-80)/20,0,1)))
            for (sex,comp),cell in a.groupby(['sex','composition_ms']):wrong+=len(cell)*B.F(ref[sex+'_exgauss']['params'],100-g-o-comp)
        rows.append(dict(guard_ms=g,wrong_flags_per_championship=wrong/18,early_attempts_retained_pct=np.mean(early)))
    pd.DataFrame(rows).to_csv(OUT/'impact/tables/guard_sweep.csv',index=False)
    print('Figure input tables regenerated.',flush=True)
if __name__=='__main__':main()
