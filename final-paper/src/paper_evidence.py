"""Execute final-manuscript arithmetic from the completed numerical stages."""
from pathlib import Path
import os,csv,json,re,math,ast
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
FOLDERS={'attribution':'af_attribution/work','independent_attribution':'checks/af_attribution/work/results','alarm':'af_alarm/work/results','statistics':'af_statistics/work','wind_held_out':'af_wind_held_out/work','lane_validation':'af_lane_validation/work'}
cache={}
def frame(stage,file):
 key=(stage,file)
 if key not in cache:cache[key]=pd.read_csv(OUT/FOLDERS[stage]/file,keep_default_na=False,low_memory=False)
 return cache[key]
def field(stage,file,row,col):
 a=frame(stage,file)
 if row.isdigit():r=a.iloc[int(row)-1]
 else:
  z=a[a.row_id.eq(row)];assert len(z)==1,(file,row);r=z.iloc[0]
 return float(r[col])
def main():
 dest=OUT/'paper_evidence';dest.mkdir(exist_ok=False)
 metrics={r['metric']:r for r in csv.DictReader((OUT/'metrics.csv').open(encoding='utf-8'))};recipes=json.loads((ROOT/'data/paper_evidence.json').read_text());rows=[]
 from af4_checks import run as compact_checks
 short_metrics=compact_checks();rows.extend(short_metrics);metrics.update({r['metric']:r for r in short_metrics})
 from af4b_checks import run as final_checks
 final_metrics=final_checks();rows.extend(final_metrics);metrics.update({r['metric']:r for r in final_metrics})
 def calculate(q):
  key=q['metric'];formula=q['formula'];stage=q['stage'];op=q.get('op','');token=q['token']
  if key in metrics:
   value=float(metrics[key]['value'])
   if key=='offset_WCH2022':value=abs(value)
   return value,metrics[key]['source']
  refs=list(re.finditer(r'([\w-]+\.csv)#([^/\s]+)/([\w]+)',key))
  if refs:
   m=refs[0];s=stage if stage in FOLDERS else'independent_attribution'if m[1].startswith('item')else'attribution'
   value=field(s,m[1],m[2],m[3]);source=FOLDERS[s]+'/'+m[1]+'#'+m[2]+'/'+m[3]
   if 'abs('in key:value=abs(value)
   if key.startswith('.95 *'):value*=.95
   if ' * 100'in key or formula=='value*100':value*=100
   if ' / 3.8'in key:
    central=frame('attribution','published_thousandths_thresholds.csv');slope=float(central[central.parent_lane_slope_ms.eq(3.8)].parent_lane_slope_ms.iloc[0]);value/=slope
   return value,source
  th=frame('attribution','eugene_rho_thresholds.csv')
  if key=='medal-margin threshold 20ms':return .020,'medal_margins/margins.csv#declared-20ms-threshold'
  if key=='published 5 ms gap / 3 lanes':
   a=frame('attribution','published_thousandths_thresholds.csv').iloc[0];return float(a.published_gap_ms)/float(a.lane_gap),'af_attribution/work/published_thousandths_thresholds.csv#published_gap_ms/lane_gap (external margin input)'
  if key=='count(Eugene near-limit flags at 100m line)':return int(th.event.eq('100m').sum()),'af_attribution/work/eugene_rho_thresholds.csv#count-event-100m'
  if key=='max(new_legal_flags), rho in [0,1]; linear-limit endpoints suffice':
   a=pd.read_csv(OUT/'checks/af_attribution/work/corrected-record-counts.csv');return float(a.legal_readings_newly_flagged.max()),'checks/af_attribution/work/corrected-record-counts.csv#max-legal_readings_newly_flagged'
  if key in ['count(omitted rounds)','count(rounds)','sum(time_places)','count(raw_or_adjusted_cutoff_tie)']:
   a=frame('wind_held_out','excluded-rounds-a.csv')
   return (float(a.time_places.astype(float).sum())if key=='sum(time_places)'else int(a.reason.str.contains('raw_cutoff_tie|adjusted_cutoff_tie').sum())if key=='count(raw_or_adjusted_cutoff_tie)'else len(a)),FOLDERS['wind_held_out']+'/excluded-rounds-a.csv#'+key
  if key=='sum(recorded_timing_flags_sent_to_review)':
   a=pd.read_csv(OUT/'af_attribution/work/definitions/review-only-lines.csv');return float(a.flagged.sum()),'af_attribution/work/definitions/review-only-lines.csv#sum-flagged'
  if key=='C_profile_50.shift_ms - C_profile_10.shift_ms':return field('statistics','check_c-b.csv','C_profile_50','shift_ms')-field('statistics','check_c-b.csv','C_profile_10','shift_ms'),FOLDERS['statistics']+'/check_c-b.csv#profile-50-minus-10'
  if key=='count(FS outside Eugene with numeric reading)':
   a=pd.read_csv(ROOT/'data/starts.csv');rt=pd.to_numeric(a.rt,errors='coerce');return int((a.ruling.eq('FS')&a.championship.ne('WCH2022')&rt.notna()).sum()),'data/starts.csv#numeric-FS-outside-Eugene'
  if key=='min(lo)/max(hi) across the two source placements':
   a=frame('lane_validation','part1_predictions-v01.csv');a=a[a.model.eq('source')&a.line.eq('110mH_line')&a.speed.eq(343)];return float(a.lo.astype(float).min())if op=='min'else float(a.hi.astype(float).max()),FOLDERS['lane_validation']+'/part1_predictions-v01.csv#source/343/110mH_line/'+op
  if key=='min/max(-beta), family=100m':
   a=frame('wind_held_out','fold-models-a.csv');v=-a[a.family.eq('100m')].beta.astype(float);return float(v.min())if op=='min'else float(v.max()),FOLDERS['wind_held_out']+'/fold-models-a.csv#100m/-beta/'+op
  if key=='agreement * studies':return field('statistics','check_g.csv','G_summary','agreement')*field('statistics','check_g.csv','G_settings','studies'),FOLDERS['statistics']+'/check_g.csv#agreement-times-studies'
  if 'crossing / enclosing grid bracket'in key:
   a=frame('attribution','crossings_base.csv');a=a[a.scope.eq(q['cross_scope'])&a.rule.eq('day_25_10')];v=pd.to_numeric(a.stops_helping_interpolated,errors='coerce').dropna();lo=float(v.min());hi=float(v.max())
   value=math.floor((lo+1e-12)/.05)*.05 if op=='floor-min'else lo if op=='min'else math.ceil((hi-1e-12)/.05)*.05 if op=='ceil-max'else hi
   return value,FOLDERS['attribution']+'/crossings_base.csv#'+q['cross_scope']+'/'+op
  if key in ['sum(scenarios)','sum(alarm_test_scenarios)']:
   a=frame('attribution','minimax_sensitivity_summary.csv');a=a[a.rule.str.startswith('alarm_test_')]if key=='sum(alarm_test_scenarios)'else a;return float(a.scenarios.astype(float).sum()),FOLDERS['attribution']+'/minimax_sensitivity_summary.csv#'+key
  if key=='lane_gap * central lane slope':return float(json.loads((OUT/'medals/facts.json').read_text())['delay_ms']),'medals/facts.json#delay_ms'
  if key in ['force_traces/count_unique(championship)','hold_analysis/count_unique(championship)']:
   a=pd.read_csv(OUT/'af_attribution/work/definitions/hold-coverage.csv');return a[a['sample'].eq(key.split('/')[0])].championship.nunique(),'af_attribution/work/definitions/hold-coverage.csv#'+key
  raise ValueError(q)
 for key,q in recipes.items():
  value,source=calculate(q);assert np.isfinite(value),(key,q)
  rows.append(dict(metric=key,value=float(value),source=source,scope='executed final-text arithmetic'))
 # Equation 10: algebra for arbitrary signed parts and the no-cancellation simplex.
 gen=np.random.default_rng(20261128);parts=gen.uniform(.001,50,(10000,3));alpha=parts.sum(axis=1);rho=parts[:,2]/alpha;tau=(parts[:,1]+parts[:,2])/alpha
 assert np.all((rho>=0)&(tau>=rho)&(tau<=1));calls=(parts[:,0]+parts[:,1])/alpha;assert np.all(np.maximum(calls,tau)>=.5)
 strict=ast.parse((ROOT/'src/af_ports/attribution/evaluator_d.py').read_text(encoding='utf-8'))
 target=next(n.value for n in ast.walk(strict)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='T'for t in n.targets))
 assert ast.unparse(target)=="100 + alpha * (1 - rho) if standard == 'L' else 100 + alpha"
 times=ast.parse((ROOT/'src/af_ports/attribution/stage_times_a.py').read_text(encoding='utf-8'))
 assert any(isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='g'for t in n.targets)and ast.unparse(n.value)=='parent * share'for n in ast.walk(times))
 shares=pd.read_csv(OUT/'af_attribution/work/medal_share_summary.csv');assert np.max(abs(shares.effective_lane_slope_ms-shares.parent_lane_slope_ms*shares.share_in_times))<1e-12
 checks=[dict(check='Equation 10 shares and at-least-half identity',passed=True,draws=10000,minimum_maximum_share=float(np.maximum(calls,tau).min()),definition='alpha=e+d+p; rho=p/alpha; tau=(d+p)/alpha; signed parts remain algebraic, inequalities require nonopposing parts.')]
 review=pd.read_csv(OUT/'af_attribution/work/definitions/review-only-lines.csv')
 for label,col in [('review_only_flagged','flagged'),('review_only_legal','legal'),('review_only_new_flags','new_legal_flags')]:rows.append(dict(metric='af2.'+label,value=float(review[col].sum()),source='af_attribution/work/definitions/review-only-lines.csv#sum-'+col,scope='executed record count'))
 for rule,label in [('alarm_test_25_10','alarm_test_worst_total'),('day_25_10','moved_limit_worst_total')]:
  a=frame('attribution','robust_over_all_dials.csv');r=a[a.scope.eq('nine')&a.rule.eq(rule)];assert len(r)==1;rows.append(dict(metric='af2.'+label,value=float(r.maximum_E_over_all_dials.iloc[0]),source=FOLDERS['attribution']+'/robust_over_all_dials.csv#nine/'+rule+'/maximum_E_over_all_dials',scope='executed worst-case total, not regret'))
 from af3_paper import metrics_from_recipes
 rows.extend(metrics_from_recipes(metrics))
 from af4e_paper import run as operating_text_metrics
 rows.extend(operating_text_metrics())
 pd.DataFrame(rows).to_csv(dest/'metrics.csv',index=False,lineterminator='\n')
 (dest/'validation.json').write_text(json.dumps(dict(passed=True,metrics=len(rows),checks=checks),indent=2)+'\n');print(len(rows),'final-text evidence metrics; Equation 10 PASS')
if __name__=='__main__':main()
