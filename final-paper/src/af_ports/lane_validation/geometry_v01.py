import os
from pathlib import Path
"""Explicit shared-source coordinates; 200 m uses a declared ideal oval."""
from common_v01 import *
WIDTH=1.22
R0=36.5+.3
HOME=200-np.pi*R0

def coordinates(lanes,line):
    lanes=np.asarray(lanes,float)
    x=(lanes-.5)*WIDTH
    if line=='100m_line':return x,np.full_like(x,100.)
    if line=='110mH_line':return x,np.full_like(x,110.)
    assert line=='200m_stagger'
    r=R0+(lanes-1)*WIDTH
    advance=np.pi*(r-R0)/r
    return .5*WIDTH-R0-r*np.cos(advance),HOME+r*np.sin(advance)

def delay(lanes,theta,line='100m_line',placement='finish_side',c=343.,loud=False):
    x,y=coordinates(lanes,line)
    source_y=100+(-theta[1]if placement=='finish_side'else theta[1])
    distance=np.hypot(x-theta[0],y-source_y)
    return 1000*distance/c+(theta[2]*20*np.log10(distance)if loud else 0)

def source_fit(d,loud=False,c=343.,starts=None):
    g=codes(d.race_id);yy=center(d.rt_ms,g);lanes=d.lane.to_numpy()
    bounds=([-30,.25,0],[40,100,20])if loud else([-30,.25],[40,100])
    if starts is None:starts=[[s,z]+([.5]if loud else[])for s in[-5,2,5,9,15]for z in[.25,3,15]]
    best=None
    for start in starts:
        f=optimize.least_squares(lambda th:center(delay(lanes,th,c=c,loud=loud),g)-yy,
          np.clip(start,*bounds),bounds=bounds,max_nfev=500,ftol=1e-9,xtol=1e-9,gtol=1e-8)
        if best is None or f.cost<best.cost:best=f
    return best.x,2*best.cost

def main():
    params=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/source_parameters.csv')
    boots=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/source_bootstrap.csv')
    save(params,'source_parameters_saved-v01.csv')
    save([dict(parameter='lane_width_m',value=WIDTH,definition='brief fixed'),
          dict(parameter='speed_baseline_mps',value=343,definition='brief fixed'),
          dict(parameter='speed_low_mps',value=340,definition='brief sensitivity'),
          dict(parameter='speed_high_mps',value=349,definition='brief sensitivity'),
          dict(parameter='hurdles_upstream_m',value=10,definition='brief fixed'),
          dict(parameter='assumed_oval_measurement_radius_m',value=R0,definition='repository ideal bend radius 36.5 plus measurement offset .3; not a Tokyo survey'),
          dict(parameter='assumed_oval_straight_m',value=HOME,definition='200 - pi*36.8 for a 400 m ideal oval'),
          dict(parameter='saved_source_bootstrap_seed',value=20261126,definition='src/lanes.py RNG; race resampling'),
          dict(parameter='saved_source_bootstrap_draws_per_model',value=600,definition='source_bootstrap.csv')], 'geometry_constants-v01.csv')
    lanes=np.arange(1,10);profiles=[];slopes=[];all_draws=[]
    for model,loud in [('source',False),('source_loudness',True)]:
        pars=params[params.model.eq(model)].set_index('parameter').estimate
        theta=np.array([pars['lateral_m'],pars['perpendicular_m']]+([pars['ms_per_db']]if loud else[]))
        b=boots[boots.model.eq(model)]
        fields=['lateral_m','perpendicular_m']+(['ms_per_db']if loud else[])
        for placement in ['finish_side','far_side']:
            for line in ['100m_line','110mH_line','200m_stagger']:
                for speed in [343,340,349]:
                    p=delay(lanes,theta,line,placement,speed,loud);p=p-p.mean()
                    pdra=np.array([delay(lanes,th,line,placement,speed,loud)for th in b[fields].to_numpy()])
                    pdra=pdra-pdra.mean(1)[:,None]
                    bs=pdra@(lanes-lanes.mean())/np.sum((lanes-lanes.mean())**2)
                    slopes.append(dict(model=model,placement=placement,line=line,speed=speed,
                      slope_grid=p@(lanes-lanes.mean())/np.sum((lanes-lanes.mean())**2),
                      lo=np.quantile(bs,.025),hi=np.quantile(bs,.975),draws=len(bs),
                      interpretation='equal lane weights; fixed fitted geometry at 343 m/s; oval assumption for 200 m'))
                    if speed==343:
                        for k in range(9):profiles.append(dict(model=model,placement=placement,line=line,lane=k+1,predicted_centered_ms=p[k],lo=np.quantile(pdra[:,k],.025),hi=np.quantile(pdra[:,k],.975)))
                        for j,value in enumerate(bs):all_draws.append(dict(model=model,placement=placement,line=line,replicate=j,slope_grid=value))
    save(slopes,'geometry_grid_slopes-v01.csv');save(profiles,'geometry_grid_profiles-v01.csv')
    save(all_draws,'geometry_grid_bootstrap-v01.csv');js(READS,'inputs-geometry-v01.json')
    print(pd.DataFrame(slopes).query('speed==343').to_string(index=False))

if __name__=='__main__':main()
