import os
from pathlib import Path
from pathlib import Path
import os,sys
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
OUT=ROOT/sys.argv[1];os.environ['ALARM_OUTPUT_DIR']=str(OUT)
import runtime_guard
from alarm_engine_b import *
cfg,lines,races=read_design();settings=pd.read_csv(ROOT/'settings.csv');B=cfg['replications'];S=len(settings);rows=[];avg_values={}
for scheme in cfg['schemes']:
 for champ in cfg['championships']:
    locals=[]
    for item in [x for x in lines if x['championship']==champ]:
        f=np.load(OUT/('prefixes-c' if scheme=='pooled_whole_race' else 'prefixes')/(scheme+'-'+item['line_id']+'.npz'));first=f['first'][:,:,0];prefix=f['prefix'];times=np.array([r['timetable_no'] for r in item['races']]);global_first=np.where(first>=0,times[np.maximum(first,0)],100000)
        est=np.take_along_axis(prefix[:,:,0],np.maximum(first,0),axis=1);locals.append((global_first,np.abs(est)))
    times=np.stack([a for a,b in locals],axis=2);estimates=np.stack([b for a,b in locals],axis=2);winner=times.argmin(axis=2);global_first=times.min(axis=2);chosen=np.take_along_axis(estimates,winner[:,:,None],axis=2)[:,:,0]
    for s,setting in settings.iterrows():
        fired=global_first[:,s]<100000;values=chosen[fired,s];pooled=np.concatenate([z[:,s][t[:,s]<100000] for t,z in locals])
        rows.append(dict(scheme=scheme,setting=setting.setting,championship=champ,alarms_simulations=int(fired.sum()),median_abs_first_champ_alarm_ms=float(np.median(values)) if len(values) else np.nan,median_abs_any_line_alarm_ms=float(np.median(pooled)) if len(pooled) else np.nan))
        avg_values.setdefault((scheme,setting.setting),[]).append(values)
save_csv(OUT/'null-alarm-estimates-championship-c.csv',rows)
save_csv(OUT/'null-alarm-estimates-average-c.csv',[dict(scheme=k[0],setting=k[1],median_abs_first_champ_alarm_ms=float(np.median(np.concatenate(v))) if sum(map(len,v)) else np.nan,conditional_champ_alarm_samples=sum(map(len,v))) for k,v in avg_values.items()])
line=pd.read_csv(OUT/'line-results-c.csv');champ=pd.read_csv(OUT/'championship-results-c.csv');det=pd.read_csv(OUT/'detection-averages-c.csv');lead=pd.read_csv(OUT/'lead-table-c.csv');summary=[]
for role in lead.to_dict('records'):
 for magnitude in [2.5,5,7.5,10,15,20,30]:
    a=det[det.setting.eq(role['setting'])&det.shift_ms.abs().eq(magnitude)];c=champ[champ.setting.eq(role['setting'])&champ.shift_ms.abs().eq(magnitude)].groupby(['scheme','shift_ms']).any_alarm_p.mean()
    summary.append(dict(role=role['role'],setting=role['setting'],magnitude_ms=magnitude,day1_detection_min=float(a.day1_p_championship_equal.min()),day1_detection_max=float(a.day1_p_championship_equal.max()),end_detection_min=float(a.mean_line_p_championship_equal.min()),end_detection_max=float(a.mean_line_p_championship_equal.max()),any_champ_alarm_mean_min=float(c.min()),any_champ_alarm_mean_max=float(c.max()),minimum_single_line_day1=float(a.minimum_line_day1_p.min())))
save_csv(OUT/'lead-shift-summary-c.csv',summary)
design=pd.read_csv(OUT/'line-design.csv');dataset=[dict(row_id='DATASET001',championships=len(cfg['championships']),start_lines=len(lines),races=len(races),returning_starts=sum(len(x['values']) for x in lines),recorded_starts=sum(r['all_starts'] for r in races),replications_per_line_scheme=B,settings=len(settings),shifts=len(cfg['shifts_ms']),schemes=len(cfg['schemes']),base_simulated_championships_per_scheme=len(cfg['championships'])*B,individual_probability_interval_confidence=.95,simultaneous_upper_alpha=.05/cfg['mc_simultaneous_cells'] if 'mc_simultaneous_cells' in cfg else .05/576,pooled_recenter_min_ms=float(design[design.scheme.eq('pooled_whole_race')].pooled_target_recenter_ms.min()),pooled_recenter_max_ms=float(design[design.scheme.eq('pooled_whole_race')].pooled_target_recenter_ms.max()))]
save_csv(OUT/'dataset-summary-c.csv',dataset)
print('Supplementary null-estimate and shift tables complete.')
