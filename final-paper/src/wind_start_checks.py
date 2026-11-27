"""Independent raw recounts, regression algebra, field rules and new metric bindings."""
from pathlib import Path
from fractions import Fraction
import os,json,itertools,csv,math
import numpy as np
import pandas as pd
from scipy import stats
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR']);W=OUT/'wind_extended'

def read(p):return pd.read_csv(p,keep_default_na=False)
def load(p):return json.loads(p.read_text())

def main():
    metrics=[];checks=[]
    def add(key,value,source):
        metrics.append(dict(metric='new.'+key,value=float(value),source=source,scope='regenerated wind/start analysis'))
    def check(name,test,detail):
        assert test,(name,detail);checks.append(dict(check=name,passed=True,detail=detail))
    # Exact decimal legal counts, independent of the producer's Decimal comparisons.
    raw=list(csv.DictReader((ROOT/'data/starts.csv').open(encoding='utf-8')))
    valid=[]
    for r in raw:
        try:v=Fraction(r['rt'])
        except (ValueError,ZeroDivisionError):continue
        if r['ruling']=='valid' and Fraction(1,10)<=v<=Fraction(3,10):valid.append((r,v))
    comparisons=read(OUT/'near_limit/B-comparisons-f.csv');count=read(OUT/'near_limit/B-counts-f.csv')
    exact_cells=0
    for row in count.to_dict('records'):
        selected=[v for r,v in valid if r['championship']==row['championship'] and (row['population']=='both sexes' or r['sex']=='M')]
        assert len(selected)==row['n']
        for cutoff in [105,110,115,120]:assert sum(v<Fraction(cutoff,1000) for v in selected)==row['under_'+str(cutoff)];exact_cells+=1
    check('Exact legal near-limit counts',True,dict(cells=exact_cells))
    r=comparisons[comparisons.population.eq('both sexes')&comparisons.under_ms.eq(110)].iloc[0]
    for key in ['eugene_k','eugene_n','other17_k','other17_n','pooled_ratio','pooled_ci_low','pooled_ci_high','tokyo_k','tokyo_n']:add('near.'+key,r[key],'near_limit/B-comparisons-f.csv#both-sexes/110')
    add('near.other_championships',len(set(x['championship']for x,_ in valid))-1,'data/starts.csv#legal/championships')
    # Independently enumerate different-round combinations from the raw marks.
    marks=read(ROOT/'data/wind/marks.csv');meta=read(ROOT/'data/wind/race_metadata.csv')
    marks['time']=pd.to_numeric(marks.result,errors='coerce');marks['wind']=pd.to_numeric(marks.wind,errors='coerce')
    z=marks[marks.status.eq('OK')&marks.time.notna()&marks.wind.notna()].copy()
    conflict=set(z[z.duplicated(['athlete_id','comp','year','event','sex','round'],keep=False)].athlete_id)
    z=z[~z.athlete_id.isin(conflict)]
    pairs=set()
    for key,g in z.groupby(['athlete_id','comp','year','event','sex']):
        for a,b in itertools.combinations(g.to_dict('records'),2):
            if a['round']!=b['round']:pairs.add(tuple(sorted([a['mark_id'],b['mark_id']])))
    p=read(W/'pairs/all-pairs.csv')
    check('Raw pair identities',pairs=={tuple(sorted([r.mark_i,r.mark_j]))for r in p.itertuples()},dict(pairs=len(pairs)))
    high=p[p.wind_difference_mps.abs().ge(1-1e-9)]
    faster=int(((high.predicted_difference_s*high.observed_adjusted_difference_s)>0).sum())
    check('Favourable orientation',faster==273,dict(faster=faster,pairs=len(high)))
    add('pairs.count',len(p),'wind_extended/pairs/all-pairs.csv');add('pairs.athletes',p.athlete_id.nunique(),'wind_extended/pairs/all-pairs.csv')
    add('pairs.high_wind_count',len(high),'wind_extended/pairs/all-pairs.csv#wind-difference>=1');add('pairs.faster',faster,'wind_extended/pairs/all-pairs.csv#favourable-gain>0');add('pairs.faster_pct',100*faster/len(high),'wind_extended/pairs/all-pairs.csv#favourable-gain>0')
    cal=read(W/'pairs/calibration.csv');direct=read(W/'pairs/direct-estimates.csv')
    # Explicit transition centering and grouped score sums, independent of absorption.
    for row in cal.itertuples():
        a=p if row.event=='ALL'else p[p.event.eq(row.event)];groups=a.groupby('transition')
        x=a.predicted_difference_s-groups.predicted_difference_s.transform('mean');y=a.observed_difference_s-groups.observed_difference_s.transform('mean')
        b=float(x @ y/(x @ x));res=y-b*x;score=(x*res).groupby(a.athlete_id).sum();G=len(score);n=len(a);K=a.transition.nunique()+1
        se=math.sqrt(float(score @ score)/(float(x @ x)**2)*G/(G-1)*(n-1)/(n-K));half=stats.t.ppf(.975,G-1)*se
        check('Clustered calibration '+row.event,abs(b-row.b)<1e-10 and abs(b-half-row.lo)<1e-10 and abs(b+half-row.hi)<1e-10,dict(slope=b,se=se))
        for key in ['b','lo','hi','pairs_or_starts','athletes']:add('calibration.'+row.event+'.'+key,getattr(row,key),'wind_extended/pairs/calibration.csv#'+row.event)
    for row in direct.itertuples():
        for key in ['b','lo','hi','se','published_slope_at_calm_s_per_mps']:add('direct.'+row.event+'.'+key,getattr(row,key),'wind_extended/pairs/direct-estimates.csv#'+row.event)
        add('direct.'+row.event+'.gain',-row.b,'wind_extended/pairs/direct-estimates.csv#'+row.event)
        add('direct.'+row.event+'.published_gain',-row.published_slope_at_calm_s_per_mps,'wind_extended/pairs/direct-estimates.csv#'+row.event)
    variants=read(W/'variants/sensitivity.csv')
    for row in variants.itertuples():
        for key in ['places_changed','final_places_changed','final_places_changed_min','final_places_changed_max','new_boundary_ties']:add('variant.'+row.variant+'.'+key,getattr(row,key),'wind_extended/variants/sensitivity.csv#'+row.variant)
    intersection=load(W/'variants/intersection.json')
    for key in ['half_to_one_and_half_common_original_13','all_variants_including_own_common','final_places_min','final_places_max']:add('variant.'+key,intersection[key],'wind_extended/variants/intersection.json#'+key)
    # Independent point fields using sorted positions and admissible improving swaps.
    record=read(W/'rules/record-by-round.csv');am=read(OUT/'wind_all/analysis_marks.csv');co=read(OUT/'wind_all/rounds.csv')
    masks=0
    for row in co[co.verified_replay].itertuples():
        a=am[am.event.eq(row.event)&am.comp.eq(row.comp)&am.year.eq(row.year)&am.sex.eq(row.sex)&am['round'].eq(row.round)].set_index('mark_id')
        auto=set(a[a.qual.eq('Q')].index);old=set(a[a.qual.eq('q')].index);k=int(row.q_slots)
        ranking=a.sort_values(['zero_wind_time_s','mark_id']);eligible=ranking[~ranking.index.isin(auto)]
        point=set(eligible.index[:k]);fields={'R0_current':auto|old,'R1_adjusted':auto|point,'R4_ceiling':set(ranking.index[:len(auto)+k])}
        for margin in [.01,.02,.03]:
            selected=old.copy()
            while True:
                ins=[x for x in eligible.index if x not in selected];outs=[x for x in eligible.index if x in selected]
                if a.loc[outs[-1],'zero_wind_time_s']-a.loc[ins[0],'zero_wind_time_s']<=margin+1e-10:break
                selected.remove(outs[-1]);selected.add(ins[0])
            fields['R2_margin_'+str(round(margin*1000))+'ms']=auto|selected
        for r in record[record.cohort_id.eq(row.cohort_id)].itertuples():
            selected=set(r.selected_mark_ids.split(';'));assert len(selected)==len(auto)+k
            if r.rule!='R4_ceiling':assert auto<=selected
            if r.rule in fields:assert selected==fields[r.rule];masks+=1
            assert len(point-selected)==r.unfair_time_places_if_published_true
    check('Point policy fields and losses',True,dict(independent_fields=masks,all_fields=len(record)))
    for r in read(W/'rules/record-rollup.csv').itertuples():
        if r.scope=='ALL':
            for key in ['places_changed','unfair_if_published_true']:add('rule.'+r.rule+'.'+key,getattr(r,key),'wind_extended/rules/record-rollup.csv#ALL/'+r.rule)
    roll=read(W/'rules/uncertainty-rollup.csv')
    for model in ['published_scale','own_estimate_normal']:
        draws=read(W/'rules'/(model+'-total-draws.csv'))
        for r in roll[roll.model.eq(model)&roll.scope.eq('ALL')].itertuples():
            assert abs(draws[r.rule].mean()-r.expected_unfair)<1e-10
            for key in ['expected_unfair','mc_se']:add('rule.'+model+'.'+r.rule+'.'+key,getattr(r,key),'wind_extended/rules/uncertainty-rollup.csv#ALL/'+model+'/'+r.rule)
    check('Simulation joint means',True,dict(draws=len(draws),seed=20261127058))
    repeat=read(W/'repetition/by-championship.csv');add('wind.championships',len(repeat),'wind_extended/repetition/by-championship.csv');add('wind.final_championships',sum(repeat.changed_final_places>0),'wind_extended/repetition/by-championship.csv');add('wind.any_championships',sum(repeat.changed_time_places>0),'wind_extended/repetition/by-championship.csv')
    gaps=load(W/'stakes/summary.json');add('wind.median_gap_s',gaps['median_still_air_gap_ms']/1000,'wind_extended/stakes/summary.json');add('wind.gap_ratio',gaps['median_still_air_gap_ms']/20,'wind_extended/stakes/summary.json#median/20ms')
    sw=load(W/'start_wind/summary.json')
    for key in ['b','lo','hi']:add('start_wind.'+key,sw['within_slope'][key],'wind_extended/start_wind/summary.json#within_slope')
    add('start_wind.max_offset',sw['maximum_absolute_offset_change_ms'],'wind_extended/start_wind/summary.json')
    highwind=marks[marks.status.eq('OK')&marks.time.notna()&marks.wind.gt(2)]
    add('wind.over_two',len(highwind),'data/wind/marks.csv#status-OK/wind>2')
    results=load(OUT/'start_selection/A-results-f.json');selected=results['selection']['selected'];test=results['selected_test']
    for key in ['min_starts','threshold_ms','eugene_cleared','new_legal_flags']:add('selection.'+key,selected[key],'start_selection/selection-lock-f.json')
    add('selection.training_championships',len(results['selection']['selection_championships']),'start_selection/selection-lock-f.json')
    protocol=load(W/'rules/protocol.json');add('simulation.draws',protocol['draws'],'wind_extended/rules/protocol.json#draws')
    for key in ['new_legal_flags','cleared_fs','reviews','fs_outcome_changes','alarms']:add('selection.test.'+key,test['summary'][key],'start_selection/test-grid-f.csv#selected')
    alarms=test['alarms'];add('selection.test.alarm_championships',len(set(x['championship']for x in alarms)),'start_selection/test-alarms-f.csv#selected');add('selection.test.alarm_lines',len(set(x['line']for x in alarms)),'start_selection/test-alarms-f.csv#selected');add('selection.test.championships',len(results['test_championships']),'start_selection/A-results-f.json')
    check('Selected and other settings',selected['min_starts']==15 and selected['threshold_ms']==15 and all(r['new_legal_flags']==r['fs_outcome_changes']==0 for r in results['all_settings']),dict(settings=len(results['all_settings']),selected_reviews=test['summary']['reviews']))
    check('Independent default replay',results['validation']['default_outcome_errors']==[] and results['validation']['default_max_cut_difference_ms']<1e-9,results['validation']['default_control_decisions_matched'])
    add('selection.other_settings',len(results['all_settings'])-1,'start_selection/test-grid-f.csv');add('selection.other_legal_flags',sum(r['new_legal_flags']for r in results['all_settings']if not r['selected']),'start_selection/test-grid-f.csv');add('selection.other_fs_changes',sum(r['fs_outcome_changes']for r in results['all_settings']if not r['selected']),'start_selection/test-grid-f.csv')
    pd.DataFrame(metrics).to_csv(W/'metrics.csv',index=False,lineterminator='\n')
    (W/'validation.json').write_text(json.dumps(dict(passed=True,checks=checks,metrics=len(metrics)),indent=2)+'\n')
    print(len(checks),'independent checks;',len(metrics),'new metrics')
if __name__=='__main__':main()
