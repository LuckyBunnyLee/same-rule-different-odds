"""Execute the lead's four definition questions, independently of seat summaries."""
from pathlib import Path
import os,sys,json,csv
import numpy as np,pandas as pd
from scipy import stats
P=Path(os.environ['AF_REPO_ROOT']);O=Path(os.environ['AF_REPRO_OUTPUT'])
D=Path(__file__).resolve().parent/'definitions';D.mkdir(exist_ok=False)
sys.path.insert(0,str(P/'src'));import day_rule as rule
raw=list(csv.DictReader((P/'data/starts.csv').open(encoding='utf-8')))
targets=['WCH2017','WCH2019','OG2020','WCH2022','WCH2023','WIC2024','OG2024','WIC2025','WCH2025']
prepared,_=rule.prepare(raw,targets);timeline,alarms=rule.replay(prepared,targets,25,10)
rows=[]
for r in timeline:
    if not r['active'] or not np.isfinite(r['reading_ms']):continue
    lo=min(100,r['review_low_ms']);hi=max(100,r['review_high_ms'])
    if not lo<=r['reading_ms']<=hi:continue
    rows.append({k:r[k] for k in ['championship','line','start_id','event','sex','round','date','reading_ms','ruling','limit_ms','review_low_ms','review_high_ms']}|dict(review_only_low_ms=lo,review_only_high_ms=hi,recorded_timing_flag=r['ruling']=='FS' and r['reading_ms']<100,recorded_legal=r['ruling']=='valid' and 100<=r['reading_ms']<=300))
d=pd.DataFrame(rows);d.to_csv(D/'review-only-readings.csv',index=False,float_format='%.15g')
summary=d.groupby(['championship','line'],as_index=False).agg(readings=('start_id','size'),flagged=('recorded_timing_flag','sum'),legal=('recorded_legal','sum'));summary['new_legal_flags']=0;summary.to_csv(D/'review-only-lines.csv',index=False)
starts=pd.DataFrame(raw);starts['rt_ms']=pd.to_numeric(starts.rt,errors='coerce')*1000
offset=pd.read_csv(O/'model/offsets.csv');s=starts.merge(offset[['championship','offset_ms']],on='championship');bad=s[s.ruling.eq('valid')&s.rt_ms.ge(100)&s.rt_ms.lt(100+s.offset_ms)]
bad[['championship','start_id','event','sex','round','rt_ms','offset_ms']].to_csv(D/'championship-rho-zero-new-flags.csv',index=False,float_format='%.15g')
coverage=[]
for label,path,col in [('force_traces',P/'data/lanes/rt_waveform_lanes.csv','race_id'),('start_records',P/'data/derived/rt_waveform.csv','race_id'),('hold_analysis',O/'model/hold_rows.csv','race_id'),('hold_audio',P/'data/derived/foreperiods.csv','race_id')]:
    a=pd.read_csv(path)
    if label=='hold_audio':a=a[a.foreperiod_s.notna()&a.attempt_status.eq('valid')]
    for c,g in a.groupby(a[col].str.split('-').str[0]):coverage.append(dict(sample=label,championship=c,rows=len(g),races=g.race_id.nunique()))
pd.DataFrame(coverage).to_csv(D/'hold-coverage.csv',index=False)
ref=json.loads((O/'model/reference.json').read_text())['M_exgauss']['params']
F=lambda x:stats.exponnorm.cdf(np.asarray(x)/1000,ref['tau']/ref['sigma'],loc=ref['mu'],scale=ref['sigma'])
den=np.median(F(100-offset.offset_ms.to_numpy()));e=offset[offset.championship.eq('WCH2022')].offset_ms.iloc[0]
shifts=pd.read_csv(O/'line_shifts/all26.csv');out=[]
for label,alpha in [('championship',e)]+[(r.line,r.shift_ms) for r in shifts[shifts.championship.eq('WCH2022')].itertuples()]:
    for rho in [0,.25,.5,.75,1]:
        prob=float(F(100-alpha)-F(100-rho*alpha))
        out.append(dict(offset_source=label,alpha_ms=alpha,rho=rho,legitimate_wrong_flags_per1000=prob*1000,median_championship_per1000=1000*den,multiple_of_median=prob/den))
pd.DataFrame(out).to_csv(D/'eugene-odds-by-offset.csv',index=False,float_format='%.15g')
result=dict(review_only_flagged=int(d.recorded_timing_flag.sum()),review_only_legal=int(d.recorded_legal.sum()),review_only_total=len(d),new_flags=len(bad),hold_championships=pd.DataFrame(coverage).groupby('sample').championship.nunique().to_dict())
(D/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result));print(summary.to_string(index=False));print(pd.DataFrame(out).query('rho in [0.5,0.75]').to_string(index=False))
