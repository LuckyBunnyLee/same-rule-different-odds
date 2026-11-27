"""Traceable metrics for finishing-time, scale, search and all-event wind results."""
from pathlib import Path
import os,json
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    metrics=[]
    def add(key,value,source,scope='regenerated extended analysis'):
        metrics.append(dict(metric=key,value=float(value),source=source,scope=scope))
    def csv(p):return pd.read_csv(OUT/p)
    def js(p):return json.loads((OUT/p).read_text())
    for prefix,path in [('scales','scales/summary.json'),('search','search/summary.json')]:
        for k,v in js(path).items():add(prefix+'.'+k,v,path+'#'+k)
    for r in csv('scales/median_ranks.csv').to_dict('records'):
        for k,v in r.items():
            if k!='sample':add('scales.'+r['sample']+'.'+k,v,'scales/median_ranks.csv#'+r['sample'])
    for r in csv('finishing/lane_fixed_effects.csv').to_dict('records'):
        if r['championship']=='WCH2025' and r['line']=='100m_line':
            label='finish' if r['outcome']=='finish_ms' and not r['matched_reactions'] else 'finish_matched' if r['outcome']=='finish_ms' else r['outcome']
            for k in ['b','lo','hi','n','athletes','clusters']:add('finish.lane.'+label+'.'+k,r[k],'finishing/lane_fixed_effects.csv#WCH2025/100m_line/'+label)
    for label,path in [('between','between_transfer'),('contrast','tokyo_100_200_contrast')]:
        for k,v in js('finishing/'+path+'.json').items():
            if isinstance(v,(int,float)):add('finish.'+label+'.'+k,v,'finishing/'+path+'.json#'+k)
    a=csv('finishing/championship_time_replays.csv');z=a[a.kind.eq('final_winner')]
    add('finish.winning_pairs',z.championship_pairs.sum(),'finishing/championship_time_replays.csv#final_winner');add('finish.winning_reversals',z.strict_reversals.sum(),'finishing/championship_time_replays.csv#final_winner')
    a=csv('finishing/same_athlete_summary.csv');z=a[a.scope.eq('Eugene2022_Tokyo2025')].iloc[0]
    for k in ['pairs','athletes','strict_reversals']:add('finish.same_athlete.'+k,z[k],'finishing/same_athlete_summary.csv#two-extremes')
    a=csv('finishing/start_line_shifts.csv')
    for r in a.itertuples():
        add('finish.shift.'+r.championship+'.'+r.line,r.shift_ms,'finishing/start_line_shifts.csv#'+r.championship+'/'+r.line)
        add('finish.shift_abs.'+r.championship+'.'+r.line,abs(r.shift_ms),'finishing/start_line_shifts.csv#'+r.championship+'/'+r.line)
    lines=a[a.line.eq('100m_line')].set_index('championship')
    add('finish.shift_span_ms',lines.loc['WCH2025','shift_ms']-lines.loc['WCH2022','shift_ms'],'finishing/start_line_shifts.csv#WCH2025-minus-WCH2022')
    a=csv('finishing/wind_equivalents.csv');z=a[a.delay_ms.eq(51)].iloc[0]
    for k in ['delay_ms','tailwind_at_10s_mps','headwind_at_10s_mps']:add('finish.wind.'+k,z[k],'finishing/wind_equivalents.csv#51ms')
    add('finish.wind_to_usual_gap',z.tailwind_at_10s_mps/js('wind/summary-b.json')['verified_pairs_median_wind_difference_mps'],'finishing/wind_equivalents.csv#51ms; wind/summary-b.json#median-wind-gap')
    add('finish.wind_worth_ratio',z.delay_ms/js('wind/summary-b.json')['verified_pairs_median_worth_ms'],'finishing/wind_equivalents.csv#51ms; wind/summary-b.json#median-wind-worth-ms')
    a=csv('finishing/medal_deterministic_candidate_probabilities.csv');z=a[a.metric.eq('winner')&a.at_least.eq(3)].iloc[0]
    add('finish.medals.all_three',z.all_candidates_change_probability,'finishing/medal_deterministic_candidate_probabilities.csv#winner/all-three')
    add('finish.medals.at_least_two',js('finishing/medal_probabilities.json')['winner']['2'],'finishing/medal_probabilities.json#winner/at-least-two')
    add('finish.medals.at_least_two_pct',100*js('finishing/medal_probabilities.json')['winner']['2'],'finishing/medal_probabilities.json#winner/at-least-two')
    marks=pd.read_csv(ROOT/'data/wind/marks.csv',keep_default_na=False)
    for c,y in [('WCH',2019),('WCH',2025),('OG',2020)]:
        for sex in ['M','W']:
            z=marks[marks.comp.eq(c)&marks.year.eq(y)&marks.event.eq('100m')&marks.sex.eq(sex)&marks['round'].eq('F')&marks.place.astype(str).eq('1')]
            add(f'finish.winning.{c}{y}.{sex}',float(z.iloc[0].result),'data/wind/marks.csv#'+c+str(y)+'/100m/'+sex+'/F/1')
    p=csv('finishing/championship_time_replay_pairs.csv')
    for sex,c in [('W','OG2020'),('M','WCH2019')]:
        z=p[p.event.eq('100m')&p.sex.eq(sex)&p.kind.eq('final_winner')&p.championship_i.eq(c)&p.championship_j.eq('WCH2025')].iloc[0]
        add('finish.winning_adjusted_gap_s.'+sex,abs(z.adjusted_i_ms-z.adjusted_j_ms)/1000,'finishing/championship_time_replay_pairs.csv#'+c+'/WCH2025/100m/'+sex)
    for r in csv('wind_all/summary.csv').to_dict('records'):
        for k,v in r.items():
            if k!='event':add('wind_all.'+r['event']+'.'+k,v,'wind_all/summary.csv#'+r['event'])
    for r in csv('wind_all/wind_statistics.csv').to_dict('records'):
        for k,v in r.items():
            if k not in ['event','population']:add('wind_all.'+r['event']+'.'+r['population']+'.'+k,v,'wind_all/wind_statistics.csv#'+r['event']+'/'+r['population'])
    a=csv('wind_all/exclusion_counts.csv')
    for r in a[a.event.eq('ALL')].itertuples():add('wind_all.excluded.'+r.reason,r.rounds,'wind_all/exclusion_counts.csv#ALL/'+r.reason)
    a=csv('wind_all/rounds.csv');z=a[~a.verified_replay]
    add('wind_all.excluded.any_tie',int((z.raw_boundary_tie|z.adjusted_boundary_tie).sum()),'wind_all/rounds.csv#excluded/any-tie')
    a=csv('wind_all/changed_place_pairs.csv');z=a[a.event.eq('110mH')&a.comp.eq('WCH')&a.year.eq(2022)&a['round'].eq('SF')].sort_values('adjusted_gap_ms',ascending=False)
    add('wind_all.case.hurdles_changes',len(z),'wind_all/changed_place_pairs.csv#2022/110mH/SF')
    for i,r in enumerate(z.itertuples(),1):
        add('wind_all.case.hurdles_gap_ms_'+str(i),r.adjusted_gap_ms,'wind_all/changed_place_pairs.csv#2022/110mH/SF/'+str(i));add('wind_all.case.hurdles_wind_'+str(i),r.outgoing_wind_mps,'wind_all/changed_place_pairs.csv#2022/110mH/SF/'+str(i))
        add('wind_all.case.hurdles_gap_s_'+str(i),r.adjusted_gap_ms/1000,'wind_all/changed_place_pairs.csv#2022/110mH/SF/'+str(i))
    z=a[a.event.eq('100m')&a.comp.eq('WCH')&a.year.eq(2023)&a.sex.eq('M')&a['round'].eq('SF')].iloc[0]
    for k in ['outgoing_time_s','incoming_time_s','outgoing_wind_mps','incoming_wind_mps']:
        add('wind_all.case.sprint_'+k,abs(z[k]),'wind_all/changed_place_pairs.csv#2023/M/100m/SF/'+k)
    add('wind_all.case.sprint_gap_s',z.adjusted_gap_ms/1000,'wind_all/changed_place_pairs.csv#2023/M/100m/SF/adjusted_gap_ms')
    for event,coeff in [('200m',.090),('100mH',.093),('110mH',.093)]:
        add('wind_all.coefficient.'+event,coeff,'src/wind_all.py#correction');add('wind_all.quadratic.'+event,.010,'src/wind_all.py#correction')
    add('wind_all.rounding_wind',.10,'src/wind_all.py#bounds; preceding tenth, upper endpoint printed');add('wind_all.rounding_time',.01,'src/wind_all.py#bounds')
    a=csv('lanes/finish_adjustments.csv');z=a[a.model.eq('source')&a.event.eq('100mH')&a.sex.eq('W')&a['round'].eq('F')&a.lane.isin([2,9])]
    assert len(z)==2 and z.finish_s.nunique()==1
    add('finish_hurdles_time',z.finish_s.iloc[0],'lanes/finish_adjustments.csv#source/W/100mH/F/lanes-2-9')
    a=csv('medals/summary.csv');add('medals_gradient',a.loc[a.g_ms.eq(3.8),'g_ms'].iloc[0],'medals/summary.csv#g_ms')
    pd.DataFrame(metrics).to_csv(OUT/'extension_metrics.csv',index=False,lineterminator='\n');print(str(len(metrics))+' extended metrics generated.',flush=True)
if __name__=='__main__':main()
