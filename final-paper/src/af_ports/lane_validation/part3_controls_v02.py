import os
from pathlib import Path
"""Race, athlete, prior-reaction and same-race finish controls with clustered SEs."""
from start_models_v02 import *

def main():
    allstarts,t=load_starts();result=[]
    def add(label,a,cov=['lane'],ath=False):
        result.append(dict(model=label,**fe_fit(a,cov,ath)))
    add('race_centered_all',t)
    add('athlete_and_race_FE',t,ath=True)
    other=allstarts[~allstarts.champ.eq('WCH2025')&allstarts.athlete_id.notna()]
    means=other.groupby(['athlete_id','sex','event','champ']).rt_ms.mean().groupby(['athlete_id','sex','event']).agg(history_mean_ms='mean',history_championships='size').reset_index()
    a=t.merge(means,on=['athlete_id','sex','event'],how='left',validate='many_to_one')
    a['finish_relative_ms']=a.finish_ms-a.groupby('race_id').finish_ms.transform('mean')
    add('race_FE_history_complete_case_baseline',a.dropna(subset=['history_mean_ms']))
    add('race_FE_plus_other_championship_mean',a,['lane','history_mean_ms'])
    add('race_FE_finish_complete_case_baseline',a.dropna(subset=['finish_relative_ms']))
    add('race_FE_plus_race_relative_finish',a,['lane','finish_relative_ms'])
    add('race_FE_plus_history_and_finish',a,['lane','history_mean_ms','finish_relative_ms'])
    add('athlete_race_FE_plus_finish',a,['lane','finish_relative_ms'],True)
    add('first_round_R1_only',t[t['round'].eq('R1')])
    add('initial_PR_or_R1',t[t['round'].isin(['PR','R1'])])
    add('later_SF_or_F_only',t[t['round'].isin(['SF','F'])])
    for sex,b in t.groupby('sex'):add('sex_'+sex,b)
    for day,b in t.groupby('date'):add('date_'+day,b)
    save(result,'part3_controlled_slopes-v02.csv')
    save([dict(metric='all_Tokyo_100m_starts',value=len(t)),
          dict(metric='history_mean_available',value=int(a.history_mean_ms.notna().sum())),
          dict(metric='finish_time_available',value=int(a.finish_relative_ms.notna().sum())),
          dict(metric='both_available',value=int(a[['history_mean_ms','finish_relative_ms']].notna().all(axis=1).sum())),
          dict(metric='independent_numeric_SB_or_PB_fields',value=0)],'part3_covariate_coverage-v02.csv')
    save(a[['race_id','athlete_id','event','sex','round','lane','rt_ms','finish_ms','finish_relative_ms','history_mean_ms','history_championships']],
         'part3_model_rows-v02.csv')
    text('Intervals use a t critical value and CR1 sandwiches with full absorbed fixed-effect rank: G/(G-1)*(n-1)/(n-K). Race, athlete and two-way race-plus-athlete-minus-intersection covariances are reported separately. The two-way df is min(races, athletes)-1. The repository athlete-only column instead uses G/(G-1), without the n/K factor; its standard error is reproduced in a separate column, so it is not confused with our conservative full-rank CR1.\n\nThe mean of an athlete\'s other-championship reactions is time-invariant within athlete/event here and is absorbed by athlete fixed effects in this one-start-line sample. It is estimated as an additional control in race-FE models, not falsely estimated alongside an identical athlete effect. Other-championship means give championships equal weight and use the same event and sex; this is a retrospective ability control, not a prospective predictor. Same-race finishing time is a post-start variable and can mediate an acoustic delay, so its adjustment is a sensitivity, not causal identification. No numeric season/personal-best covariates are present in the authorized start and race schemas. Race fixed effects already absorb round, event, sex and date. R1 defines the first-round subset; PR+R1 is also shown; SF/F define later rounds.\n','part3_methods-v02.md')
    js(READS,'inputs-part3-v02.json')
    text('# Progress, snapshot D\n\nAll four analytical parts are complete. Part 3 includes race and athlete effects, outside-championship reaction means, race-relative finishing time, first/later-round, sex and day subsets, with separate race/athlete/two-way clustered standard errors. The lane allocation file documents advancement only; missing best-time covariates and absorbed controls are explicitly recorded.\n\nThe final provenance audit, draft panel and RESULT-lanes.md synthesis remain. Every prior progress snapshot is retained.\n','PROGRESS-d.md')
    print(pd.DataFrame(result)[['model','n','races','b','lo_race','hi_race','lo_two_way','hi_two_way']].to_string(index=False))

if __name__=='__main__':main()
