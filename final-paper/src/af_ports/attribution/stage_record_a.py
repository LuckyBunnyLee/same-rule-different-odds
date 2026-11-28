import os
from pathlib import Path
from attrib_core_a import *
assert loadjs(ROOT/'base-a/config.json')['passed']
raw=read(BASE/'data/starts.csv');raw['rt_ms']=pd.to_numeric(raw.rt,errors='coerce')*1000
line=read(VER/'line_shifts/all26.csv');outdoor=read(VER/'line_shifts/outdoor24.csv');off=read(VER/'model/offsets.csv');ref=loadjs(VER/'model/reference.json');model=loadjs(VER/'model/model.json')
line_map={'100m':'100m_line','100mH':'100m_line','110mH':'110mH_line','200m':'200m_line','60m':'60m_line','60mH':'60m_line'}
raw['line']=raw.event.map(line_map);raw['composition_ms']=raw['round'].map(model['rounds'])+raw.event_type.map(model['events']);assert raw.composition_ms.notna().all()
finite=raw[np.isfinite(raw.rt_ms)].copy();rho=np.round(np.arange(-.5,1.5001,.05),2);starts=[];counttables=[];changes=[];slow=[]
for resolution,est in [('line',line.rename(columns={'shift_ms':'alpha_ms','ci95_low_ms':'alpha_low_ms','ci95_high_ms':'alpha_high_ms'})),('championship',off.rename(columns={'offset_ms':'alpha_ms','lo_ms':'alpha_low_ms','hi_ms':'alpha_high_ms'}))]:
 keys=['championship','line'] if resolution=='line' else ['championship'];a=finite.merge(est[keys+['alpha_ms','alpha_low_ms','alpha_high_ms']],on=keys,validate='many_to_one');a['resolution']=resolution;a['offset_source']='line_shifts/all26.csv' if resolution=='line' else 'model/offsets.csv'
 a['timing_flag_recorded']=a.ruling.eq('FS')&a.rt_ms.lt(100);a['legal_recorded']=a.ruling.eq('valid')&a.rt_ms.ge(100);a['label_only_FS']=a.ruling.eq('FS')&a.rt_ms.ge(100)
 starts.append(a[['resolution','start_id','championship','line','sex','event','round','ruling','rt_ms','alpha_ms','alpha_low_ms','alpha_high_ms','offset_source','timing_flag_recorded','legal_recorded','label_only_FS']])
 for r in rho:
  cut=100+a.alpha_ms*(1-r);flag=a.rt_ms.lt(cut-1e-10);a['cleared']=a.timing_flag_recorded&~flag;a['new_flag']=a.legal_recorded&flag
  groupcols=['championship','line'] if resolution=='line' else ['championship']
  for key,g in a.groupby(groupcols):
   k=key if isinstance(key,tuple) else (key,);row=dict(zip(groupcols,k));row.update(resolution=resolution,rho=r,flagged_readings_now_legal=int(g.cleared.sum()),legal_readings_now_under_limit=int(g.new_flag.sum()),readings=len(g));counttables.append(row)
  counttables.append(dict(resolution=resolution,championship='ALL',line='ALL',rho=r,flagged_readings_now_legal=int(a.cleared.sum()),legal_readings_now_under_limit=int(a.new_flag.sum()),readings=len(a)))
  for q in a[a.cleared|a.new_flag].itertuples():changes.append(dict(resolution=resolution,rho=r,start_id=q.start_id,championship=q.championship,line=q.line,reading_ms=q.rt_ms,alpha_ms=q.alpha_ms,limit_ms=100+q.alpha_ms*(1-r),change='recorded timing flag clears' if q.cleared else 'recorded legal below new limit'))
  if resolution=='line' and r in [0,.25,.5,.75,1]:
   for (c,l),g in a[a.alpha_ms.gt(0)].groupby(['championship','line']):
    alpha=float(g.alpha_ms.iloc[0]);limit=100+alpha*(1-r);champalpha=float(off.loc[off.championship.eq(c),'offset_ms'].iloc[0]);both=[]
    for shift in [champalpha,alpha]:
     expected=0.
     for (sx,comp),cell in g.groupby(['sex','composition_ms']):
      p=ref[sx+'_exgauss']['params'];expected+=len(cell)*stats.exponnorm.cdf((limit-shift-comp)/1000,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma'])
     both.append(expected)
    slow.append(dict(championship=c,line=l,rho=r,alpha_ms=alpha,limit_ms=limit,observed_legal_below_limit=int(g.new_flag.sum()),expected_responders_below_using_paper_champ_shift=both[0],expected_responders_below_using_line_shift=both[1],field=len(g)))
save('record_start_offsets.csv',pd.concat(starts,ignore_index=True));save('record_calls_grid.csv',counttables);save('record_calls_changes.csv',changes);save('slow_line_counts.csv',slow)
near=raw[raw.championship.eq('WCH2022')&raw.ruling.eq('FS')&raw.rt_ms.between(90,99)].merge(line[['championship','line','shift_ms','ci95_low_ms','ci95_high_ms']],on=['championship','line'],validate='many_to_one');assert len(near)==4
thresholds=[]
for r in near.itertuples():
 f=lambda a:1-(r.rt_ms-100)/a
 endpoints=[f(r.ci95_low_ms),f(r.ci95_high_ms)];assert r.ci95_low_ms<r.ci95_high_ms<0
 thresholds.append(dict(start_id=r.start_id,event=r.event,sex=r.sex,round=r.round,reading_ms=r.rt_ms,line=r.line,alpha_ms=r.shift_ms,alpha_low_ms=r.ci95_low_ms,alpha_high_ms=r.ci95_high_ms,rho_star=f(r.shift_ms),rho_star_low=min(endpoints),rho_star_high=max(endpoints),flag_stands='rho strictly greater than rho_star; equality legal under strict less-than rule',purpose_limit_ms=100+r.shift_ms,purpose_flag_clears=bool(r.rt_ms>=100+r.shift_ms)))
save('eugene_rho_thresholds.csv',thresholds)
outdoor['half_absolute_shift_ms']=outdoor.shift_ms.abs()/2;outdoor['half_above_5']=outdoor.half_absolute_shift_ms.gt(5);outdoor['half_above_10']=outdoor.half_absolute_shift_ms.gt(10);save('half_shift_outdoor24.csv',outdoor)
simplex=[]
for r in rho:
 for ep in rho:
  ds=1-r-ep;no_oppose=r>=0 and ep>=0 and ds>=-1e-12;simplex.append(dict(rho=r,eps=ep,e_share=ep,d_share=ds,p_share=r,calls_share=1-r,times_share=1-ep,no_part_opposes=no_oppose,calls_plus_times_share=2-r-ep,at_least_one_half=not no_oppose or max(abs(1-r),abs(1-ep))>=.5-1e-12))
assert all(r['at_least_one_half'] for r in simplex)
save('split_arithmetic_grid.csv',simplex);js('record_summary.json',dict(near_flags=4,half_shift_above5=int(outdoor.half_above_5.sum()),half_shift_above10=int(outdoor.half_above_10.sum()),outdoor_lines=len(outdoor),both_vanish=dict(eps=1,rho=1,d_share=-1),no_opposition_region='eps >= 0, rho >= 0, eps + rho <= 1; not the whole unit square',timing_flag_definition='ruling FS with numeric reading below 100; label-only FS at or above 100 not overturned',line_model_expectations='Both original championship-shift model and line-shift sensitivity supplied; the original tail fit is a championship model.'))
progress('record',f"Four Eugene rho thresholds computed with propagated offset intervals; {int(outdoor.half_above_5.sum())}/24 half-shifts exceed 5 ms, {int(outdoor.half_above_10.sum())}/24 exceed 10 ms; no-opposition simplex checked.")
print(pd.DataFrame(thresholds).to_string(index=False))
