import os
from pathlib import Path
"""Inner/outer gradients and leave-one-race-out shape prediction."""
from start_models_v01 import *

def main():
    allstarts,t=load_starts();rows=[];B=20000;seed=2026112804
    for segment,sel in [('inner_1_4',t.lane.le(4)),('outer_5_9',t.lane.ge(5))]:
        a=t[sel];r,bs=slope(a,boot=B,seed=seed)
        r.update(segment=segment,sound_only_max_ms_per_lane=1.22/343*1000,
          upper_exceeds_sound_only_max=r['hi']>1.22/343*1000,
          lower_exceeds_sound_only_max=r['lo']>1.22/343*1000)
        rows.append(r)
    save(rows,'part2_segment_slopes-v01.csv')
    # Paired race-resampling preserves dependence of the two segment slopes.
    races=sorted(t.race_id.unique());indices=np.random.default_rng(seed).integers(0,len(races),(B,len(races)))
    segment_draws=[]
    for sel in [t.lane.le(4),t.lane.ge(5)]:
        a=t[sel];g=pd.Categorical(a.race_id,categories=races).codes
        x=center(a.lane,g);y=center(a.rt_ms,g)
        sx=np.bincount(g,weights=x*x,minlength=len(races));sy=np.bincount(g,weights=x*y,minlength=len(races))
        segment_draws.append(sy[indices].sum(1)/sx[indices].sum(1))
    delta=segment_draws[1]-segment_draws[0]
    save([dict(contrast='outer_minus_inner',b=rows[1]['b']-rows[0]['b'],lo=np.quantile(delta,.025),hi=np.quantile(delta,.975),
      bootstrap=B,seed=seed)],'part2_segment_difference-v01.csv')
    foldrows=[]
    for k,race in enumerate(races):
        train=t[t.race_id.ne(race)];test=t[t.race_id.eq(race)]
        g=codes(train.race_id);xx=center(train.lane,g);yy=center(train.rt_ms,g)
        b=xx@yy/(xx@xx)
        y=test.rt_ms.to_numpy()-test.rt_ms.mean();x=test.lane.to_numpy()-test.lane.mean()
        for model in ['flat','linear','source','source_loudness']:
            th=[]
            if model=='flat':p=np.zeros(len(test))
            elif model=='linear':p=b*x
            else:
                th,sse=source_fit(train,model=='source_loudness')
                p=delay(test.lane,th,loud=model=='source_loudness');p-=p.mean()
            foldrows.append(dict(held_out_race=race,model=model,n=len(test),sse=np.sum((y-p)**2),mse=np.mean((y-p)**2),
                lateral=th[0]if len(th)else np.nan,perpendicular=th[1]if len(th)else np.nan,loudness=th[2]if len(th)==3 else np.nan))
        if (k+1)%5==0:print('Completed CV race',k+1,'of',len(races),flush=True)
    folds=save(foldrows,'part2_leave_one_race_out-v01.csv');totals=[]
    for model,a in folds.groupby('model',sort=False):
        totals.append(dict(model=model,n=a.n.sum(),races=len(a),sse=a.sse.sum(),mse_per_start=a.sse.sum()/a.n.sum(),rmse_per_start=np.sqrt(a.sse.sum()/a.n.sum()),mean_race_mse=a.mse.mean()))
    save(totals,'part2_cv_summary-v01.csv')
    wide=folds.pivot(index='held_out_race',columns='model',values='mse')
    ix=np.random.default_rng(2026112805).integers(0,len(wide),(20000,len(wide)))
    comparisons=[]
    for model in ['flat','source','source_loudness']:
        differences=(wide[model]-wide['linear']).to_numpy();means=differences[ix].mean(1)
        comparisons.append(dict(contrast=model+'_minus_linear',mean_race_mse_difference=differences.mean(),
          lo=np.quantile(means,.025),hi=np.quantile(means,.975),bootstrap=20000,seed=2026112805))
    save(comparisons,'part2_cv_differences-v01.csv');js(READS,'inputs-part2-v01.json')
    text('# Progress, snapshot C\n\nParts 4, 1 and 2 are complete. The shape analysis includes separate inner/outer race-clustered intervals, paired race resampling, saved AIC/BIC comparison and four-model leave-one-race-out prediction errors. Held-out outcomes and predictions are each centered within the held-out race; this tests shape rather than a new race intercept.\n\nPart 3 and final synthesis remain. Earlier progress snapshots are preserved.\n','PROGRESS-c.md')
    print(pd.DataFrame(rows).to_string(index=False));print(pd.DataFrame(totals).to_string(index=False),flush=True)

if __name__=='__main__':main()
