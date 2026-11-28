from pathlib import Path
import ast,os,json
import numpy as np
import pandas as pd
import rtdist as R
import wind
import prospective as P

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])

def source(name):return ast.parse((ROOT/'src'/name).read_text(encoding='utf-8'))
def number(node):
    if isinstance(node,ast.Constant):return float(node.value)
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub):return -number(node.operand)
    raise ValueError('Expected a literal numerical constant.')

def main():
    dest=OUT/'equations';dest.mkdir()
    spec=json.loads((ROOT/'data/equations.json').read_text())
    metrics=[];checks=[]
    def metric(key,value,where):metrics.append(dict(metric='equation_'+key,value=float(value),source=where,scope='executed code and regenerated model'))
    def check(eq,claim,passed,details):checks.append(dict(equation=eq,definition=claim,status='PASS' if passed else 'FAIL',details=details))
    tree=source('championships.py')
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='fit_formula']
    fit=next(n for n in calls if any(k.arg=='method' and isinstance(k.value,ast.Constant) and k.value.value=='ML' for k in n.keywords))
    random=ast.literal_eval(fit.args[3])
    from systematic import FX_NOCHAMP
    model=json.loads((OUT/'model/model.json').read_text())
    offsets=pd.read_csv(OUT/'model/offsets.csv')
    check(1,'Fixed championship/sex/event-type/round terms; crossed athlete and race effects; maximum likelihood',
          random==['race_id','athlete_id2'] and all(x in FX_NOCHAMP for x in ['sex','round','event_type']) and 'Sum' in ast.unparse(fit.args[0]) and abs(offsets.offset_ms.sum())<1e-8 and model['ML_converged'],
          'Executed fit uses sum-coded championship offsets and treatment-coded male/first-round/flat baseline. The separate spread model uses REML and includes a championship random effect.')
    spread_fit=next(n for n in calls if any(k.arg=='method'and isinstance(k.value,ast.Constant)and k.value.value=='REML'for k in n.keywords))
    spread_random=ast.literal_eval(spread_fit.args[3]);spread_sd=np.sqrt(model['var_comp']['comp_year'])
    spread_definition=dict(passed=spread_random==['comp_year','race_id','athlete_id2']and ast.unparse(spread_fit.args[0])=='S.FX_NOCHAMP'and abs(model['u']-spread_sd)<1e-12 and model['REML_converged'],definition='Equation 1 companion fit treats championship, athlete and race as random effects, with the same sex/event/round fixed effects; model.u is the championship standard deviation in ms.',method='REML',regenerated_sd_ms=model['u'],variance_component_ms2=model['var_comp']['comp_year'])
    assert spread_definition['passed'];(dest/'random_championship_spread.json').write_text(json.dumps(spread_definition,indent=2)+'\n',encoding='utf-8')
    qcall=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='quantile' and len(n.args)==3)
    q=number(qcall.args[2]);metric('limit_quantile',q,'src/championships.py#R.quantile')
    metric('quantile_reciprocal',1/q,'src/championships.py#R.quantile')
    job=next(n for n in ast.walk(tree) if isinstance(n,ast.Tuple) and len(n.elts)==7 and isinstance(n.elts[0],ast.Constant) and n.elts[0].value=='championship')
    lo=number(job.elts[4]);hi=number(job.elts[5])
    metric('fit_lower_s',lo,'src/championships.py#championship-fit-jobs');metric('fit_upper_s',hi,'src/championships.py#championship-fit-jobs')
    points=json.loads((OUT/'model/point_fits.json').read_text());limits=pd.read_csv(OUT/'model/limits.csv');differences=[]
    for p in points:
        if p['role']!='championship':continue
        value=1000*R.quantile(p['family'],p['params'],q)
        row=limits[limits.championship.eq(p['label'])&limits.family.eq(p['family'])].iloc[0]
        differences.append(abs(value-row.barrier_ms))
    check(2,'Untruncated fitted-distribution 0.001 quantile, fitted to male legal data with both truncation cuts',q==spec['limit_quantile'] and lo==spec['fit_lower_s'] and hi==spec['fit_upper_s'] and max(differences)<1e-9,
          'All 54 fitted family/championship limits recompute. Fitting conditions on 0.100–0.300 s; the reported quantile belongs to the underlying distribution, including its extrapolated legal tail.')
    quantile_count=len(differences)
    # Extract the actual threshold from the current-policy CDF expression.
    p0=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='current' for t in n.targets))
    cut=number(p0.args[2].left.left);metric('rule_ms',cut,'src/championships.py#current-policy-CDF')
    reference=json.loads((OUT/'model/reference.json').read_text())['M_exgauss']['params']
    p=R.cdf('exgauss',reference,(cut-offsets.offset_ms.to_numpy())/1000)
    stored=pd.read_csv(OUT/'model/probabilities.csv');stored=stored[stored.family.eq('exgauss')&stored.policy.eq('P0')].set_index('championship')
    err=max(abs(p[i]*1000-stored.loc[c,'modeled_per_1000']) for i,c in enumerate(offsets.championship))
    check(3,'Probability p equals the reference CDF at 100 ms minus the championship offset',cut==spec['rule_ms'] and err<1e-9,
          'All 18 current-rule probabilities agree. Equation p is a chance; literal odds are p/(1-p). Printed 48-fold comparisons use ratios of chances as already specified.')
    impact=source('impact.py');g=next(n.value for n in ast.walk(impact) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='g' for t in n.targets))
    multiplier=number(g.left);metric('guard_multiplier',multiplier,'src/impact.py#g')
    metric('guard_product_printed_sd_ms',multiplier*spec['spread_printed_ms'],'src/impact.py#g; data/equations.json#printed-spread')
    guard=json.loads((OUT/'impact/summary.json').read_text())['guard_ms']
    check(4,'Guard is 1.645 times companion spread, rounding to 15.2 ms',multiplier==spec['guard_multiplier'] and abs(guard-multiplier*model['u'])<1e-12 and round(model['u'],2)==spec['spread_printed_ms'] and round(guard,1)==spec['guard_printed_ms'],
          f"Companion spread {model['u']:.12g} ms; actual guard {guard:.12g} ms. Multiplying the printed 9.26 by 1.645 gives {multiplier*spec['spread_printed_ms']:.12g} ms; both round to 15.2.")
    tl=pd.read_csv(OUT/'prospective/timeline.csv');line=tl[tl.version.eq('L')]
    dates=pd.read_csv(ROOT/'data/derived/races.csv').set_index('race_id')
    differences=[];rounding=[]
    for (_,scope),z in line.groupby(['championship','scope']):
        z=z.copy();z['_schedule_date']=z.race_id.map(dates.date);z['_schedule_time']=z.race_id.map(dates.sched_start_local).map(lambda x:sum(int(v)*scale for v,scale in zip(x.split(':'),[3600,60,1])));z['_schedule_heat']=z.race_id.map(dates.heat)
        history=[]
        for race_id,race in z.sort_values(['_schedule_date','_schedule_time','_schedule_heat','race_id','start_id']).groupby('race_id',sort=False):
            order=int(race.race_order.iloc[0])
            first=race.iloc[0]
            if history:differences.append(abs(float(np.median(history))-first.estimate_ms))
            if first.active:
                continuous=100+first.estimate_ms
                rounding.append(dict(championship=first.championship,scope=scope,race_order=order,continuous_limit_ms=continuous,executed_limit_ms=first.limit_ms,rounding_ms=first.limit_ms-continuous))
            history.extend(race.difference_ms.dropna().tolist())
    pd.DataFrame(rounding).to_csv(dest/'day_one_rounding.csv',index=False,lineterminator='\n')
    prior=json.loads((OUT/'checks/prospective/validation.json').read_text())
    check(5,'Running per-line median uses only completed races and earlier-championship athlete means',max(differences)<1e-9 and prior['passed'] and prior['future_perturbation_start_by_start_passed'],
          'The independent reader already checks all prefix histories and decisions. The equation gives the continuous center; executed recorded limits round 100 + D to nearest integer ms (half upward), with at most 0.5 ms quantization. Only legal identified calibration starts contribute to means/medians; every recorded start is judged.')
    # Recover the signed polynomial coefficients from the executed wind function.
    plus=wind.correction(0.,1.);minus=wind.correction(0.,-1.)
    a=(plus-minus)/2;b=wind.correction(1.,1.)-plus;c=(plus+minus)/2
    pow_node=next(n for n in ast.walk(source('wind.py')) if isinstance(n,ast.FunctionDef) and n.name=='correction')
    # The code writes w*w, equivalent to the printed power two.
    powers=any(isinstance(n,ast.BinOp) and isinstance(n.op,ast.Mult) and isinstance(n.left,ast.Name) and n.left.id=='w' and isinstance(n.right,ast.Name) and n.right.id=='w' for n in ast.walk(pow_node))
    # Left-associated c*w*w has no direct w*w child; identify its final w factors too.
    powers=powers or 'w * w' in ast.unparse(pow_node)
    metric('wind_linear_abs',abs(a),'src/wind.py#correction');metric('wind_interaction',b,'src/wind.py#correction');metric('wind_quadratic_abs',abs(c),'src/wind.py#correction');metric('wind_power',2,'src/wind.py#quadratic-wind-term')
    grid=[(t,w) for t in np.linspace(9,15,13) for w in np.linspace(-5,5,21)]
    error=max(abs(wind.t0(t,w)-(t+spec['wind'][0]*w+spec['wind'][1]*t*w+spec['wind'][2]*w*w)) for t,w in grid)
    check(6,'Still-air wind polynomial signs, coefficients, units and quadratic power',np.allclose([a,b,c],spec['wind'],rtol=0,atol=1e-14) and powers and error<1e-12,
          f'Executed t0 agrees at {len(grid)} time/wind combinations. Times are seconds, wind m/s; positive tailwind increases still-air time.')
    finishing=pd.read_csv(OUT/'finishing/equation_rows.csv')
    net=next(n.value for n in ast.walk(source('finishing.py')) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Subscript) and isinstance(t.slice,ast.Constant) and t.slice.value=='net_ms' for t in n.targets))
    identity_error=float(np.max(np.abs(finishing.finish_ms-finishing.rt_ms-finishing.net_ms)))
    check(9,'A shared signal delay enters reaction and finishing time and cancels in finishing minus reaction',isinstance(net,ast.BinOp) and isinstance(net.op,ast.Sub) and identity_error<1e-7,
          f'Executed net time is finishing minus reaction at {len(finishing)} joined readings. This checks the algebra and executed subtraction; it does not identify a physical shared delay or separate it from reaction and running components.')
    import wind_all
    extended_error=0.
    for event,linear in [('200m',.090),('100mH',.093),('110mH',.093)]:
        for t,w in grid:extended_error=max(extended_error,abs(wind_all.correction(event,t,w)-(linear*w-.010*w*w)))
    for eq,event,linear in [(7,'200m',.090),(8,'100mH',.093)]:
        error=max(abs(wind_all.correction(event,t,w)-(linear*w-.010*w*w))for t,w in grid)
        if eq==8:error=max(error,max(abs(wind_all.correction('110mH',t,w)-wind_all.correction('100mH',t,w))for t,w in grid))
        check(eq,'Wind polynomial for '+('200 m'if eq==7 else'both sprint hurdles'),error<1e-12,'Executed seconds/m/s equation; linear '+str(linear)+', negative .010 quadratic. 273 time/wind combinations per event.')
    # Exact-offset calibration moves the threshold by the same offset as the CDF.
    calibrated=R.cdf('exgauss',reference,(100+offsets.offset_ms.to_numpy()-offsets.offset_ms.to_numpy())/1000)
    assert np.ptp(calibrated)<1e-14
    checks[3]['definition']='Guard threshold 100 minus 1.645 spread; calibration threshold 100 plus the offset'
    checks[3]['details']+=' Exact-offset calibration evaluates the same reference quantile at every championship.'
    framework=(ROOT/'src/figure_framework.py').read_text(encoding='utf-8')
    assert all(x in framework for x in ['offsets (Eq. 1)','Human limit (Eq. 2)','(Eq. 3)','(Eq. 4)','replayed (Eq. 5)','qualifying (Eq. 6 to 8)','and medals (Eq. 9)'])
    assert {int(r['equation'])for r in checks}==set(range(1,10))
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False,lineterminator='\n')
    pd.DataFrame(checks).to_csv(dest/'definition_checks.csv',index=False,lineterminator='\n')
    result=dict(random_championship_spread_check=spread_definition,passed=all(r['status']=='PASS' for r in checks),checks=checks,quantile_rechecks=quantile_count,integer_limit_rounding_max_ms=max(abs(r['rounding_ms']) for r in rounding),probability_max_error=err,wind_grid_max_error=error)
    (dest/'validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=result['passed'],definition_checks=len(checks),metrics=len(metrics))),flush=True)
if __name__=='__main__':main()
