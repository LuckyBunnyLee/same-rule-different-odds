import os
from pathlib import Path
"""Synthetic algebra checks; these observations are not research data."""
from common_v01 import *
from start_models_v02 import fe_fit
from geometry_v01 import delay,coordinates,WIDTH,R0,HOME

def main():
    rng=np.random.default_rng(2026112811)
    rows=[]
    for race in range(12):
        for athlete in range(8):
            lane=(athlete+race)%8+1
            rows.append(dict(race_id=f'r{race}',athlete_id=f'a{athlete}',lane=lane,
              rt_ms=3.25*lane+race*.9+athlete*.4+rng.normal(0,2)))
    d=pd.DataFrame(rows)
    r=fe_fit(d,athlete_fe=True)
    F=np.column_stack([pd.get_dummies(d.race_id,dtype=float),pd.get_dummies(d.athlete_id,dtype=float)])
    X=np.column_stack([d.lane,F]);direct=np.linalg.lstsq(X,d.rt_ms,rcond=1e-10)[0][0]
    assert abs(r['b']-direct)<1e-10
    e=d.rt_ms-X@np.linalg.lstsq(X,d.rt_ms,rcond=1e-10)[0]
    inv=np.linalg.pinv(X.T@X,rcond=1e-12)
    scores=[]
    for race in sorted(d.race_id.unique()):
        ids=d.race_id.eq(race);scores.append(X[ids].T@e[ids])
    scores=np.array(scores);G=d.race_id.nunique();n=len(d);K=np.linalg.matrix_rank(X)
    cov=inv@(scores.T@scores)@inv*G/(G-1)*(n-1)/(n-K)
    assert abs(r['se_race']-np.sqrt(cov[0,0]))<1e-9
    grid=np.arange(1,10)
    th=np.array([2.444687228,.25])
    assert np.array_equal(delay(grid,th,placement='finish_side'),delay(grid,th,placement='far_side'))
    for placement,perpendicular in [('finish_side',10+th[1]),('far_side',10-th[1])]:
        expected=np.hypot((grid-.5)*WIDTH-th[0],perpendicular)*1000/343
        np.testing.assert_allclose(delay(grid,th,'110mH_line',placement),expected,atol=1e-12)
    radius=R0+(grid-1)*WIDTH
    advance=np.pi*(radius-R0)/radius
    arc_remaining=radius*(np.pi-advance)
    np.testing.assert_allclose(arc_remaining+HOME,200,atol=1e-12)
    for placement in ['finish_side','far_side']:
        assert np.max(np.abs(np.diff(delay(grid,th,placement=placement))))<=WIDTH/343*1000+1e-12
    js({'passed':True,'synthetic_only':True,'seed':2026112811,
      'checks':['FE slope equals explicit dummy OLS','race CR1 equals full dummy sandwich',
       '100 m mirror placements identical','hurdles displacements equal 10 plus/minus source distance',
       'all ideal 200 m lanes have exactly 200 m remaining path','sound-only adjacent-lane bound'],
      'fe_slope_abs_difference':abs(r['b']-direct),'race_se_abs_difference':abs(r['se_race']-np.sqrt(cov[0,0]))},
       'method-validation-v02.json')
    print('Method checks passed; synthetic data are not used in results.')

if __name__=='__main__':main()
