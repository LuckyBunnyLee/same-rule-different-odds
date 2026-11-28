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
cfg=load_json(ROOT/'CONFIG-c.json');line=pd.read_csv(OUT/'line-results-c.csv');champ=pd.read_csv(OUT/'championship-results-c.csv');record=pd.read_csv(OUT/'record-settings.csv');settings=pd.read_csv(ROOT/'settings.csv')
null_line=line[line.shift_ms.eq(0)].copy().rename(columns={'row_id':'source_row_id'});null_champ=champ[champ.shift_ms.eq(0)].copy().rename(columns={'row_id':'source_row_id'})
kk=null_champ.alarm_count.to_numpy(dtype=int);nn=cfg['replications'];alpha=.05/cfg['mc_simultaneous_cells']
null_champ['any_alarm_simultaneous_upper']=np.where(kk==nn,1,special.betaincinv(kk+1,np.maximum(nn-kk,1),1-alpha))
null_champ['any_alarm_simultaneous_upper_4dp']=[f'{v:.4f}' for v in null_champ.any_alarm_simultaneous_upper]
save_csv(OUT/'null-lines-c.csv',null_line);save_csv(OUT/'null-championships-c.csv',null_champ)
averages=[];detect=[]
for (scheme,setting),g in null_champ.groupby(['scheme','setting']):
    p=float(g.any_alarm_p.mean());se=float(np.sqrt(np.sum(g.any_alarm_p*(1-g.any_alarm_p))/(len(g)**2*cfg['replications'])))
    averages.append(dict(scheme=scheme,setting=setting,championships=len(g),mean_any_alarm_p=p,mc_se=se,mc_lo=max(0,p-1.95996398454*se),mc_hi=min(1,p+1.95996398454*se),mc_lo_4dp=f'{max(0,p-1.95996398454*se):.4f}',mc_hi_4dp=f'{min(1,p+1.95996398454*se):.4f}',worst_championship_p=float(g.any_alarm_p.max()),worst_championship_upper=float(g.any_alarm_hi.max()),worst_championship_sim_upper=float(g.any_alarm_simultaneous_upper.max()),expected_tests_per_championship=float(g.expected_alarm_lines.mean())))
for (scheme,setting,shift),g in line.groupby(['scheme','setting','shift_ms']):
    by=g.groupby('championship')[['alarm_p','day1_p']].mean()
    detect.append(dict(scheme=scheme,setting=setting,shift_ms=shift,mean_line_p_championship_equal=float(by.alarm_p.mean()),day1_p_championship_equal=float(by.day1_p.mean()),mean_line_p_line_equal=float(g.alarm_p.mean()),day1_p_line_equal=float(g.day1_p.mean()),minimum_line_day1_p=float(g.day1_p.min()),maximum_line_day1_p=float(g.day1_p.max())))
average=save_csv(OUT/'null-averages-c.csv',averages);detection=save_csv(OUT/'detection-averages-c.csv',detect)
small=line[line.shift_ms.ne(0)&line.shift_ms.abs().lt(10)].copy().rename(columns={'row_id':'source_row_id'});save_csv(OUT/'small-shift-lines-c.csv',small)
small_c=champ[champ.shift_ms.ne(0)&champ.shift_ms.abs().lt(10)].copy().rename(columns={'row_id':'source_row_id'});save_csv(OUT/'small-shift-championships-c.csv',small_c)
grid=[]
for s in settings.to_dict('records'):
    z=average[average.setting.eq(s['setting'])];q=detection[detection.setting.eq(s['setting'])&detection.shift_ms.abs().isin([15,20])];c=null_champ[null_champ.setting.eq(s['setting'])];train=c[c.championship.isin(cfg['training'])]
    rec=record[record.setting.eq(s['setting'])].iloc[0]
    row=dict(s,point_eligible=bool(z.worst_championship_p.max()<=.05),conservative_eligible=bool(z.worst_championship_sim_upper.max()<=.05),mean_only_eligible=bool(z.mean_any_alarm_p.max()<=.05),worst_null_p=float(z.worst_championship_p.max()),worst_null_upper=float(z.worst_championship_sim_upper.max()),best_detection_score=float(q.day1_p_championship_equal.min()),day1_15_min=float(q[q.shift_ms.abs().eq(15)].day1_p_championship_equal.min()),day1_15_max=float(q[q.shift_ms.abs().eq(15)].day1_p_championship_equal.max()),day1_20_min=float(q[q.shift_ms.abs().eq(20)].day1_p_championship_equal.min()),day1_20_max=float(q[q.shift_ms.abs().eq(20)].day1_p_championship_equal.max()),training_null_upper=float(train.any_alarm_simultaneous_upper.max()),training_point_null_max=float(train.any_alarm_p.max()))
    for scheme in cfg['schemes']:
        v=z[z.scheme.eq(scheme)].iloc[0]
        for col in ['mean_any_alarm_p','worst_championship_p','worst_championship_upper','worst_championship_sim_upper','expected_tests_per_championship']:row[scheme+'_'+col]=float(v[col])
    for col in ['six_shifted_detected','six_shifted_first_day','eugene_cleared','new_legal_flags','reviews','test_new_legal_flags','test_cleared_fs','test_reviews','test_alarms','training_new_legal_flags','training_cleared_fs','training_reviews']:row[col]=int(rec[col])
    grid.append(row)
grid=pd.DataFrame(grid);eligible=grid[grid.conservative_eligible].sort_values(['best_detection_score','worst_null_upper','N','T','confidence'],ascending=[False,True,False,False,False]);assert len(eligible),'No conservative setting: extend the stated grid before proceeding.'
best=eligible.iloc[0];save_csv(OUT/'grid-calibration-c.csv',grid);save_csv(OUT/'eligible-settings-c.csv',grid[grid.point_eligible]);save_csv(OUT/'conservative-settings-c.csv',eligible)
lead=[]
for role,setting in [('printed',settings[settings.printed].setting.iloc[0]),('frozen',settings[settings.frozen].setting.iloc[0]),('best_calibrated',best.setting)]:
    row=grid[grid.setting.eq(setting)].iloc[0].to_dict();row['role']=role;lead.append(row)
save_csv(OUT/'lead-table-c.csv',lead)

# Retrospective training-only choice, with later record outcomes excluded from the choice.
training=grid[['setting','N','T','confidence','training_null_upper','training_new_legal_flags','eugene_cleared']].copy()
save_csv(OUT/'training-selection-input-c.csv',training)
locks=[]
for family,conf in [('extended_all',None),('extended_95',.95),('extended_99',.99)]:
    pool=training[training.training_null_upper.le(.05)&training.training_new_legal_flags.eq(0)]
    if conf is not None:pool=pool[pool.confidence.eq(conf)]
    if pool.empty:locks.append(dict(family=family,selected='',eligible_settings=0));continue
    chosen=pool.sort_values(['eugene_cleared','T','N','confidence'],ascending=False).iloc[0]
    locks.append(dict(family=family,selected=chosen.setting,eligible_settings=len(pool),N=int(chosen.N),T=int(chosen['T']),confidence=float(chosen.confidence),training_eugene_cleared=int(chosen.eugene_cleared),training_null_upper=float(chosen.training_null_upper)))
selection=save_csv(OUT/'training-selection-lock-c.csv',locks)
future=[]
for lock in locks:
    if not lock['selected']:continue
    rec=record[record.setting.eq(lock['selected'])].iloc[0];row=dict(lock)
    for key in ['test_new_legal_flags','test_cleared_fs','test_reviews','test_alarms']:row[key]=int(rec[key])
    future.append(row)
save_csv(OUT/'frozen-selection-test-c.csv',future)
save_json(OUT/'grid-selection-c.json',dict(row_id='SELECTION001',passed=True,best_setting=best.setting,point_eligible=int(grid.point_eligible.sum()),conservatively_eligible=int(grid.conservative_eligible.sum()),mean_only_eligible=int(grid.mean_only_eligible.sum()),criterion=cfg['best_criterion'],family_error_criterion=cfg['calibrated_criterion'],scope='All-grid eligibility is calibrated on all nine championships as requested and is retrospective. Training-only selection uses only the saved training columns, but the pooled null generator includes all nine championships; therefore this extension is not a pristine held-out validation. The original frozen 15/15/95% protocol is reported separately unchanged.'))
with (ROOT/('PROGRESS-'+Path(__file__).stem+'.md')).open('x',encoding='utf-8') as f:f.write(f'\nWhole-championship calibration complete: {int(grid.point_eligible.sum())} grid settings meet the point-estimate cap in every championship under both schemes; {int(grid.conservative_eligible.sum())} meet the conservative exact-upper-bound cap. Best detection compromise: {best.setting}. Training-only selection and later-record outcomes saved with the pooled-generator caveat.\n')
print('Best',best.setting,'point eligible',int(grid.point_eligible.sum()),'conservative',int(grid.conservative_eligible.sum()))
print(pd.DataFrame(lead)[['role','setting','worst_null_p','worst_null_upper','day1_15_min','day1_20_min','eugene_cleared','six_shifted_detected']].to_string(index=False))
