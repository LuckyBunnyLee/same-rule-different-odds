from pathlib import Path
import os,json
import numpy as np
import pandas as pd
import prospective as P

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])

def main():
    dest=OUT/'comparison';dest.mkdir()
    impact=pd.read_csv(OUT/'impact/tables/solutions_by_championship_d.csv')
    impact=impact[impact.setting.eq('actual')&impact.championship.isin(P.TARGET)]
    prospect=pd.read_csv(OUT/'prospective/table_C.csv');prospect=prospect[prospect.cohort.eq('history_9')].set_index('policy')
    table=[]
    for policy in ['current','guard','day_one','installation','calibration']:
        if policy=='day_one':
            r=prospect.loc['L']
            row=dict(policy=policy,wrong_all_reviews=r.wrong_flags_per_championship,wrong_no_reviews=r.wrong_flags_current_fallback,
                     early_all_reviews_pct=r.early_starts_passing_pct,early_no_reviews_pct=r.early_passing_current_fallback_pct,reviews=r.reviews_per_championship)
        else:
            z=impact[impact.policy.eq(policy)]
            assert z.championship.nunique()==9
            row=dict(policy=policy,wrong_all_reviews=z.wrong_flags.mean(),wrong_no_reviews=z.wrong_flags_0_review_success.mean(),
                     early_all_reviews_pct=z.early_starts_passing_pct.mean(),early_no_reviews_pct=z.early_starts_passing_pct.mean(),reviews=z.reviews.mean())
            if policy=='installation':row['early_no_reviews_pct']=float(prospect.loc['current','early_starts_passing_pct'])
        table.append(dict(cohort='history_9',championships=9,**row))
    pd.DataFrame(table).to_csv(dest/'model_scoreboard.csv',index=False,lineterminator='\n')
    raw=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False);raw=raw[raw.championship.isin(P.TARGET)].copy()
    raw['rt_ms']=1000*pd.to_numeric(raw.rt,errors='coerce')
    off=pd.read_csv(OUT/'model/offsets.csv').set_index('championship')
    guard=json.loads((OUT/'impact/summary.json').read_text())['guard_ms']
    line=pd.read_csv(OUT/'prospective/timeline.csv');line=line[line.version.eq('L')].set_index('start_id')
    record=[];affected=[]
    for policy in ['current','guard','day_one','calibration']:
        cut=pd.Series(100.,index=raw.index)
        if policy=='guard':cut-=guard
        if policy=='calibration':cut+=raw.championship.map(off.offset_ms)
        if policy=='day_one':
            outcome=raw.start_id.map(line.outcome)
            flags=outcome.eq('timing flag');reviews=outcome.eq('review')
            cut=raw.start_id.map(line.limit_ms)
        else:flags=raw.rt_ms.lt(cut);reviews=pd.Series(False,index=raw.index)
        cleared=raw.ruling.eq('FS')&raw.rt_ms.lt(100)&~flags&~reviews
        newly=raw.ruling.eq('valid')&raw.rt_ms.ge(100)&flags
        record.append(dict(policy=policy,cleared=int(cleared.sum()),new_legal_flags=int(newly.sum()),reviews=int(reviews.sum())))
        for i in raw.index[cleared|newly]:
            r=raw.loc[i];affected.append(dict(policy=policy,championship=r.championship,start_id=r.start_id,date=r.date,event=r.event,round=r['round'],reading_ms=r.rt_ms,limit_ms=cut.loc[i],change='new legal flag' if newly.loc[i] else 'cleared recorded flag'))
    pd.DataFrame(record).to_csv(dest/'record_by_policy.csv',index=False,lineterminator='\n')
    pd.DataFrame(affected).to_csv(dest/'affected_readings.csv',index=False,lineterminator='\n')
    # Plot each update immediately after its completed race, including between
    # races at a different line. Do not postpone the step to that line's next race.
    timeline=pd.read_csv(OUT/'prospective/timeline.csv')
    eugene=timeline[timeline.version.eq('L')&timeline.championship.eq('WCH2022')]
    eugene[['start_id','race_id','sched_start_local','timetable_no','date','race_order','start_order','line','ruling','rt_ms','limit_ms','outcome']].to_csv(dest/'eugene_decisions.csv',index=False,lineterminator='\n')
    spreads=pd.read_csv(OUT/'prospective/prefix_spread.csv')
    spreads=spreads[spreads.version.eq('L')&spreads.championship.eq('WCH2022')]
    alarms=pd.read_csv(OUT/'prospective/alarms.csv');paths=[]
    for scope in ['straight100','straight110H']:
        alarm=alarms[alarms.version.eq('L')&alarms.championship.eq('WCH2022')&alarms.scope.eq(scope)].iloc[0]
        cut=100.;paths.append(dict(line=scope,start_boundary=0.,limit_ms=cut))
        last_start=float(eugene[eugene.line.eq(scope)].start_order.max())
        for row in spreads[spreads.scope.eq(scope)].sort_values('timetable_no').itertuples():
            boundary=float(eugene[eugene.race_order.eq(row.race_order)].start_order.max())+.5
            if boundary>last_start:continue
            value=float(np.floor(100+row.estimate_ms+.5)) if row.race_order>=alarm.alarm_race_order else 100.
            if value!=cut:
                paths.append(dict(line=scope,start_boundary=boundary,limit_ms=value));cut=value
        paths.append(dict(line=scope,start_boundary=last_start,limit_ms=cut))
    pd.DataFrame(paths).to_csv(dest/'eugene_step_paths.csv',index=False,lineterminator='\n')
    # Reuse the actual replay with each prespecified alarm setting; preserve defaults afterward.
    full,_=P.load();grid=[];post=[];old=P.alarms
    try:
        for n in [15,25,40]:
            for shift in [5,10,15]:
                P.alarms=lambda s,n=n,shift=shift:s['n']>=n and abs(s['estimate'])>shift and (s['lo']>0 or s['hi']<0)
                tl,alarms,_,_=P.replay(full,'L')
                for r in alarms[alarms.championship.isin(P.TARGET[4:])].itertuples():
                    post.append(dict(min_starts=n,min_shift_ms=shift,championship=r.championship,line=r.scope,alarm_fired=bool(r.alarm_fired),alarm_date=r.alarm_date if r.alarm_fired else '',alarm_race=r.alarm_race if r.alarm_fired else '',new_legal_flags=int(r.new_flags_without_review),cleared_flags=int(r.fs_cleared_without_review),reviews=int(r.reviews)))
                newly=tl.ruling.eq('valid')&tl.rt_ms.ge(100)&tl.outcome.eq('timing flag')
                near=tl[tl.championship.eq('WCH2022')&tl.ruling.eq('FS')&tl.rt_ms.between(90,99)]
                status={str(round(r.rt_ms)):r.outcome=='no timing flag' for r in near.itertuples()}
                grid.append(dict(min_starts=n,min_shift_ms=shift,new_legal_flags=int(newly.sum()),cleared_95=int(status['95']),cleared_93=int(status['93']),cleared_99=int(status['99']),cleared_96=int(status['96']),alarms=int(alarms.alarm_fired.sum())))
    finally:P.alarms=old
    pd.DataFrame(grid).to_csv(dest/'alarm_grid.csv',index=False,lineterminator='\n')
    post_table=pd.DataFrame(post)
    post_table.to_csv(dest/'post_eugene_by_line.csv',index=False,lineterminator='\n')
    post_champs=post_table.groupby(['min_starts','min_shift_ms','championship'],sort=False).agg(alarm_lines=('alarm_fired','sum'),new_legal_flags=('new_legal_flags','sum'),cleared_flags=('cleared_flags','sum'),reviews=('reviews','sum')).reset_index()
    post_champs.to_csv(dest/'post_eugene_by_championship.csv',index=False,lineterminator='\n')
    metrics=[]
    def add(key,value,source):metrics.append(dict(metric=key,value=float(value),source=source,scope='five championships after 2022' if key.startswith('post_eugene_') else 'same nine championships'))
    add('post_eugene_championships',post_table.championship.nunique(),'comparison/post_eugene_by_line.csv')
    add('post_eugene_settings',post_champs[['min_starts','min_shift_ms']].drop_duplicates().shape[0],'comparison/post_eugene_by_championship.csv')
    add('post_eugene_max_new_legal_flags',post_champs.groupby(['min_starts','min_shift_ms']).new_legal_flags.sum().max(),'comparison/post_eugene_by_championship.csv')
    add('post_eugene_ge10_nonTokyo_alarms',post_table[post_table.min_shift_ms.ge(10)&post_table.championship.ne('WCH2025')].alarm_fired.sum(),'comparison/post_eugene_by_line.csv#threshold-at-least-10')
    qualifying=[v for v,g in post_table.groupby('min_shift_ms') if not g[g.championship.ne('WCH2025')].alarm_fired.any() and g[g.championship.eq('WCH2025')].alarm_fired.any()]
    add('post_eugene_min_tokyo_only_threshold',min(qualifying),'comparison/post_eugene_by_line.csv#smallest-tested-threshold-only-Tokyo')
    add('nine_rule_count',len(table),'comparison/model_scoreboard.csv#policies')
    add('nine_guard_cut_ms',100-guard,'impact/summary.json#100-minus-guard')
    bypolicy={r['policy']:r for r in table}
    add('nine_day_one_reduction',1-bypolicy['day_one']['wrong_all_reviews']/bypolicy['current']['wrong_all_reviews'],'comparison/model_scoreboard.csv#current-versus-day-one')
    for r in table:
        for key in ['wrong_all_reviews','wrong_no_reviews','early_all_reviews_pct','early_no_reviews_pct','reviews']:
            add('nine_'+r['policy']+'_'+key,r[key],'comparison/model_scoreboard.csv#'+r['policy'])
    add('nine_day_one_early_no_reviews_moved_limit_pct',prospect.loc['L','early_passing_zero_review_success_pct'],'prospective/table_C.csv#history_9/L/moved-point-limit-default')
    for r in record:
        for key in ['cleared','new_legal_flags','reviews']:add('record_nine_'+r['policy']+'_'+key,r[key],'comparison/record_by_policy.csv#'+r['policy'])
    add('alarm_grid_settings',len(grid),'comparison/alarm_grid.csv')
    add('alarm_grid_no_legal_flags',sum(r['new_legal_flags']==0 for r in grid),'comparison/alarm_grid.csv')
    add('alarm_grid_max_legal_flags',max(r['new_legal_flags'] for r in grid),'comparison/alarm_grid.csv')
    for reading in ['95','93','99','96']:add('alarm_grid_cleared_'+reading,sum(r['cleared_'+reading] for r in grid),'comparison/alarm_grid.csv#'+reading)
    add('alarm_grid_semifinal_settings',sum(r['cleared_95'] and r['cleared_93'] for r in grid),'comparison/alarm_grid.csv#both-semifinals')
    add('alarm_grid_semifinal_readings',2,'comparison/alarm_grid.csv#two-semifinals')
    for n in sorted({r['min_starts'] for r in grid}):add('alarm_grid_starts_'+str(n),n,'comparison/alarm_grid.csv#min-starts')
    for s in sorted({r['min_shift_ms'] for r in grid}):add('alarm_grid_shift_'+str(s),s,'comparison/alarm_grid.csv#min-shift')
    new=next(r for r in affected if r['policy']=='calibration' and r['change']=='new legal flag')
    add('record_calibration_new_seconds',new['reading_ms']/1000,'comparison/affected_readings.csv#calibration-new-legal')
    score=pd.read_csv(ROOT/'data/wind/scoring.csv');jump=float(score.iloc[0].displayed_points-score.iloc[1].displayed_points)
    marginal=6*(2.1-2.0)
    add('ranking_score_jump',jump,'data/wind/scoring.csv#first-two-anchors')
    add('ranking_wind_difference',float(score.iloc[1].wind_mps-score.iloc[0].wind_mps),'data/wind/scoring.csv#first-two-winds')
    add('ranking_score_marginal',marginal,'6-points-per-m/s-times-excess-over-2')
    add('ranking_score_ratio',jump/marginal,'comparison/metrics.csv#jump-over-marginal')
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False,lineterminator='\n')
    (dest/'scope.json').write_text(json.dumps(dict(championships=P.TARGET,guard_ms=guard,record_calibration='Exact fitted point offsets; no new measurement or review is invented.',model_calibration='Known-offset benchmark retains fitted calibration standard-error draws, as in the original policy integrals.',signal_record='Unavailable: no signal test was observed.',day_one_review_fallback='Original current 100 ms outcome inside unresolved review intervals.',early_definition='True reactions uniform from 80 to 100 ms before the championship offset; completed successful reviews reject early starts.'),indent=2)+'\n',encoding='utf-8')
    print('Common-nine scoreboard, record policies, 9 alarm settings and ranking-score arithmetic regenerated.',flush=True)
if __name__=='__main__':main()
