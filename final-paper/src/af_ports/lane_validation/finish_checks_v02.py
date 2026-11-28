import os
from pathlib import Path
"""Independent numerical reconciliation and local provenance for the final report."""
from start_models_v02 import *
from geometry_v01 import coordinates,WIDTH,R0,HOME

def main():
    allstarts,t=load_starts()
    observed=pd.read_csv(ROOT/'part1_observed_slopes-v01.csv')
    stored=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/slope_reconciliation.csv')
    checks=[]
    for row in observed.itertuples():
        a=allstarts[allstarts.champ.eq('WCH2025')&allstarts.line.eq(row.line)]
        x=np.column_stack([a.lane.to_numpy(),pd.get_dummies(a.race_id,dtype=float)])
        coefficient=np.linalg.lstsq(x,a.rt_ms,rcond=1e-10)[0][0]
        assert abs(coefficient-row.b)<1e-10
        checks.append(dict(check='explicit_dummy_OLS_'+row.line,ours=row.b,reference=coefficient,abs_difference=abs(row.b-coefficient)))
        if row.line!='200m_stagger':
            repo=stored[stored['sample'].eq(row.line)&stored.outcome.eq('rt_ms')].iloc[0]
            for field,repo_field in [('b','b'),('se_race','se_cluster'),('lo','lo_cluster'),('hi','hi_cluster')]:
                difference=abs(getattr(row,field)-repo[repo_field]);assert difference<1e-8
                checks.append(dict(check='repository_'+row.line+'_'+field,ours=getattr(row,field),reference=repo[repo_field],abs_difference=difference))
    profiles=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/lane_profiles.csv')
    for line,a in allstarts[allstarts.champ.eq('WCH2025')].groupby('line'):
        a=a.copy();a['centered']=center(a.rt_ms,codes(a.race_id))
        raw=a.groupby('lane').centered.mean()
        saved=profiles[profiles.champ.eq('WCH2025')&profiles.line.eq(line)&profiles.metric.eq('race_adjusted')].set_index('lane')
        offset=np.average(saved['mean'],weights=saved.n)
        diff=np.max(np.abs(raw-(saved['mean']-offset)));assert diff<1e-7
        checks.append(dict(check='saved_profile_'+line,abs_difference=diff))
    force=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/force_trace_slopes.csv')
    force['source_csv_row']=np.arange(len(force))+2
    save(force,'part4_force_slopes_copy-v02.csv')
    save(checks,'final_numerical_reconciliation-v02.csv')
    # All statistics in the report are subsequently read from these owned files.
    predictions=pd.read_csv(ROOT/'part1_predictions-v01.csv')
    predictions['source_output_csv_row']=np.arange(len(predictions))+2
    curated=predictions[predictions.speed.eq(343)&predictions.line.ne('100m_line')].copy()
    save(curated,'part1_headline_predictions-v02.csv')
    fs=pd.read_csv(ROOT/'part4_finishing_sensitivity-v02.csv')
    fs['source_output_csv_row']=np.arange(len(fs))+2
    fs=fs[~(fs.source_file.eq('lane_fixed_effects.csv')&fs.matched_reactions.eq(False))]
    save(fs,'part4_finishing_headlines-v02.csv')
    seeds=[
      dict(analysis='stored source race bootstrap',seed=20261126,draws=600,note='per model; reuse exact saved draws, no re-creation of prior global RNG state'),
      dict(analysis='100m race bootstrap and bootstrap-t',seed=2026112801,draws=20000),
      dict(analysis='hurdles race bootstrap and bootstrap-t',seed=2026112802,draws=20000),
      dict(analysis='200m race bootstrap',seed=2026112803,draws=20000),
      dict(analysis='inner/outer paired race bootstrap',seed=2026112804,draws=20000),
      dict(analysis='paired CV fold-loss bootstrap',seed=2026112805,draws=20000),
      dict(analysis='source-draw/target-race loss bootstrap',seed=2026112806,draws=20000),
      dict(analysis='synthetic algebra checks only',seed=2026112811,draws=0)]
    save(seeds,'analysis_seeds-v02.csv')
    coverage=pd.read_csv(ROOT/'part3_model_rows-v02.csv')
    h=coverage.dropna(subset=['history_mean_ms'])
    F=np.column_stack([pd.get_dummies(h.race_id,dtype=float),pd.get_dummies(h.athlete_id,dtype=float)])
    yy=h.history_mean_ms.to_numpy()
    residual=yy-F@np.linalg.lstsq(F,yy,rcond=1e-9)[0]
    assert np.max(np.abs(residual))<1e-9
    save([dict(complete_rows=len(h),athletes_with_more_than_one_event_history=int(h.groupby('athlete_id').history_mean_ms.nunique().gt(1).sum()),max_abs_residual_after_athlete_and_race_FE=np.max(np.abs(residual)),separately_estimable=False)],'history_absorption_check-v01.csv')
    save([dict(metric='eligible_legal_lane_starts',value=len(allstarts)),
      dict(metric='Tokyo_all_three_lines_starts',value=int(allstarts.champ.eq('WCH2025').sum())),
      dict(metric='Tokyo_100m_line_starts',value=len(t)),dict(metric='Tokyo_100m_line_races',value=t.race_id.nunique()),
      dict(metric='history_absorbed_by_athlete_and_race_FE',value=1),dict(metric='CSV_schemas_scanned',value=len(pd.read_csv(ROOT/'data-schema-best-scan-v01.csv')))],
      'analysis_cohort_counts-v02.csv')
    js(READS,'inputs-final-checks-v02.json')
    print('All coefficients, intervals and draft profile means reconcile; maximum discrepancy',max(r.get('abs_difference',0)for r in checks))

if __name__=='__main__':main()
