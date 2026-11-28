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
lead=pd.read_csv(OUT/'lead-table-c.csv');grid=pd.read_csv(OUT/'grid-calibration-c.csv');dates=pd.read_csv(OUT/'record-six-shifted-lines.csv');line=pd.read_csv(OUT/'line-results-c.csv');shift=pd.read_csv(OUT/'lead-shift-summary-c.csv');cost=pd.read_csv(OUT/'cost-averages-c.csv');est=pd.read_csv(OUT/'null-alarm-estimates-average-c.csv')
eligible=[]
for r in grid[grid.point_eligible].to_dict('records'):
    d=dates[dates.setting.eq(r['setting'])].copy();r['alarm_dates']='; '.join(x.championship+'/'+x.line+':'+(x.alarm_date if x.alarm_fired else 'none') for x in d.fillna('').itertuples());r['record_date_rows']=';'.join(d.row_id);r['calibration_source_row']=r.pop('row_id');eligible.append(r)
save_csv(OUT/'report-eligible.csv',eligible)
role_shift=[]
for row in shift.to_dict('records'):
    g=line[line.setting.eq(row['setting'])&line.shift_ms.abs().eq(row['magnitude_ms'])];row['shift_source_row']=row.pop('row_id')
    for field in ['median_returning_starts_at_alarm','median_all_starts_at_alarm','median_line_races_at_alarm']:
        row[field+'_min']=float(g[field].min());row[field+'_max']=float(g[field].max())
    role_shift.append(row)
save_csv(OUT/'report-shifts.csv',role_shift)
nullgrid=[]
for row in grid[grid.paper_grid].to_dict('records'):
    e=est[est.setting.eq(row['setting'])];row['first_alarm_median_abs_min_ms']=float(e.median_abs_first_champ_alarm_ms.min());row['first_alarm_median_abs_max_ms']=float(e.median_abs_first_champ_alarm_ms.max());row['calibration_source_row']=row.pop('row_id');nullgrid.append(row)
save_csv(OUT/'report-paper-grid.csv',nullgrid)
selected=[]
for role in lead.to_dict('records'):
    g=cost[cost.setting.eq(role['setting'])].copy();g['role']=role['role'];g=g.rename(columns={'row_id':'cost_source_row'});selected.extend(g.to_dict('records'))
save_csv(OUT/'report-costs.csv',selected)
main_dates=[]
for role in lead.to_dict('records'):
    g=dates[dates.setting.eq(role['setting'])].copy();g['role']=role['role'];g=g.rename(columns={'row_id':'source_row_id'});main_dates.extend(g.to_dict('records'))
save_csv(OUT/'report-lead-dates.csv',main_dates)
# Sensitivity comparison keeps both generators visible; no overwritten result.
old=pd.read_csv(OUT/'lead-table-b.csv');sensitivity=[]
for r in lead.to_dict('records'):
    z=old[old.role.eq(r['role'])].iloc[0]
    sensitivity.append(dict(role=r['role'],setting=r['setting'],literal_pooled_mean_null=r['pooled_whole_race_mean_any_alarm_p'],recentered_pooled_mean_null=float(z.pooled_whole_race_mean_any_alarm_p),literal_worst_null=r['worst_null_p'],recentered_worst_null=float(z.worst_null_p),literal_day1_15_min=r['day1_15_min'],recentered_day1_15_min=float(z.day1_15_min),literal_day1_20_min=r['day1_20_min'],recentered_day1_20_min=float(z.day1_20_min)))
save_csv(OUT/'pool-centering-sensitivity.csv',sensitivity)
print('Report tables complete.')
