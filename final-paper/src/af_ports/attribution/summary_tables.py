import os
from pathlib import Path
from attrib_core_a import *
frames={};ledger=[]
def frame(file):
 if file not in frames:frames[file]=read(ROOT/file)
 return frames[file]
def one(file,**keys):
 d=frame(file);ok=np.ones(len(d),bool)
 for key,val in keys.items():ok&=d[key].eq(val).to_numpy()
 z=d[ok];assert len(z)==1,(file,keys,len(z));return z.iloc[0]
def cite(file,row):
 rid=str(row.row_id) if 'row_id' in row else 'data row '+str(int(row.name)+1)
 return f'[{file}]({file}), {rid}'
def head(label,value,file,row):
 ledger.append(dict(row_id=f'N{len(ledger)+1:03d}',finding=label,value=value,source_file=file,source_row=str(row.row_id) if 'row_id' in row else int(row.name)+1));return [label,value,cite(file,row)]
basekeys=dict(scope='nine',early='uniform20',sd=2,a=1,w=0)
f=frame('frontier_base-b.csv');r=frame('regret_base.csv');z=frame('robust_over_all_dials.csv');th=frame('eugene_rho_thresholds.csv');ms=frame('medal_share_summary.csv');heads=[]
for q in th.itertuples():
 row=th.loc[q.Index];heads.append(head(f'Eugene {q.reading_ms:g} ms: flag stands under L above rho',f'{q.rho_star:.4f}; offset interval [{q.rho_star_low:.4f}, {q.rho_star_high:.4f}]','eugene_rho_thresholds.csv',row))
rr=one('crossings_base.csv',**basekeys,kappa=.5,rule='day_25_10');heads.append(head('Automatic correction stops improving E, base nine-meet comparison',f'rho ≈ {rr.stops_helping_interpolated:.4f}; grid bracket {rr.grid_brackets}','crossings_base.csv',rr))
rr=one('regret_base.csv',**basekeys,kappa=.5,rule='verified');heads.append(head('Unknown rho, base assumptions: lowest worst regret',f'Verified test: {rr.worst_regret_operational:.6f} errors/meet','regret_base.csv',rr))
rr=one('robust_over_all_dials.csv',scope='nine',rule='alarm_test_25_10');heads.append(head('Unknown rho and all requested dials: lowest worst regret',f'Alarm then next-day test: {rr.maximum_regret_over_all_dials:.6f} errors/meet','robust_over_all_dials.csv',rr))
rr=one('targeted_review_invariant.csv',row_id='Q0001');heads.append(head('Correctly settled targeted review never worsens the tested errors',f'{int(rr.scenario_rows)} rows; maximum M increase {rr.maximum_M_increase:g}; W+MR increase {rr.maximum_W_plus_MR_increase:.2g} (floating point)','targeted_review_invariant.csv',rr))
for share in [1.,.5]:
 rr=one('medal_share_summary.csv',parent_lane_slope_ms=3.8,share_in_times=share);heads.append(head(f'Lane effect share in times {share:g}, central slope',f'{rr.expected_new_winners:.4f} new winners; {rr.expected_new_medal_orders:.4f} new medal orders; P(any winner)={rr.probability_at_least_one_new_winner:.6f}','medal_share_summary.csv',rr))
rr=one('published_thousandths_thresholds.csv',parent_lane_slope_ms=3.8);heads.append(head('Known Olympic 5 ms gap: strict winner-flip share',f'share > {rr.strict_flip_boundary_share:.4f}; first tested share {rr.first_grid_strict_flip_share:.2f}','published_thousandths_thresholds.csv',rr))
rr=one('between_championship_distance.csv',share_in_times=.5);heads.append(head('Half the printed between-meet shift in times',f'{rr.printed_gap_in_times_ms:.2f} ms = {rr.printed_gap_cm:.2f} cm','between_championship_distance.csv',rr))
summary=loadjs(ROOT/'record_summary.json');save('half_shift_summary-b.csv',[dict(row_id='HSHIFT',outdoor_lines=summary['outdoor_lines'],half_shift_above_5=summary['half_shift_above5'],half_shift_above_10=summary['half_shift_above10'])]);rr=one('half_shift_summary-b.csv',row_id='HSHIFT');heads.append(head('Outdoor lines with half their absolute shift above the threshold',f'{int(rr.half_shift_above_5)}/{int(rr.outdoor_lines)} above 5 ms; {int(rr.half_shift_above_10)}/{int(rr.outdoor_lines)} above 10 ms','half_shift_summary-b.csv',rr))
methods=loadjs(ROOT/'scenario_manifest.json');mf=pd.DataFrame([dict(row_id=f'M{i+1:03d}',key=k,value=json.dumps(v)) for i,(k,v) in enumerate(methods.items())]);save('scenario_manifest-b.csv',mf)
save('headline_numbers-b.csv',ledger)
