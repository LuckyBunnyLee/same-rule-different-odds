import os
from pathlib import Path
"""Out-of-line predictions from Tokyo 100 m source fits and stored race draws."""
from start_models_v01 import *
from geometry_v01 import coordinates

def main():
    allstarts,t=load_starts();tokyo=allstarts[allstarts.champ.eq('WCH2025')].copy()
    save(tokyo[['race_id','athlete_id','event','sex','round','heat','lane','date','rt_ms','finish_ms','line']],
         'tokyo_analysis_starts-v01.csv')
    params=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/source_parameters.csv')
    boots=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/source_bootstrap.csv')
    obs=[]
    for i,line in enumerate(['100m_line','110mH_line','200m_stagger']):
        a=tokyo[tokyo.line.eq(line)]
        estimate,draws=slope(a,boot=20000,seed=2026112801+i)
        obs.append(dict(line=line,**estimate))
        save(pd.DataFrame({'replicate':np.arange(len(draws)),'b':draws}),f'part1_observed_bootstrap-{line}-v01.csv')
    save(obs,'part1_observed_slopes-v01.csv')
    diff=pd.read_csv(ROOT/'part1_observed_bootstrap-100m_line-v01.csv').b.to_numpy()-pd.read_csv(ROOT/'part1_observed_bootstrap-110mH_line-v01.csv').b.to_numpy()
    point=obs[0]['b']-obs[1]['b']
    null_deviation=diff-point
    p=(1+np.sum(np.abs(null_deviation)>=abs(point)))/(len(diff)+1)
    save([dict(contrast='100m_line_minus_110mH_line',b=point,lo=np.quantile(diff,.025),hi=np.quantile(diff,.975),
      p_two_sided_centered_bootstrap=p,replicates=len(diff),seed_100m=2026112801,seed_hurdles=2026112802,
      p_definition='resample whole races independently by line; two-sided centered nonstudentized bootstrap null deviations with +1 correction')],
      'part1_line_slope_difference-v01.csv')
    fitrows=[];predictions=[];curves=[];drawrows=[]
    b100=obs[0]['b']
    for model,loud in [('source',False),('source_loudness',True)]:
        fields=['lateral_m','perpendicular_m']+(['ms_per_db']if loud else[])
        saved=params[params.model.eq(model)].set_index('parameter').estimate
        theta=np.array([saved[f]for f in fields])
        fitted,sse=source_fit(t,loud)
        yy=center(t.rt_ms,codes(t.race_id))
        saved_pred=center(delay(t.lane,theta,loud=loud),codes(t.race_id))
        saved_sse=np.sum((yy-saved_pred)**2)
        assert abs(saved_sse-sse)<.05,(model,sse,saved_sse)
        for key,v,ref in zip(fields,fitted,theta):fitrows.append(dict(model=model,speed=343,parameter=key,refitted=v,saved=ref,sse=sse,saved_sse=saved_sse))
        bd=boots[boots.model.eq(model)][fields].to_numpy()
        for speed in [343,340,349]:
            actual_theta=theta if speed==343 else source_fit(t,loud,c=speed)[0]
            if speed!=343:
                for key,v in zip(fields,actual_theta):fitrows.append(dict(model=model,speed=speed,parameter=key,refitted=v,saved=np.nan))
            for placement in ['finish_side','far_side']:
                for line in ['100m_line','110mH_line','200m_stagger']:
                    a=tokyo[tokyo.line.eq(line)];g=codes(a.race_id)
                    x=center(a.lane,g);y=center(a.rt_ms,g);den=x@x
                    pred=center(delay(a.lane,actual_theta,line,placement,speed,loud),g)
                    predicted_b=x@pred/den
                    boot_b=[]
                    if speed==343:
                        for j,th in enumerate(bd):
                            bp=center(delay(a.lane,th,line,placement,speed,loud),g)
                            value=x@bp/den;boot_b.append(value)
                            drawrows.append(dict(model=model,placement=placement,line=line,replicate=j,b=value))
                    predictions.append(dict(model=model,placement=placement,line=line,speed=speed,n=len(a),races=a.race_id.nunique(),
                       predicted_b=predicted_b,lo=np.quantile(boot_b,.025)if boot_b else np.nan,
                       hi=np.quantile(boot_b,.975)if boot_b else np.nan,observed_b=float(x@y/den),
                       sse_prediction=np.sum((y-pred)**2),sse_flat=y@y,
                       sse_same_100m_gradient=np.sum((y-b100*x)**2),
                       source_draws=len(boot_b),target_intercept='centered within each observed race',
                       geometry='ideal oval, not venue survey'if line=='200m_stagger'else'brief straight-line displacement'))
                    if speed==343:
                        grid=np.arange(1,10);pg=delay(grid,theta,line,placement,speed,loud)
                        # Align absolute curves with the target race-adjusted profile convention.
                        anchor=np.mean(delay(a.lane,theta,line,placement,speed,loud))
                        allcurves=np.array([delay(grid,th,line,placement,speed,loud)-np.mean(delay(a.lane,th,line,placement,speed,loud))for th in bd])
                        for k in range(9):curves.append(dict(model=model,placement=placement,line=line,lane=k+1,
                          centered_prediction_ms=pg[k]-anchor,lo=np.quantile(allcurves[:,k],.025),hi=np.quantile(allcurves[:,k],.975)))
    save(fitrows,'part1_refit_checks-v01.csv');save(predictions,'part1_predictions-v01.csv')
    save(curves,'part1_plot_curves-v01.csv');save(drawrows,'part1_prediction_bootstrap-v01.csv')
    js(READS,'inputs-part1-v01.json')
    text('# Progress, snapshot B\n\nParts 4 and 1 are complete. Tokyo 100 m-only source fits have been checked against the saved fits. Both source placements were propagated to the hurdles line and, under an explicitly assumed ideal oval, the 200 m start. Stored whole-race source bootstrap draws supply fit uncertainty; new whole-race bootstrap draws compare observed slopes.\n\nParts 2 and 3 remain. PROGRESS.md is the immutable first snapshot; this new snapshot preserves it.\n','PROGRESS-b.md')
    print(pd.DataFrame(predictions).query('speed==343')[['model','placement','line','predicted_b','lo','hi','sse_prediction','sse_flat','sse_same_100m_gradient']].to_string(index=False),flush=True)

if __name__=='__main__':main()
