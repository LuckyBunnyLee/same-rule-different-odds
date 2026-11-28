"""Timetable controls and current manuscript's derived replay evidence."""
from pathlib import Path
import os,json,datetime,csv
import numpy as np,pandas as pd
import prospective as P
from replay_clock import schedule
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    dest=OUT/'timetable';dest.mkdir();raw,_=P.load();clock=schedule();target=raw[raw.championship.isin(P.TARGET)];checks=[];metrics=[]
    def check(label,okay,details):assert okay,(label,details);checks.append(dict(check=label,passed=True,details=details))
    def add(key,value,source):metrics.append(dict(metric='replay.'+key,value=float(value),source=source,scope='timetable replay and derived manuscript arithmetic'))
    selected_schedule=pd.DataFrame([r for r in clock.values()if r['championship']in P.TARGET]);selected_schedule.to_csv(dest/'schedule.csv',index=False,lineterminator='\n')
    missing=set(target.race_id)-set(selected_schedule.race_id);extra=set(selected_schedule.race_id)-set(target.race_id);tied=selected_schedule.duplicated(['championship','date','seconds'],keep=False)
    check('Every represented race has a valid matching schedule',not missing and all(r.date==clock[r.race_id]['date']for r in target.itertuples()),dict(start_races=target.race_id.nunique(),schedule_races=len(selected_schedule),schedule_only_races=sorted(extra),tied_times=int(tied.sum()),order='date, scheduled local time, numeric heat, race ID; numbering includes schedule-only races'))
    controls=[];changed=[];cached={};original=P.alarms
    try:
        for version in ['L','W']:
            for order in ['timetable','round_heat_control']:
                tl,al,_,_=P.replay(raw,version,ordering=order);cached[version,order,25,10]=(tl,al)
            new,na=cached[version,'timetable',25,10];old,oa=cached[version,'round_heat_control',25,10]
            keys=lambda a:set(zip(a[a.alarm_fired].championship,a[a.alarm_fired].scope))
            check('Default '+version+' same alarmed championship/line pairs',keys(na)==keys(oa),dict(timetable=sorted(keys(na)),round_heat_control=sorted(keys(oa))))
            one=old[old.championship.eq('WCH2022')&old.ruling.eq('FS')&old.rt_ms.between(90,99)].set_index('start_id');two=new.set_index('start_id').loc[one.index]
            check('Default '+version+' same Eugene outcomes',one.outcome.equals(two.outcome),dict(readings_ms=one.rt_ms.tolist(),old_limits=one.limit_ms.tolist(),timetable_limits=two.limit_ms.tolist()))
            if version=='L':check('Printed per-line Eugene limits unchanged',one.limit_ms.equals(two.limit_ms),dict(limits=two.limit_ms.tolist()))
            else:
                for sid in one.index[one.limit_ms.ne(two.limit_ms)]:changed.append(dict(version=version,start_id=sid,reading_ms=one.loc[sid,'rt_ms'],old_limit_ms=one.loc[sid,'limit_ms'],timetable_limit_ms=two.loc[sid,'limit_ms']))
        for n in [15,25,40]:
            for shift in [5,10,15]:
                P.alarms=lambda q,n=n,s=shift:q['n']>=n and abs(q['estimate'])>s and(q['lo']>0 or q['hi']<0)
                pair={}
                for order in ['timetable','round_heat_control']:
                    if ('L',order,n,shift)in cached:tl,al=cached['L',order,n,shift]
                    else:tl,al,_,_=P.replay(raw,'L',ordering=order)
                    cached['L',order,n,shift]=(tl,al);pair[order]=(tl,al)
                    new_legal=int((tl.ruling.eq('valid')&tl.rt_ms.ge(100)&tl.outcome.eq('timing flag')).sum());near=tl[tl.championship.eq('WCH2022')&tl.ruling.eq('FS')&tl.rt_ms.between(90,99)]
                    controls.append(dict(order=order,min_starts=n,threshold_ms=shift,new_legal_flags=new_legal,eugene_cleared=int(near.outcome.eq('no timing flag').sum()),reviews=int(tl.review.sum()),alarm_lines=int(al.alarm_fired.sum())))
                    check('No new legal flag: '+order+'/'+str(n)+'/'+str(shift),new_legal==0,dict(starts=len(tl)))
                aa,bb=[pair[k][0].set_index('start_id')for k in ['round_heat_control','timetable']];near=aa[aa.championship.eq('WCH2022')&aa.ruling.eq('FS')&aa.rt_ms.between(90,99)]
                check('Grid Eugene per-line decisions agree '+str(n)+'/'+str(shift),near.outcome.equals(bb.loc[near.index].outcome)and near.limit_ms.equals(bb.loc[near.index].limit_ms),dict(readings=near.rt_ms.tolist()))
    finally:P.alarms=original
    pd.DataFrame(controls).to_csv(dest/'round_heat_control.csv',index=False,lineterminator='\n');pd.DataFrame(changed).to_csv(dest/'whole_championship_limit_changes.csv',index=False,lineterminator='\n')
    # Apply the release selection criterion to the isolated training subset in both orders.
    choices={}
    for order in ['timetable','round_heat_control']:
        options=[]
        for n in [15,25,40]:
            for shift in [5,10,15]:
                t,a=cached['L',order,n,shift];z=t[t.championship.isin(P.TARGET[:4])];near=z[z.championship.eq('WCH2022')&z.ruling.eq('FS')&z.rt_ms.between(90,99)]
                new=int((z.ruling.eq('valid')&z.rt_ms.ge(100)&z.outcome.eq('timing flag')).sum());options.append(dict(min_starts=n,threshold_ms=shift,new_legal=new,cleared=int(near.outcome.eq('no timing flag').sum())))
        choices[order]=max((r for r in options if r['new_legal']==0),key=lambda r:(r['cleared'],r['threshold_ms'],r['min_starts']))
    lock=json.loads((OUT/'start_selection/selection-lock-f.json').read_text())['selected'];check('Both orders retain the isolated selected setting',choices['timetable']==choices['round_heat_control']and(lock['min_starts'],lock['threshold_ms'])==(choices['timetable']['min_starts'],choices['timetable']['threshold_ms']),choices)
    add('control.settings',9,'timetable/round_heat_control.csv');add('control.legal_max',max(r['new_legal_flags']for r in controls),'timetable/round_heat_control.csv');add('control.selected_min_starts',lock['min_starts'],'start_selection/selection-lock-f.json');add('control.selected_threshold_ms',lock['threshold_ms'],'start_selection/selection-lock-f.json')
    # Translate the recorded 99 ms reading by independently fitted championship offsets.
    off=pd.read_csv(OUT/'model/offsets.csv').set_index('championship');case=raw[raw.championship.eq('WCH2022')&raw.ruling.eq('FS')&np.isclose(raw.rt_ms,99)].iloc[0];translated=[]
    for champ,r in off.iterrows():
        if champ=='WCH2022':continue
        value=float(case.rt_ms+r.offset_ms-off.loc['WCH2022','offset_ms']);translated.append(dict(championship=champ,start_id=case.start_id,source_reading_ms=case.rt_ms,translated_ms=value,translated_seconds=value/1000,legal=value>=100))
    cf=pd.DataFrame(translated);cf.to_csv(dest/'reading99-other-championships.csv',index=False,lineterminator='\n')
    for key,value in [('min_seconds',cf.translated_seconds.min()),('max_seconds',cf.translated_seconds.max()),('championships',len(cf)),('legal_count',cf.legal.sum())]:add('reading99.'+key,value,'timetable/reading99-other-championships.csv')
    # Match line-wise retrospective comparisons to default/selected alarms.
    shifts=pd.read_csv(OUT/'line_shifts/all26.csv');mapping={'100m_line':'straight100','110mH_line':'straight110H','200m_line':'bend200','indoor60_line':'indoor60'};shifts['scope']=shifts.line.map(mapping);assert shifts.scope.notna().all();rows=[]
    for setting,n,threshold,champs in [('reported',25,10,P.TARGET),('selected_future',int(lock['min_starts']),int(lock['threshold_ms']),P.TARGET[4:]),('selected_training',int(lock['min_starts']),int(lock['threshold_ms']),P.TARGET[:4])]:
        tl,alarms=cached['L','timetable',n,threshold];z=shifts[shifts.championship.isin(champs)].copy();flags=[];firsts=[]
        for r in z.itertuples():
            a=alarms[alarms.championship.eq(r.championship)&alarms.scope.eq(r.scope)].iloc[0];line_raw=raw[raw.championship.eq(r.championship)&raw.line.eq(r.scope)];first=min(line_raw.date);fired=bool(a.alarm_fired);first_day=fired and a.alarm_date==first
            rows.append(dict(setting=setting,championship=r.championship,line=r.scope,shift_ms=r.shift_ms,beyond10=abs(r.shift_ms)>10,alarm_fired=fired,first_use_date=first,alarm_date=a.alarm_date if fired else'',alarm_on_first_day=first_day,alarm_race=a.alarm_race if fired else'',alarm_timetable_no=a.alarm_timetable_no if fired else np.nan,alarm_local_time=a.alarm_scheduled_start_local if fired else'',returning_starts=a.alarm_n if fired else 0,estimate_ms=a.alarm_estimate_ms if fired else np.nan,low_ms=a.alarm_lo_ms if fired else np.nan,high_ms=a.alarm_hi_ms if fired else np.nan))
        group=pd.DataFrame([r for r in rows if r['setting']==setting]);b=group[group.beyond10];f=group[group.alarm_fired]
        max_day=max(((datetime.date.fromisoformat(r.alarm_date)-datetime.date.fromisoformat(r.first_use_date)).days+1 if r.alarm_fired else 999)for r in b.itertuples())if len(b)else 0
        for key,value in [('lines',len(group)),('beyond10',len(b)),('beyond10_alarm',b.alarm_fired.sum()),('beyond10_alarm_first_day',b.alarm_on_first_day.sum()),('beyond10_Tokyo_lines',b.championship.eq('WCH2025').sum()),('beyond10_max_alarm_day_index',max_day),('alarm_lines',len(f)),('alarm_fast_lines',f.shift_ms.lt(0).sum()),('alarm_slow_lines',f.shift_ms.gt(0).sum()),('alarm_championships',f.championship.nunique()),('alarm_Tokyo_lines',f.championship.eq('WCH2025').sum()),('alarm_other_lines',((group.alarm_fired)&~group.beyond10).sum())]:add(setting+'.'+key,value,'timetable/line_detection.csv#'+setting)
        if setting=='selected_future':check('Selected future alarms identify exactly the shifted Tokyo lines on first use',set(zip(f.championship,f.line))==set(zip(b.championship,b.line))and f.championship.eq('WCH2025').all()and f.alarm_on_first_day.all(),dict(lines=len(group),shifted_lines=len(b),alarm_lines=len(f)))
        if setting=='selected_training':check('Every selected training alarm is at a fast line',len(f)>0 and f.shift_ms.lt(0).all(),dict(alarm_lines=len(f)))
    pd.DataFrame(rows).to_csv(dest/'line_detection.csv',index=False,lineterminator='\n')
    selected_alarms=pd.read_csv(OUT/'start_selection/test-alarms-f.csv');selected_alarms=selected_alarms[selected_alarms.selected];s=selected_alarms[selected_alarms.championship.eq('WCH2025')&selected_alarms.line.eq('straight100')].iloc[0]
    add('selected_Tokyo100.alarm_race',clock[s.alarm_race]['timetable_no'],'start_selection/test-alarms-f.csv#selected/Tokyo/straight100');add('selected_Tokyo100.returning_starts',s.returning_starts,'start_selection/test-alarms-f.csv#selected/Tokyo/straight100');add('selected_Tokyo100.estimate_ms',s.median_ms,'start_selection/test-alarms-f.csv#selected/Tokyo/straight100')
    tl= cached['L','timetable',25,10][0];z=tl[tl.championship.eq('WCH2025')&tl.line.eq('straight100')];day=min(z.date);vals=z[z.date.eq(day)].difference_ms.dropna().to_numpy();snap=P.summary(vals)
    for key,value in [('n',snap['n']),('estimate_ms',snap['estimate']),('low_ms',snap['lo']),('high_ms',snap['hi'])]:add('Tokyo100.day1.'+key,value,'prospective/timeline.csv#L/Tokyo/straight100/day1')
    lane=pd.read_csv(OUT/'lanes/linear_all_cells.csv');r=lane[lane.champ.eq('WCH2025')&lane.line.eq('200m_stagger')].iloc[0]
    for key,col in [('slope','b'),('low','lo_cluster'),('high','hi_cluster')]:add('Tokyo200.lane_'+key,r[col],'lanes/linear_all_cells.csv#WCH2025/200m_stagger/'+col)
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False,lineterminator='\n');(dest/'validation.json').write_text(json.dumps(dict(passed=True,checks=checks,metrics=len(metrics),same_alarm_lines=True,per_line_Eugene_limits_unchanged=True,whole_championship_semifinal_limits_change=True),indent=2,default=lambda x:int(x)if isinstance(x,np.integer)else x)+'\n',encoding='utf-8')
    print(len(checks),'timetable control checks;',len(metrics),'new metrics',flush=True)
if __name__=='__main__':main()
