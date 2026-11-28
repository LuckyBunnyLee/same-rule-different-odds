from pathlib import Path
import os,json
import numpy as np
import pandas as pd
from scipy.special import gammaln
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    rows=[]
    def add(key,value,source,scope='recalculated'):
        if np.isfinite(float(value)):rows.append(dict(metric=key,value=float(value),source=source,scope=scope))
    def js(name):return json.loads((OUT/name).read_text(encoding='utf-8'))
    def csv(name):return pd.read_csv(OUT/name)
    def flatten(obj,prefix,source):
        if isinstance(obj,dict):
            for k,v in obj.items():flatten(v,prefix+'.'+str(k),source)
        elif isinstance(obj,list):
            for k,v in enumerate(obj):flatten(v,prefix+'.'+str(k),source)
        elif isinstance(obj,(int,float)) and not isinstance(obj,bool):add(prefix,obj,source+'#'+prefix)
    for name,prefix in [('model/model.json','model'),('model/hold.json','hold'),('model/published_model.json','published'),('athletes/pairs/headline_b.json','pairs'),('athletes/pairs/slope_stats_b.json','slope'),('athletes/distributions/summary_c.json','athletes'),('athletes/margins/summary_d.json','margins'),('literature/audit_summary.json','literature'),('wind/summary-b.json','wind'),('robustness/SUMMARY-e.json','robustness')]:flatten(js(name),prefix,name)
    raw=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False);raw['rt_ms']=pd.to_numeric(raw.rt,errors='coerce')*1000
    add('starts',len(raw),'data/starts.csv');valid=raw[raw.ruling.eq('valid')&raw.rt_ms.between(100,300)];add('valid',len(valid),'data/starts.csv#ruling=valid');add('championships',raw.championship.nunique(),'data/starts.csv');add('first_year',min(int(c[-4:]) for c in raw.championship),'data/starts.csv');add('last_year',max(int(c[-4:]) for c in raw.championship),'data/starts.csv');add('years',2025-1999,'data/starts.csv#year-span')
    fs=raw[raw.ruling=='FS'];era=raw[raw.championship.str[-4:].astype(int)>=2010]
    for key,val in [('fs',len(fs)),('fs_rt',fs.rt_ms.notna().sum()),('fs_era_missing',era[era.ruling=='FS'].rt_ms.isna().sum()),('fs_negative',(fs.rt_ms<0).sum()),('fs_46_78',fs.rt_ms.between(46,78).sum()),('fs_near',fs.rt_ms.between(90,99).sum()),('fs_79_99_other',len(fs[fs.championship.ne('WCH2022')&fs.rt_ms.between(79,99)])),('fs_above',int((fs.rt_ms>=100).sum())),('fs_label_ms',fs.loc[fs.rt_ms>=100,'rt_ms'].iloc[0]),('fs_near_min',fs.loc[fs.rt_ms.between(90,99),'rt_ms'].min()),('fs_near_max',fs.loc[fs.rt_ms.between(90,99),'rt_ms'].max()),('era_champs',era.championship.nunique())]:add(key,val,'data/starts.csv#recorded-false-starts')
    for v in [93,95,96,99]:add('reading_'+str(v),v,'data/starts.csv#recorded-near-limit-reading')
    counts=era.groupby('championship').size().to_numpy();N=len(era)
    logcomb=lambda n: gammaln(n+1)-gammaln(5)-gammaln(n-3)
    add('concentration_one_in',1/np.exp(logcomb(counts)-logcomb(N)).sum(),'data/starts.csv#equal-risk-allocation-without-replacement')
    off=csv('model/offsets.csv').set_index('championship')
    for c in ['WCH2022','WCH2025']:add('offset_'+c,abs(off.loc[c,'offset_ms']),'model/offsets.csv#'+c)
    p=csv('athletes/pairs/pair_summary_sorted_b.csv');z=p[(p.fast_champ=='WCH2022')&(p.slow_champ=='WCH2025')] if 'fast_champ' in p else p.iloc[[0]]
    # This pair has the largest offset difference in the sorted table.
    z=p.iloc[0]
    for key in ['n_athletes','faster','tied','slower','median_gap_ms']:add('extreme_pair_'+key,z[key],'athletes/pairs/pair_summary_sorted_b.csv#largest-offset-pair')
    timeline=csv('athletes/distributions/timeline_stats.csv').set_index('championship')
    for c in ['WCH2022','WCH2023','WCH2025']:add('median_'+c,timeline.loc[c,'median'],'athletes/distributions/timeline_stats.csv#'+c)
    lim=csv('model/mens_limits.csv');add('limit_min',lim.barrier_ms.min(),'model/mens_limits.csv');add('limit_max',lim.barrier_ms.max(),'model/mens_limits.csv');add('limit_span',lim.barrier_ms.max()-lim.barrier_ms.min(),'model/mens_limits.csv')
    for r in csv('model/shape_summary.csv').itertuples():
        for key in ['Eugene_per1000','median_per1000','probability_ratio','guard_cut','calibration_gap']:add('shape_'+r.family+'_'+key,getattr(r,key),'model/shape_summary.csv#'+r.family)
    sim=csv('model/hold_simulation.csv').iloc[0];add('hold_sim_pct',100*sim.p_absge,'model/hold_simulation.csv#primary-absolute-correlation');add('hold_sim_positive_pct',100*sim.p_ge,'model/hold_simulation.csv#primary-positive-correlation')
    for r in csv('literature/noise_curve.csv').itertuples():
        if r.balanced_equivalent_n_per_group in [1,2,9]:add('noise_'+str(int(r.balanced_equivalent_n_per_group)),r.F95_ms,'literature/noise_curve.csv')
    cuts=csv('literature/placebos/unique_calendar_year_cuts.csv');add('calendar_cuts',len(cuts),'literature/placebos/unique_calendar_year_cuts.csv');add('significant_calendar_cuts',(cuts.p_welch<.05).sum(),'literature/placebos/unique_calendar_year_cuts.csv')
    for r in csv('literature/placebos/design_summary.csv').itertuples():add('placebo_'+r.design,100*r.share_p_welch_lt_05,'literature/placebos/design_summary.csv#'+r.design)
    for r in csv('literature/contrasts/contrasts.csv').itertuples():
        for k in ['pooled_estimate','within_estimate','within_lo95','within_hi95']:add('contrast_'+r.case_id+'_'+k,getattr(r,k),'literature/contrasts/contrasts.csv#'+r.case_id)
    table=csv('impact/tables/paper_scoreboard_d.csv')
    for r in table.itertuples():
        for k in ['wrong_flags_per_championship','worst_to_median_odds','early_starts_passing_pct','reviews_per_championship','legitimate_finalists_flagged','legitimate_semifinalists_flagged']:add('policy_'+r.cohort+'_'+r.policy+'_'+k,getattr(r,k),'impact/tables/paper_scoreboard_d.csv#'+r.cohort+'/'+r.policy)
    stakes=csv('impact/tables/stakes_by_championship_d.csv');z=stakes[(stakes.setting=='actual')&(stakes.championship=='WCH2022')&(stakes.policy=='current')].iloc[0];add('Eugene_any_finalist_pct',z.any_legitimate_finalist_flagged_pct,'impact/tables/stakes_by_championship_d.csv#actual/Eugene/current')
    for r in csv('lanes/start_line_comparison.csv').itertuples():add('line_'+r.championship+'_'+r.line,abs(r.difference_ms),'lanes/start_line_comparison.csv')
    u6=csv('lanes/u6_recount.csv');z=u6[u6.champ=='WCH2025'].iloc[0];add('dual_athletes',z.n_pairs,'lanes/u6_recount.csv');add('dual_gap',z.gap_ms,'lanes/u6_recount.csv');add('other_dual_max',u6[u6.champ!='WCH2025'].gap_ms.max(),'lanes/u6_recount.csv');add('other_dual_min',abs(u6[u6.champ!='WCH2025'].gap_ms.min()),'lanes/u6_recount.csv')
    sl=csv('lanes/tokyo_slopes_by_day_event.csv')
    for estimator in ['race_centered','within_athlete']:
        z=sl[(sl.subset=='all')&(sl.estimator==estimator)].iloc[0]
        for k in ['b','lo_cluster','hi_cluster']:add('lane_'+estimator+'_'+k,z[k],'lanes/tokyo_slopes_by_day_event.csv')
    scan=csv('lanes/source_family_scan.csv');add('scan_lines',len(scan),'lanes/source_family_scan.csv');add('scan_significant',(scan.p_holm<.05).sum(),'lanes/source_family_scan.csv');z=scan[(scan.champ=='WCH2025')&(scan.line=='100m_line')].iloc[0];add('lane_p_holm',z.p_holm,'lanes/source_family_scan.csv')
    force=csv('lanes/force_trace_slopes.csv');z=force[(force.champ=='WCH2025')&(force.line=='100m_line')&(force.outcome=='onset_ms')].iloc[0];add('onset_lane_slope',z.b,'lanes/force_trace_slopes.csv')
    force=csv('model/force_trace_medians_and_intervals.csv')
    for c in ['WCH2022','WCH2025']:add('onset_'+c,force[force.championship==c].iloc[0].push_onset_median_ms,'model/force_trace_medians_and_intervals.csv')
    add('sound_lane_ms',1000*1.22/343,'lane-width 1.22 m / sound speed 343 m/s','design calculation')
    odds=csv('lanes/lane_false_start_odds.csv')
    for k in [2,9]:add('lane_limit_'+str(k),odds[(odds.model=='source')&(odds.lane==k)].iloc[0].limit_1_in_1000_ms,'lanes/lane_false_start_odds.csv#source')
    profile=csv('lanes/lane_profiles.csv');a=profile[(profile.champ=='WCH2025')&(profile.line=='100m_line')&(profile.metric=='race_adjusted')].set_index('lane');add('lane9_vs2to4',a.loc[9,'mean']-a.loc[[2,3,4],'mean'].mean(),'lanes/lane_profiles.csv#race-adjusted')
    for r in csv('lanes/finish_summary.csv').itertuples():
        for k in ['medal_membership_changes','qualification_entries','final_rank_changes']:add('finish_'+r.model+'_'+k,getattr(r,k),'lanes/finish_summary.csv')
    cp=csv('live/table_checkpoints.csv');details=csv('live/table_eugene_detail.csv');z=details[details.checkpoint=='eod_2022-07-15'].iloc[0]
    add('live_Eugene_day1_n',z.n,'live/table_eugene_detail.csv');add('live_Eugene_day1',abs(z.median_ms),'live/table_eugene_detail.csv')
    day_one=pd.Timestamp(z.checkpoint.removeprefix('eod_'))
    hurdle_dates=pd.to_datetime(raw.loc[raw.championship.eq('WCH2022')&raw.event.eq('110mH')&raw['round'].eq('F'),'date']).dropna().unique()
    assert len(hurdle_dates)==1
    add('live_Eugene_day1_to_hurdles_final_days',(pd.Timestamp(hurdle_dates[0])-day_one).days,'data/starts.csv#WCH2022-110mH-final; live/table_eugene_detail.csv#day-one')
    eugene_dates=sorted(pd.to_datetime(raw.loc[raw.championship.eq('WCH2022')&raw.date.ne(''),'date']).unique())
    add('live_Eugene_day1_index',eugene_dates.index(day_one)+1,'data/starts.csv#WCH2022-date-order; live/table_eugene_detail.csv#checkpoint')

    bounds=json.loads(z['95ci']);add('live_Eugene_ci_lo',abs(bounds[1]),'live/table_eugene_detail.csv');add('live_Eugene_ci_hi',abs(bounds[0]),'live/table_eugene_detail.csv')
    for c in ['WCH2025','OG2020']:
        a=cp[(cp.championship==c)&cp.checkpoint.str.startswith('eod_')].sort_values('date');add('live_'+c+'_day1',abs(a.iloc[0].median_ms),'live/table_checkpoints.csv')
    flags=csv('live/table_flag_rule.csv');add('live_alarms',(flags.flag_fires=='yes').sum(),'live/table_flag_rule.csv');add('live_silent',(flags.flag_fires=='no').sum(),'live/table_flag_rule.csv')
    import live
    allrows=live.load_starts();db={}
    for r in allrows:
        if r['ruling']=='valid' and r['rt']:db.setdefault((r['athlete'],r['event_type'],r['championship']),[]).append(float(r['rt']))
    result=live.process_championship('WCH2022',allrows,db);after=[x for x in result['timeline'] if x['n']>=50]
    add('live_complete_path_max_distance',max(abs(x['median']-result['final_median']) for x in after),'data/starts.csv#full-sequential-Eugene-path')
    add('live_complete_path_max_change',max(x['median'] for x in after)-min(x['median'] for x in after),'data/starts.csv#full-sequential-Eugene-path')
    # An unadjusted companion provides the observable-controls comparison.
    import systematic as S,lmm as L
    d,_=S.h2_sample(False)
    for label,formula in [('unadjusted','1'),('sex_round_event',S.FX_NOCHAMP)]:
        f=L.fit_formula(formula,d,'rt_ms',['comp_year','race_id','athlete_id2'],method='REML');add('controls_'+label,np.sqrt(f.var_comp['comp_year']),'data/derived/#REML-'+label)
    add('variance_share_percent',100*js('model/model.json')['variance_share'],'model/model.json#variance_share')
    add('guard_width',1.645*js('model/model.json')['u'],'model/model.json#u')
    for prefix in ['WCH','OG','WIC']:add('count_'+prefix,raw[raw.championship.str.startswith(prefix)].championship.nunique(),'data/starts.csv#championship-type')
    add('count_modern',raw[raw.championship.str[-4:].astype(int)>=2015].championship.nunique(),'data/starts.csv#modern-championships')
    add('count_force_champs',len(csv('model/force_trace_medians_and_intervals.csv')),'model/force_trace_medians_and_intervals.csv')
    wind=pd.read_csv(ROOT/'data/wind/marks.csv',keep_default_na=False);z=wind[wind.event.isin(['100m','200m','100mH','110mH'])&wind.status.eq('OK')&wind.wind.ne('')]
    add('count_wind_marks',len(z),'data/wind/marks.csv#outdoor-OK-with-wind');add('count_outdoor_champs',z.groupby(['comp','year']).ngroups,'data/wind/marks.csv')
    for champ in ['Tokyo','Eugene']:
        code='WCH2025' if champ=='Tokyo' else 'WCH2022'
        add(champ+'_early_pass',100*(1-np.clip((100-off.loc[code,'offset_ms']-80)/20,0,1)),'model/offsets.csv#uniform-80-to-100-challenge')
    w=js('wind/summary-b.json');add('wind_median_seconds',w['verified_pairs_median_worth_ms']/1000,'wind/summary-b.json');add('wind_max_seconds',w['verified_pairs_largest_worth_ms']/1000,'wind/summary-b.json')
    scores=pd.read_csv(ROOT/'data/wind/scoring.csv');add('score_first',scores.iloc[0].displayed_points,'data/wind/scoring.csv','supplied score');add('score_second',scores.iloc[1].displayed_points,'data/wind/scoring.csv','supplied score');add('score_difference',scores.iloc[0].displayed_points-scores.iloc[1].displayed_points,'data/wind/scoring.csv','supplied score');add('continuous_score_difference',6*(2.1-2),'6 points per m/s times excess above 2 m/s','design calculation')
    codes=pd.read_csv(ROOT/'data/literature/rule_changes.csv');a=codes.reported_direction
    for key,mask in [('slower',a.str.startswith('slower')),('faster',a.str.startswith('faster')),('none',a.isin(['none','mixed_signs_not_significant']))]:add('literature_rules_'+key,mask.sum(),'data/literature/rule_changes.csv','supplied judgment')
    man=pd.read_csv(ROOT/'data/hold_annotations.csv');wf=pd.read_csv(ROOT/'data/derived/rt_waveform.csv');man=man[(man.clean.astype(str)=='1')&man.attempt_status.eq('valid')];wf=wf[wf.wf_ok.astype(str).str.lower().isin(['true','1'])];z=man.merge(wf[['race_id','wf_attempt','wf_ready_time_s']],on='race_id');z=z[z.attempt.eq(z.wf_attempt)];z['offset']=z.t_gun-z.t_set_on-z.wf_ready_time_s;z=z[z.offset.notna()]
    add('calibration_offset_s',z.offset.mean(),'data/hold_annotations.csv#gun-minus-set-minus-ready','supplied annotation');add('calibration_n',len(z),'data/hold_annotations.csv#paired-valid');add('calibration_champs',z.race_id.str.split('-').str[0].nunique(),'data/hold_annotations.csv#paired-valid')
    add('count_other_champs',raw.championship.nunique()-2,'data/starts.csv#excluding-two-extremes')
    add('count_other_era_champs',era.championship.nunique()-1,'data/starts.csv#other-era-championships')
    add('count_recent_outdoor_refs',raw[raw.championship.str[-4:].astype(int).ge(2015)&~raw.championship.str.startswith('WIC')].championship.nunique()-1,'data/starts.csv#other-modern-outdoor-championships')
    add('hold_champs',csv('model/hold_rows.csv').comp_year.nunique(),'model/hold_rows.csv')
    for value in [93,95,96,99]:add('reading_seconds_'+str(value),value/1000,'data/starts.csv#recorded-near-limit')
    near=fs[fs.rt_ms.between(90,99)]
    for rd in ['F','SF','PR']:add('near_round_'+rd,near['round'].eq(rd).sum(),'data/starts.csv#near-limit-round')
    add('near_three_same_date',near.groupby('date').size().max(),'data/starts.csv#near-limit-date')
    add('lane_days',pd.read_csv(ROOT/'data/derived/rt_athletes.csv').query("comp=='WCH' and year==2025 and event in ['100m','100mH']").merge(pd.read_csv(ROOT/'data/derived/races.csv')[['race_id','date']],on='race_id').date.nunique(),'data/derived/#Tokyo-100m-line-dates')
    add('added_championships',raw.championship.nunique()-5,'data/starts.csv#18-minus-five-literature-comparator')
    import rtdist as RT
    points=js('model/point_fits.json');model=js('model/model.json')
    for family in ['exgauss','slognorm','swald']:
        limits=csv('model/limits.csv');limits=limits[limits.family==family]
        add('shape_'+family+'_limit_min',limits.barrier_ms.min(),'model/limits.csv#'+family);add('shape_'+family+'_limit_max',limits.barrier_ms.max(),'model/limits.csv#'+family);add('shape_'+family+'_limit_span',limits.barrier_ms.max()-limits.barrier_ms.min(),'model/limits.csv#'+family)
        refs={z['label']:z['params'] for z in points if z['role']=='reference' and z['family']==family}
        field=era.copy();field['composition_ms']=field['round'].map(model['rounds'])+field.event_type.map(model['events']);eugene=0.;other=0.
        for (champ,sex,comp),cell in field.groupby(['championship','sex','composition_ms']):
            shift=off.loc[champ,'offset_ms']+comp;value=len(cell)*(RT.cdf(family,refs[sex],(100-shift)/1000)-RT.cdf(family,refs[sex],(90-shift)/1000))
            if champ=='WCH2022':eugene+=value
            else:other+=value
        add('shape_'+family+'_near_Eugene',eugene,'model/point_fits.json#era-fields/'+family);add('shape_'+family+'_near_other11',other,'model/point_fits.json#era-fields/'+family)
    extreme_years=[int(str(off.offset_ms.idxmin())[-4:]),int(str(off.offset_ms.idxmax())[-4:])]
    add('extreme_recency_years',int(raw.championship.str[-4:].max())-min(extreme_years)+1,'model/offsets.csv#extreme-championship-years')
    reconciliation=csv('lanes/slope_reconciliation.csv')
    for label,key in [('combined_straight','combined_adjusted_lane'),('100m_line','straight100_adjusted_lane')]:
        z=reconciliation[(reconciliation['sample']==label)&reconciliation.outcome.eq('adjusted')].iloc[0];add(key,z.b,'lanes/slope_reconciliation.csv#'+label+'/athlete-adjusted')
    z=pd.read_csv(ROOT/'data/derived/rt_athletes.csv');z=z[z.comp.eq('WCH')&z.year.eq(2025)&z.event.isin(['100m','100mH','110mH'])];z=z.merge(pd.read_csv(ROOT/'data/derived/races.csv')[['race_id','date']],on='race_id');add('combined_lane_days',z.date.nunique(),'data/derived/#Tokyo-home-straight-dates')
    later=[q for key,q in result['checkpoints'].items() if key.startswith('eod_') and q['date']>min(x['date'] for x in result['timeline'])]
    checkpoint_rows=[dict(date=q['date'],estimate_ms=q['median'],final_ms=result['final_median'],distance_ms=abs(q['median']-result['final_median'])) for q in later]
    pd.DataFrame(checkpoint_rows).to_csv(OUT/'live/end_of_day_distances.csv',index=False)
    add('live_eod_max_distance',max(q['distance_ms'] for q in checkpoint_rows),'live/end_of_day_distances.csv#later-days-to-final')
    prospective=pd.read_csv(OUT/'prospective/table_C.csv')
    for row in prospective.itertuples():
        for column in ['wrong_flags_per_championship','early_starts_passing_pct','reviews_per_championship','wrong_flags_zero_review_success','wrong_flags_half_review_success','wrong_flags_current_fallback','worst_to_median_chances']:
            add('prospective_'+row.cohort+'_'+row.policy+'_'+column,getattr(row,column),'prospective/table_C.csv#'+row.cohort+'/'+row.policy)
    z=prospective[prospective.cohort.eq('history_9')].set_index('policy')
    add('prospective_reduction_pct',100*(1-z.loc['W','wrong_flags_per_championship']/z.loc['current','wrong_flags_per_championship']),'prospective/table_C.csv#history-nine/current-versus-W')
    cases=pd.read_csv(OUT/'prospective/eugene_cases.csv')
    for version in ['W','L']:
        q=cases[cases.version.eq(version)]
        add('prospective_'+version+'_Eugene_cleared',q.outcome.eq('no timing flag').sum(),'prospective/eugene_cases.csv#'+version)
        for reading in [96,95,93,99]:
            r=q[q.rt_ms.round().eq(reading)].iloc[0]
            add('prospective_'+version+'_reading_'+str(reading)+'_flagged',int(r.outcome=='timing flag'),'prospective/eugene_cases.csv#'+version+'/'+str(reading))
    alarms=pd.read_csv(OUT/'prospective/alarms.csv')
    r=alarms[alarms.championship.eq('WCH2022')&alarms.version.eq('W')].iloc[0]
    add('prospective_Eugene_initial_limit',100+np.floor(r.alarm_estimate_ms+.5),'prospective/alarms.csv#Eugene/whole')
    freeze=pd.read_csv(OUT/'prospective/freezes.csv')
    r=freeze[freeze.championship.eq('WCH2025')&freeze.version.eq('W')&freeze.scope.eq('whole_to_bend200')&freeze.freeze.eq('day1')].iloc[0]
    add('prospective_Tokyo_day1_bend_error',r.error_ms,'prospective/freezes.csv#Tokyo/whole-to-bend/day-one')
    timeline=pd.read_csv(OUT/'prospective/timeline.csv')
    frozen=pd.read_csv(OUT/'prospective/day1_frozen_decisions.csv')
    q=frozen[frozen.championship.eq('WCH2025')&frozen.version.eq('W')&frozen.line.eq('bend200')]
    add('prospective_W_Tokyo_frozen_bend_flags',int((q.ruling.eq('valid')&q.rt_ms.ge(100)&q.outcome.eq('timing flag')).sum()),'prospective/day1_frozen_decisions.csv#Tokyo/W/bend/new-legal-flags')
    add('prospective_W_Tokyo_frozen_limit',float(q.limit_ms.iloc[0]),'prospective/day1_frozen_decisions.csv#Tokyo/W/bend/limit')
    q=timeline[timeline.championship.eq('OG2020')&timeline.version.eq('L')]
    add('record_OG2020_changed',int(q.point_change.sum()),'prospective/timeline.csv#OG2020/L/point-changes')
    for version in ['W','L']:
        z=timeline[timeline.championship.eq('WCH2025')&timeline.version.eq(version)]
        add('prospective_'+version+'_Tokyo_new_legal_flags',((z.ruling=='valid')&(z.rt_ms>=100)&z.outcome.eq('timing flag')).sum(),'prospective/timeline.csv#Tokyo/'+version)
        add('prospective_'+version+'_Tokyo_reviews',z.review.sum(),'prospective/timeline.csv#Tokyo/'+version)
        bend=z[z.line.eq('bend200')]
        add('prospective_'+version+'_Tokyo_bend_flags',((bend.ruling=='valid')&(bend.rt_ms>=100)&bend.outcome.eq('timing flag')).sum(),'prospective/timeline.csv#Tokyo/'+version+'/bend')
    add('prospective_history_count',timeline.championship.nunique(),'prospective/timeline.csv#history-championships')
    draws=off.offset_ms.to_numpy()[None,:]+np.random.default_rng(20261129).normal(size=(100000,len(off)))*off.se_ms.to_numpy()[None,:]
    ref=js('model/reference.json');p=ref['M_exgauss']['params']
    from scipy.stats import exponnorm
    chances=exponnorm.cdf((100-draws)/1000,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma'])
    gaps=chances.max(axis=1)/np.median(chances,axis=1)
    bounds=np.quantile(gaps,[.025,.975])
    add('chance_gap_low',bounds[0],'model/offsets.csv#100000-independent-offset-draws/chance-ratio')
    add('chance_gap_high',bounds[1],'model/offsets.csv#100000-independent-offset-draws/chance-ratio')
    pd.DataFrame([dict(statistic='chance ratio',point=float(csv('model/shape_summary.csv').query("family=='exgauss'").iloc[0].probability_ratio),low=bounds[0],high=bounds[1],draws=100000,seed=20261129)]).to_csv(OUT/'robustness/chance_ratio_interval.csv',index=False)
    for version in ['W','L']:
        q=timeline[timeline.version.eq(version)]
        cleared=q[q.ruling.eq('FS')&q.rt_ms.lt(100)&q.outcome.eq('no timing flag')]
        add('record_'+version+'_cleared',len(cleared),'prospective/timeline.csv#'+version+'/recorded-FS-no-longer-flagged')
        add('record_'+version+'_new_legal_flags',int((q.ruling.eq('valid')&q.rt_ms.ge(100)&q.outcome.eq('timing flag')).sum()),'prospective/timeline.csv#'+version+'/new-legal-flags')
        add('record_'+version+'_reviews',int(q.review.sum()),'prospective/timeline.csv#'+version+'/reviews')
        for reading in [95,93,99]:
            z=cleared[cleared.championship.eq('WCH2022')&cleared.rt_ms.round().eq(reading)].iloc[0]
            add('record_'+version+'_Eugene_'+str(reading)+'_limit',z.limit_ms,'prospective/timeline.csv#Eugene/'+version+'/'+str(reading))
    for champ in ['WCH2022','WCH2025','OG2020']:
        z=alarms[alarms.version.eq('L')&alarms.championship.eq(champ)]
        add('record_'+champ+'_line_alarms',int(z.alarm_fired.sum()),'prospective/alarms.csv#'+champ+'/L')
        for row in z.itertuples():
            add('alarm_'+champ+'_'+row.scope,int(row.alarm_fired),'prospective/alarms.csv#'+champ+'/'+row.scope)
            if row.alarm_fired:
                add('alarm_'+champ+'_'+row.scope+'_day',int(row.alarm_date[-2:]),'prospective/alarms.csv#'+champ+'/'+row.scope+'/day')
    add('prospective_silent_history_count',int((~alarms[alarms.version.eq('L')].groupby('championship').alarm_fired.any()).sum()),'prospective/alarms.csv#L/silent-championships')
    cleared=timeline[timeline.version.eq('L')&timeline.ruling.eq('FS')&timeline.rt_ms.lt(100)&timeline.outcome.eq('no timing flag')]
    add('record_L_cleared_same_day',int(cleared.date.nunique()==1),'prospective/timeline.csv#L/cleared-dates')
    add('record_L_cleared_day',int(cleared.iloc[0].date[-2:]),'prospective/timeline.csv#L/cleared-day')
    add('record_L_cleared_championships',cleared.championship.nunique(),'prospective/timeline.csv#L/cleared-championships')
    ties=csv('wind/round-wind-scale-b.csv')
    add('wind_excluded_tie_rounds',int((ties.raw_boundary_tie|ties.normalized_boundary_tie).sum()),'wind/round-wind-scale-b.csv#boundary-ties')
    rows.extend(csv('equations/metrics.csv').to_dict('records'))
    rows.extend(csv('comparison/metrics.csv').to_dict('records'))
    rows.extend(csv('medals/metrics.csv').to_dict('records'))
    rows.extend(csv('extension_metrics.csv').to_dict('records'))
    rows.extend(csv('medal_margins/metrics.csv').to_dict('records'))
    rows.extend(csv('line_shifts/metrics.csv').to_dict('records'))
    lookup={r['metric']:r['value']for r in rows}
    for key,num,den in [('percent.extreme_slower','extreme_pair_faster','extreme_pair_n_athletes'),('percent.pair_majority','pairs.pairs_majority_faster','pairs.n_pairs'),('percent.median_rank','scales.all.slow_readings_above_fast_median','scales.all.slow_n')]:
        add(key,100*lookup[num]/lookup[den],'regenerated count '+num+' / '+den,'derived percentage')
    finish=csv('lanes/finish_adjustments.csv');pair=finish[finish.model.eq('source')&finish.event.eq('100mH')&finish.sex.eq('W')&finish['round'].eq('F')&finish.lane.isin([2,9])]
    assert len(pair)==2 and pair.finish_s.nunique()==1
    add('lanes.tokyo_hurdles_shared_finish_s',pair.finish_s.iloc[0],'lanes/finish_adjustments.csv#source/100mH/W/F/lanes2and9')
    add('lanes.tokyo_hurdles_lower_place',pair.old_rank.min(),'lanes/finish_adjustments.csv#source/100mH/W/F/lanes2and9/old_rank')
    add('lanes.tokyo_hurdles_upper_place',pair.old_rank.max(),'lanes/finish_adjustments.csv#source/100mH/W/F/lanes2and9/old_rank')
    z=csv('lanes/finish_summary.csv');z=z[z.model.eq('source')].iloc[0]
    add('lanes.tokyo_changed_time_qualifiers',z.qualification_entries,'lanes/finish_summary.csv#source/qualification_entries')
    add('lanes.tokyo_changed_medals',z.medal_order_changes,'lanes/finish_summary.csv#source/medal_order_changes')
    for path in ['wind_rounding','research_randomization','capture_recapture','finishing_speeds','wind_extended','derived_statements','shape_evidence','band_evidence','count_evidence','split_evidence','timetable','wording_checks','af_attribution','checks/af_attribution','af_alarm','af_statistics','af_wind_held_out','af_lane_validation']:
        rows.extend(csv(path+'/metrics.csv').to_dict('records'))
    rows.extend(csv('limit_bootstrap/metrics.csv').to_dict('records'))
    rows.extend(csv('operating_range/metrics.csv').to_dict('records'))
    for folder in ['af_attribution','af_alarm']:rows.extend(csv(folder+'/af3_metrics.csv').to_dict('records'))
    pd.DataFrame(rows).to_csv(OUT/'metrics.csv',index=False,lineterminator='\n')
    print(f'{len(rows)} traceable numeric metrics generated.',flush=True)
if __name__=='__main__':main()
