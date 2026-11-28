import os
from pathlib import Path
from pathlib import Path
import os,sys,json
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
OUT=ROOT/sys.argv[1];os.environ['ALARM_OUTPUT_DIR']=str(OUT)
import runtime_guard
from alarm_engine_b import *
cfg,lines,_=read_design();settings=pd.read_csv(ROOT/'settings.csv');B=cfg['replications'];shifts=np.array(cfg['shifts_ms'],float);design=pd.read_csv(OUT/'line-design.csv');newrows=[];newchamps=[];cache=OUT/'prefixes-c';cache.mkdir()
for champ in cfg['championships']:
    union=np.zeros((B,len(settings),len(shifts)),bool);counts=np.zeros_like(union,dtype=np.int16)
    for item in [x for x in lines if x['championship']==champ]:
        f=np.load(OUT/'prefixes'/('pooled_whole_race-'+item['line_id']+'.npz'));center=float(design[design.scheme.eq('pooled_whole_race')&design.line_id.eq(item['line_id'])].pooled_target_recenter_ms.iloc[0]);prefix=f['prefix']+center
        first=first_alarms(prefix,item['cumulative'],settings.N.to_numpy(np.int64),settings['T'].to_numpy(float),(settings.confidence.to_numpy()>.97).astype(np.int64),shifts)
        union|=first>=0;counts+=(first>=0);newrows.extend(summarize_case(item,prefix,first,settings,shifts,'pooled_whole_race'))
        save_npz(cache/('pooled_whole_race-'+item['line_id']+'.npz'),prefix=prefix,first=first,cumulative=item['cumulative'],shifts=shifts)
    for s,setting in settings.iterrows():
        for d,shift in enumerate(shifts):newchamps.append(dict(scheme='pooled_whole_race',setting=setting.setting,N=int(setting.N),T=int(setting['T']),confidence=float(setting.confidence),shift_ms=float(shift),championship=champ,replications=B,alarm_count=int(union[:,s,d].sum()),expected_alarm_lines=float(counts[:,s,d].mean())))
own=pd.read_csv(OUT/'line-results.csv');own=own[own.scheme.eq('own_permutation')].drop(columns='row_id');line=pd.DataFrame(newrows);intervals(line,'alarm_count',B,'alarm');intervals(line,'day1_count',B,'day1');save_csv(OUT/'line-results-c.csv',pd.concat([own,line],ignore_index=True))
ownc=pd.read_csv(OUT/'championship-results.csv');ownc=ownc[ownc.scheme.eq('own_permutation')].drop(columns='row_id');champ=pd.DataFrame(newchamps);intervals(champ,'alarm_count',B,'any_alarm');save_csv(OUT/'championship-results-c.csv',pd.concat([ownc,champ],ignore_index=True))
save_json(OUT/'literal-pool-method.json',dict(row_id='POOLMETHOD001',passed=True,primary='Whole source races matched by returning-start count, using source-line-centered residuals without any further target-design recentering. Same 20,000 block draws as the sensitivity; the removed centering constant is added back exactly.',sensitivity='Original line-results.csv and championship-results.csv retain the target-design-recentered pooled scheme; line-design.csv records each correction. Main -c files use the literal pooled recipe.',target_design_median_min_ms=float(design[design.scheme.eq('pooled_whole_race')].pooled_target_recenter_ms.min()),target_design_median_max_ms=float(design[design.scheme.eq('pooled_whole_race')].pooled_target_recenter_ms.max()),interpretation='No true physical shift is added. Count matching can change the pooled target-design median; the extra-recentered sensitivity separates that effect from repeated testing.'))
print('Literal pooled race resampling tables complete.')
