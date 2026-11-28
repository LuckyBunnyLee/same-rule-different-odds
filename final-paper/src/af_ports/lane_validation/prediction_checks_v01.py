import os
from pathlib import Path
"""Target-race uncertainty for prediction losses and additional scope checks."""
from start_models_v02 import *

def main():
    allstarts,t=load_starts()
    params=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/source_parameters.csv')
    draws=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/source_bootstrap.csv')
    prediction=pd.read_csv(ROOT/'part1_predictions-v01.csv')
    summaries=[];B=20000;seed=2026112806;rng=np.random.default_rng(seed)
    b100=slope(t)['b']
    for line in ['110mH_line','200m_stagger']:
        a=allstarts[allstarts.champ.eq('WCH2025')&allstarts.line.eq(line)]
        g=codes(a.race_id);G=g.max()+1;yy=center(a.rt_ms,g);xx=center(a.lane,g)
        sampled=rng.integers(0,G,(B,G));counts=np.zeros((B,G),int)
        np.add.at(counts,(np.arange(B)[:,None],sampled),1)
        ng=np.bincount(g);den=counts@ng
        eflat=np.bincount(g,weights=yy**2)
        esame=np.bincount(g,weights=(yy-b100*xx)**2)
        for model,loud in [('source',False),('source_loudness',True)]:
            keys=['lateral_m','perpendicular_m']+(['ms_per_db']if loud else[])
            th=params[params.model.eq(model)].set_index('parameter').estimate
            theta=th[keys].to_numpy()
            boots=draws[draws.model.eq(model)][keys].to_numpy()
            chosen=rng.integers(0,len(boots),B)
            for placement in ['finish_side','far_side']:
                epred=np.array([np.bincount(g,weights=(yy-center(delay(a.lane,bt,line,placement,loud=loud),g))**2)for bt in boots])
                values=(epred[chosen]*counts).sum(1)/den
                p=prediction[(prediction.line==line)&(prediction.model==model)&(prediction.placement==placement)&(prediction.speed==343)].iloc[0]
                for benchmark,e in [('flat',eflat),('same_100m_gradient',esame)]:
                    benchmark_mse=counts@e/den
                    difference=values-benchmark_mse
                    summaries.append(dict(line=line,model=model,placement=placement,benchmark=benchmark,
                      point_mse_difference=(p.sse_prediction-(p.sse_flat if benchmark=='flat'else p.sse_same_100m_gradient))/len(a),
                      lo=np.quantile(difference,.025),hi=np.quantile(difference,.975),B=B,seed=seed,
                      uncertainty='stored source-fit draws and independent target whole-race resampling; benchmark coefficient held fixed'))
    save(summaries,'prediction_loss_uncertainty-v01.csv')
    seg=pd.read_csv(ROOT/'part2_segment_slopes-v01.csv');outer=seg[seg.segment.eq('outer_5_9')].iloc[0]
    cap=1.22/343*1000;stat=(outer.b-cap)/outer.se_race
    save([dict(comparison='outer_slope_above_sound_only_bound',bound_ms_per_lane=cap,b=outer.b,se=outer.se_race,
      t=stat,df=outer.df,p_one_sided=stats.t.sf(stat,outer.df),lo=outer.lo,hi=outer.hi,
      interpretation='Neither a slope at the sound-only bound nor a steeper slope is excluded by the race-clustered interval.')],
      'part2_sound_cap_test-v01.csv')
    # Check numeric personal/season-best availability without writing any identity field.
    ALLOWED_FILES.add((UP/'data/wind/marks.csv').resolve())
    marks=read(UP/'data/wind/marks.csv')
    sourceframes=[('derived/rt_athletes.csv',read(UP/'data/derived/rt_athletes.csv')),
      ('derived/races.csv',read(UP/'data/derived/races.csv')),('wind/marks.csv',marks)]
    schema=[]
    for name,frame in sourceframes:
        for i,col in enumerate(frame.columns):schema.append(dict(file=name,column=col,numeric=pd.api.types.is_numeric_dtype(frame[col]),position=i+1))
    save(schema,'part3_covariate_schema-v01.csv')
    save([dict(metric='numeric_prior_SB_PB_fields_in_inspected_schemas',value=0,
       interpretation='Start, race and mark schemas have no prior numerical season or personal best; marks.record is a flag for this result.'),
      dict(metric='marks_with_current_result_PB_flag',value=int(marks.record.fillna('').str.contains(r'\bPB\b').sum()),interpretation='Not a pre-race numerical best; not used as a control.'),
      dict(metric='marks_with_current_result_SB_flag',value=int(marks.record.fillna('').str.contains(r'\bSB\b').sum()),interpretation='Not a pre-race numerical best; not used as a control.')],
      'part3_best_field_check-v01.csv')
    # Verify the source coefficient conventions and sparse cell coverage.
    stored=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/two_way_FE_slope.csv').iloc[0]
    table=pd.read_csv(ROOT/'part3_controlled_slopes-v02.csv')
    fe=table[table.model.eq('athlete_and_race_FE')].iloc[0]
    assert abs(fe.b-stored.b)<1e-8
    assert abs(fe.se_athlete_repository_convention-stored.se_athlete_cluster)<1e-8
    save([dict(check='repository_FE_slope',ours=fe.b,source=stored.b,difference=fe.b-stored.b),
      dict(check='repository_FE_athlete_SE_convention',ours=fe.se_athlete_repository_convention,source=stored.se_athlete_cluster,difference=fe.se_athlete_repository_convention-stored.se_athlete_cluster)],
      'part3_repository_reconciliation-v01.csv')
    js(READS,'inputs-prediction-checks-v01.json')
    print(pd.DataFrame(summaries).to_string(index=False))

if __name__=='__main__':main()
