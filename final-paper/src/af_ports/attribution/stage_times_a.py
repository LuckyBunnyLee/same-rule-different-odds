import os
from pathlib import Path
from attrib_core_a import *
from scipy.optimize import brentq
assert loadjs(ROOT/'base-a/config.json')['passed']
sys.path.insert(0,str(BASE/'src'));track(BASE/'src/medals.py');import medals as M
d=read(BASE/'data/wind/marks.csv');d=d[d.comp.isin(['WCH','OG'])&d['round'].eq('F')&d.status.eq('OK')&d.event.isin(['100m','100mH','110mH'])&d.race_id.ne(M.EXCLUDED)].copy();d['time_ms']=np.rint(pd.to_numeric(d.result)*1000).astype(int);d['place']=pd.to_numeric(d.place).astype(int);d['lane']=pd.to_numeric(d.lane).astype(int);d=d.sort_values(['race_id','place','lane']);assert d.race_id.nunique()==31
stored=read(VER/'medals/per_final.csv');focus=set(stored.loc[stored.g_ms.eq(3.8)&stored.p_winner.ge(.5-1e-12),'race_id']);assert len(focus)==3
fractions=np.round(np.arange(0,1.0001,.05),2);parents=[2.5,3.8,5.2];rows=[];thresholds=[];checks=[]
for race,z in d.groupby('race_id',sort=True):
 time=z.time_ms.to_numpy();place=z.place.to_numpy();lane=z.lane.to_numpy();values=M.draws(time,place,race);crit={k:np.full(len(values),np.inf) for k in ['winner','order']}
 for i in range(len(place)):
  for j in range(len(place)):
   if place[j]<=place[i] or lane[i]<=lane[j]:continue
   threshold=(values[:,j]-values[:,i])/(lane[i]-lane[j])
   if place[i]==1:crit['winner']=np.minimum(crit['winner'],threshold)
   if place[i]<=3:crit['order']=np.minimum(crit['order'],threshold)
 sortedcrit={k:np.sort(v) for k,v in crit.items()}
 def probability(g,kind):
  exact,method=M.simple_probability(time,place,lane,g,kind)
  return (float(exact),method) if exact is not None else (float(np.searchsorted(sortedcrit[kind],g,side='left')/len(values)),'Same Sobol draws, pair-inversion threshold integration')
 for parent in parents:
  for share in fractions:
   g=parent*share;pw,mw=probability(g,'winner');po,mo=probability(g,'order')
   rows.append(dict(race_id=race,championship=z.iloc[0].comp+str(z.iloc[0].year),event=z.iloc[0].event,sex=z.iloc[0].sex,parent_lane_slope_ms=parent,share_in_times=share,eps=1-share,effective_lane_slope_ms=g,p_winner=pw,p_medal_order=po,draws=len(values),winner_method=mw,order_method=mo))
  pw,_=probability(parent,'winner');po,_=probability(parent,'order');old=stored[stored.race_id.eq(race)&stored.g_ms.eq(parent)].iloc[0]
  checks.extend([dict(race_id=race,slope=parent,metric='winner',reproduced=pw,stored=old.p_winner,error=pw-old.p_winner),dict(race_id=race,slope=parent,metric='order',reproduced=po,stored=old.p_order,error=po-old.p_order)])
  if race in focus:
   if probability(parent,'winner')[0]>=.5:
    root=brentq(lambda g:probability(g,'winner')[0]-.5,1e-12,parent,xtol=1e-12);minimum=root/parent;on_grid=next(float(s) for s in fractions if probability(parent*s,'winner')[0]>=.5-1e-12)
   else:
    root=float(np.quantile(crit['winner'],.5));minimum=root/parent;on_grid=np.nan
   thresholds.append(dict(race_id=race,parent_lane_slope_ms=parent,share_continuous_p50=minimum,share_first_grid_p50=on_grid,eps_largest_continuous_p50=1-minimum,attainable_share_zero_to_one=minimum<=1,criterion='Winner probability at least one half; equality included.'))
 print('Times integrated',race,flush=True)
assert max(abs(r['error']) for r in checks)<1e-12
save('medal_share_per_final.csv',rows);save('medal_base_check.csv',checks);save('winner_share_thresholds.csv',thresholds)
summary=[]
frame=pd.DataFrame(rows)
for (parent,share),z in frame.groupby(['parent_lane_slope_ms','share_in_times']):summary.append(dict(parent_lane_slope_ms=parent,share_in_times=share,eps=1-share,effective_lane_slope_ms=parent*share,expected_new_winners=z.p_winner.sum(),expected_new_medal_orders=z.p_medal_order.sum(),probability_at_least_one_new_winner=1-np.prod(1-z.p_winner),p50_winner_finals=int(z.p_winner.ge(.5-1e-12).sum())))
save('medal_share_summary.csv',summary)
olympic=d[d.comp.eq('OG')&d.year.eq(2024)&d.event.eq('100m')&d.sex.eq('M')].sort_values('place').iloc[:2];lane_gap=int(olympic.iloc[0].lane-olympic.iloc[1].lane);assert lane_gap==3
thousandths=[]
for parent in parents:
 share=5/(parent*lane_gap);first=next((float(f) for f in fractions if parent*lane_gap*f>5+1e-10),np.nan)
 thousandths.append(dict(race_id='OG2024-100m-M-F-H1',parent_lane_slope_ms=parent,published_gap_ms=5,lane_gap=lane_gap,strict_flip_boundary_share=share,first_grid_strict_flip_share=first,median_flip_share_if_thousandth_intervals=share,certain_flip_share_if_thousandth_intervals=6/(parent*lane_gap),condition='Exact 5 ms gap: flips strictly above boundary; if both times are rounded upward to 1 ms, p50 at boundary and certain flip strictly above 6 ms relative delay.'))
save('published_thousandths_thresholds.csv',thousandths)
lines=read(VER/'line_shifts/outdoor24.csv');e=float(lines.loc[lines.championship.eq('WCH2022')&lines.line.eq('100m_line'),'shift_ms'].iloc[0]);t=float(lines.loc[lines.championship.eq('WCH2025')&lines.line.eq('100m_line'),'shift_ms'].iloc[0]);save('between_championship_distance.csv',[dict(share_in_times=f,eps=1-f,printed_gap_ms=51,printed_gap_in_times_ms=51*f,printed_gap_cm=51*f*1.12,raw_line_gap_ms=t-e,raw_gap_in_times_ms=(t-e)*f,raw_gap_cm=(t-e)*f*1.12) for f in fractions])
progress('times','PASS: all 186 original winner/order probability cells reproduced; 63 time-share scenarios integrated on 31 finals; published 5 ms threshold and distances separated from centisecond uncertainty.')
print(pd.DataFrame(thresholds).to_string(index=False))
