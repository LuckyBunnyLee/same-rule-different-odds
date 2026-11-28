"""Manuscript selectors on regenerated operating, attribution and alarm tables."""
from pathlib import Path
import os,csv,json
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def read(p):
 with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def run():
 rows=[]
 def add(key,value,source):rows.append(dict(metric='af4e.'+key,value=float(value),source=source,scope='executed operating-range and final-text selector'))
 op=read(OUT/'operating_range/metrics.csv')
 for r in op:
  if '.strict.first_loss.'in r['metric']or '.design.response_step.'in r['metric']:
   add(r['metric']+'.percent',100*float(r['value']),r['source']+'; multiply share by 100')
 summary=json.loads((OUT/'athletes/distributions/summary_c.json').read_text())
 add('matched_starts',summary['histogram']['n_pairs'],'athletes/distributions/summary_c.json#histogram/n_pairs')
 later={'WCH2023','WIC2024','OG2024','WIC2025','WCH2025'}
 record=read(OUT/'af_alarm/work/dependence/report-001/record-line-check.csv')
 for setting,key in [('C95_N015_T15','15_15'),('C95_N025_T10','25_10')]:
  a=[r for r in record if r['setting']==setting and r['championship']in later]
  assert len({(r['championship'],r['line'])for r in a})==len(a)
  shifted=[r for r in a if abs(float(r['shift_ms']))>10]
  other=[r for r in a if abs(float(r['shift_ms']))<=10]
  src='af_alarm/work/dependence/report-001/record-line-check.csv#'+','.join(r['row_id']for r in a)
  for label,value in [('later_lines',len(a)),('later_shifted',len(shifted)),('later_others',len(other)),('later_shifted_alarmed',sum(r['alarm_fired']=='True'for r in shifted)),('later_other_alarms',sum(r['alarm_fired']=='True'for r in other))]:add(key+'.'+label,value,src)
 regrets=read(OUT/'af_attribution/work/regret_base.csv')
 for setting in ['15_15','25_10']:
  for rule in ['day','review','alarm_test']:
   a=[r for r in regrets if r['scope']=='nine'and r['rule']==rule+'_'+setting and float(r['kappa'])==.5 and r['early']=='uniform20'and float(r['sd'])==2 and float(r['a'])==1 and float(r['w'])==0]
   assert len(a)==1
   r=a[0];add(setting+'.base_worst_total.'+rule,r['worst_E'],'af_attribution/work/regret_base.csv#'+r['row_id']+'/worst_E')
 robust=read(OUT/'af_attribution/work/robust_over_all_dials.csv')
 for setting in ['15_15','25_10']:
  a=[r for r in robust if r['scope']=='nine'and r['rule']=='alarm_test_'+setting];assert len(a)==1
  r=a[0];add(setting+'.worst_regret.alarm_test',r['maximum_regret_over_all_dials'],'af_attribution/work/robust_over_all_dials.csv#'+r['row_id']+'/maximum_regret_over_all_dials')
 # Keep source-row witnesses for the only purpose-reading early-passing increases.
 values=read(OUT/'operating_range/values.csv');target=next(r for r in values if r['setting']=='25_10'and r['quantity']=='purpose.either_kind_increased'and r['rule']=='alarm_test')
 witnesses=[r for r in read(OUT/'operating_range/witnesses.csv')if r['result_row']==target['row_id']]
 by={r['source_row']:r for r in witnesses};assert len(by)==3
 for source,r in sorted(by.items()):
  for col in ['sd','a','w','early_share_delta','wrong_flag_delta']:
   add('case.'+source+'.'+col,r[col],'operating_range/witnesses.csv#'+target['row_id']+'/'+source+'/'+col)
  add('case.'+source+'.early_percentage_points',100*float(r['early_share_delta']),'operating_range/witnesses.csv#'+target['row_id']+'/'+source+'/early_share_delta-times-100')
 return rows
