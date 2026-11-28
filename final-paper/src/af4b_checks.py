"""Execute the final short paper's added selectors on fresh stage outputs."""
from pathlib import Path
import os,csv,json
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def run():
 dest=OUT/'final_short_checks';dest.mkdir(exist_ok=False);rows=[]
 def add(key,value,source):rows.append(dict(metric='af4b.'+key,value=float(value),source=source,scope='executed final short-text claim'))
 force=pd.read_csv(OUT/'model/force_trace_medians_and_intervals.csv');assert len(force)==5 and force.championship.nunique()==5
 assert np.all(force.detection_position_median_ms<0)
 for r in force.itertuples():add('force_ahead_'+r.championship,-r.detection_position_median_ms,'model/force_trace_medians_and_intervals.csv#'+r.championship+'/minus-detection_position_median_ms')
 add('force_championships',len(force),'model/force_trace_medians_and_intervals.csv#unique-championships')
 alarms=pd.read_csv(OUT/'af_alarm/work/results/strict-frozen-test-alarms.csv')
 alarms=alarms[alarms.family.eq('paper_grid')]
 shifts=pd.read_csv(OUT/'line_shifts/outdoor24.csv');line_names={'straight100':'100m_line','straight110H':'110mH_line','bend200':'200m_line'}
 unexpected=0;alarm_rows=[]
 for r in alarms.itertuples():
  q=shifts[shifts.championship.eq(r.championship)&shifts.line.eq(line_names[r.line])];assert len(q)==1
  shift=float(q.shift_ms.iloc[0]);unexpected+=abs(shift)<=10
  alarm_rows.append(dict(championship=r.championship,line=r.line,shift_ms=shift,over_10_ms=abs(shift)>10))
 pd.DataFrame(alarm_rows).to_csv(dest/'frozen_alarms.csv',index=False)
 add('frozen_unexpected_alarms',unexpected,'final_short_checks/frozen_alarms.csv#count-alarms-at-lines-with-absolute-shift-at-most-10-ms')
 exports=[]
 for variant,a in [('base',1),('sensitivity',0)]:
  frame=pd.read_csv(OUT/('af_attribution/work/frontier_'+variant+'-b.csv'),float_precision='round_trip')
  z=frame[frame.scope.eq('nine')&frame.early.eq('uniform20')&frame.sd.eq(2)&frame.a.eq(a)&frame.w.eq(0)].set_index('rule')
  assert z.index.is_unique
  for family in ['day','review','alarm_test']:
   frozen=z.loc[family+'_15_15'];printed=z.loc[family+'_25_10'];same=round(100*frozen.M)==round(100*printed.M)
   assert same,(family,variant,frozen.M,printed.M)
   source='af_attribution/work/frontier_'+variant+'-b.csv#'+frozen.row_id
   add(family+'_'+variant+'_wrong',frozen.W,source+'/W')
   add(family+'_'+variant+'_early_pct',100*frozen.M,source+'/M-times-100')
   exports.append(dict(rule=family,review_variant=variant,frozen_row=frozen.row_id,printed_row=printed.row_id,frozen_wrong=frozen.W,frozen_early_pct=100*frozen.M,printed_early_pct=100*printed.M,same_printed_percent=same))
 add('frozen_rule_answers',len({r['rule']for r in exports}),'final_short_checks/frozen_rules.csv#unique-rules')
 pd.DataFrame(exports).to_csv(dest/'frozen_rules.csv',index=False)
 medal=pd.read_csv(OUT/'finishing/medal_deterministic_candidate_probabilities.csv');z=medal[medal.metric.eq('winner')&medal.at_least.eq(3)].iloc[0]
 assert z.candidate_finals==3 and z.probability==z.all_candidates_change_probability
 add('joint_winners_probability',z.probability,'finishing/medal_deterministic_candidate_probabilities.csv#winner/at_least=3/probability')
 add('joint_winners_count',z.candidate_finals,'finishing/medal_deterministic_candidate_probabilities.csv#winner/candidate_finals')
 checks=json.loads((OUT/'limit_bootstrap/validation.json').read_text());assert checks['passed']and checks['independent_check_passed']and checks['attempted_fits']==36000
 pd.DataFrame(rows).to_csv(dest/'metrics.csv',index=False)
 with(dest/'validation.json').open('x',encoding='utf-8')as f:json.dump(dict(passed=True,force_championships=force.championship.tolist(),detector_ahead_at_each=True,frozen_percentages_match=True,bootstrap=checks),f,indent=2);f.write('\n')
 return rows
