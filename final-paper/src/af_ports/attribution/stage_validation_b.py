import os
from pathlib import Path
from evaluator_d import *
import evaluator_d as EC
axes=loadjs(ROOT/'components_axes.json');cube=np.load(ROOT/'components-b.npz');e=Evaluator();rows=[]
def check(name,value,tolerance,detail):
 rows.append(dict(check=name,maximum_error=float(value),tolerance=tolerance,passed=bool(value<=tolerance),detail=detail))
check('purpose_MR_zero',abs(cube['P'][...,3:6]).max(),1e-12,'MR is zero under Purpose in every scenario')
check('all_components_nonnegative',max(0,-cube['L'].min(),-cube['P'].min()),1e-12,'Every error/review component is nonnegative')
check('early_components_at_most_one',max(0,cube['L'][...,6:9].max()-1,cube['P'][...,6:9].max()-1),1e-12,'Early-pass probabilities are in [0,1]')
rho1=axes['rho'].index(1.);r0=axes['rules'].index('current');vals=cube['L'][rho1,:,:, :,r0,:9]
check('current_exact_at_L_rho1',abs(vals).max(),1e-12,'When RL=100 the current rule makes no L classification error')
# Direct CDF check independent of endpoint algebra.
errs=[]
for champ in e.data['target']:
 alpha=e.data['offsets'][champ]
 for rho in [-.5,0,.5,1,1.5]:
  T=100+alpha*(1-rho);W=MR=0.
  for c in e.data['templates']['current'][champ]:
   f=e.cdf(c['sex'],100,alpha,c['comp']);ft=e.cdf(c['sex'],T,alpha,c['comp']);W+=c['n']*max(f-ft,0);MR+=c['n']*max(ft-f,0)
  got=e.evaluate('current',champ,standard='L',rho=rho);errs.extend([abs(got['W']-W),abs(got['MR']-MR),abs(got['M']-float(deficit_cdf(T-100,'uniform20')))])
check('direct_current_L',max(errs),1e-12,'Independent direct threshold calculation at all nine championships and five rho values')
# Re-integrate normal measurement error at twice the quadrature resolution.
normal32=EC.normal_errors;checks=[];quadrows=[]
for standard in ['P','L']:
 for champ in ['WCH2022','WCH2025']:
  for rho in ([0] if standard=='P' else [0,.5,1,1.5]):
   for sd in [1.,2.,3.,5.]:
    for early in EARLY:
     EC.normal_errors=normal32;u=Evaluator().components('verified',champ,standard,rho,early,sd)
     EC.normal_errors=lambda sd,centre:normal32(sd,centre,64);v=Evaluator().components('verified',champ,standard,rho,early,sd)
     for metric in ['W','MR','M']:
      err=float(abs(u[metric]-v[metric]).max());checks.append(err);quadrows.append(dict(standard=standard,championship=champ,rho=rho,sd=sd,early=early,metric=metric,max_absolute_difference=err))
EC.normal_errors=normal32;save('CHECK-quadrature-b.csv',quadrows)
check('normal_quadrature_32_vs_64',max(checks),1e-9,'Worst absolute error in expected counts or pass fractions; no Monte Carlo normal errors')
# Single-line independent aggregation matches the general evaluator at representative offsets.
t=read(ROOT/'verified_threshold-b.csv');field=read(ROOT/'single_line_field-b.csv');errs=[]
for h in [0.,5.,15.,30.]:
 ee=Evaluator();ee.data=dict(ee.data);ee.data['templates']={};ee.data['offsets']={'single':h};ee.data['target']=['single']
 ee.data['templates']['verified']={'single':[dict(sex=r.sex,comp=r.comp,n=r.n,kind='verified',p_active=1.) for r in field.itertuples()]}
 for std in ['P','L']:
  v=ee.evaluate('verified','single',standard=std,accuracy=2.,resolution=.75,wrong_review=.1)
  z=t[(t.standard==std)&(t.h_ms==h)&(t.sd==2)&(t.early=='uniform20')&(t.a==.75)&(t.w==.1)&(t.kappa==.5)].iloc[0]
  errs.extend(abs(v[k]-z['verified_'+k]) for k in ['W','MR','M']);errs.append(abs(v['V']-z.V))
check('single_line_evaluator_drosscheck',max(errs),1e-10,'Vectorized single-line integrals agree with the general evaluator')
save('CHECK-validation-b.csv',rows);assert all(x['passed'] for x in rows),rows
js('validation_summary-b.json',dict(passed=True,checks=len(rows),normal_integration_max_difference=max(checks),single_line_max_difference=max(errs)))
progress('validation-b','All component bounds, independent direct current-rule checks, exact Letter/rho=1 check, doubled normal quadrature and single-line crosschecks passed.')
