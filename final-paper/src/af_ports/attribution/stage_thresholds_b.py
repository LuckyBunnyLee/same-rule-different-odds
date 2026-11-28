import os
from pathlib import Path
from evaluator_d import *
from scipy.optimize import brentq
e=Evaluator();cells=[]
for champ in e.data['target']:
 for c in e.data['templates']['current'][champ]:cells.append(dict(sex=c['sex'],comp=c['comp'],n=c['n']/len(e.data['target'])))
field=pd.DataFrame(cells).groupby(['sex','comp'],as_index=False).n.sum();N=field.n.sum()
def H(x):
 x=np.asarray(x,float);out=np.zeros(x.shape)
 for sex,z in field.groupby('sex'):
  p=e.ref[sex+'_exgauss']['params'];out+=stats.exponnorm.cdf((x[...,None]-z.comp.to_numpy())/1000,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma'])@z.n.to_numpy()
 return out
ft=float(H(100));aa=[0.,.5,.75,.9,1.];ww=[0.,.1,.25];kk=[.05,.2,.5,1.,2.];sds=[1.,2.,3.,5.];hs=np.arange(0,30.0001,.25);rows=[]
for h in hs:
 currentF=float(H(100-h))
 for sd in sds:
  er,weight=normal_errors(sd,100+h);lo=100+er-2*sd;hi=100+er+2*sd;b=np.clip(100-h,lo,hi);qf=H(lo);qp=H(hi);qb=H(b);V=float(weight@(N-qf-(N-qp)))
  for standard in ['P','L']:
   if standard=='P':
    W=np.array([weight@qf,weight@qb,weight@qp]);MR=np.zeros(3);wc=currentF;mrc=0.
   else:
    W=np.array([weight@np.maximum(qf-ft,0),weight@np.maximum(qb-ft,0),weight@(np.maximum(qp,ft)-ft)])
    MR=np.array([weight@np.maximum(ft-qp,0),weight@np.maximum(ft-qb,0),weight@(ft-np.minimum(qf,ft))]);wc=max(currentF-ft,0);mrc=max(ft-currentF,0)
   for early in EARLY:
    gf=deficit_cdf(100-lo,early);gp=deficit_cdf(100-hi,early);gb=deficit_cdf(100-b,early);M=np.array([weight@gp,weight@gb,weight@gf]);mc=float(deficit_cdf(h,early))
    for a in aa:
     for w in ww:
      t=np.array([a*(1-w),1-a,a*w]);wv=float(W@t);mr=float(MR@t);mv=float(M@t)
      for k in kk:rows.append(dict(standard=standard,h_ms=h,sd=sd,early=early,a=a,w=w,kappa=k,current_W=wc,current_MR=mrc,current_M=mc,current_E=wc+mrc+k*mc,verified_W=wv,verified_MR=mr,verified_M=mv,verified_E=wv+mr+k*mv,V=V,improvement=wc+mrc+k*mc-wv-mr-k*mv))
 print('Single-line offset',h,flush=True)
df=pd.DataFrame(rows);df.insert(0,'row_id',[f'T{i+1:07d}' for i in range(len(df))]);save('verified_threshold-b.csv',df)
summary=[]
for key,z in df.groupby(['standard','sd','early','a','w','kappa'],sort=False):
 z=z.sort_values('h_ms');good=z[z.improvement>1e-10];h=good.h_ms.iloc[0] if len(good) else np.nan;prev=z[z.h_ms<h].tail(1)
 summary.append(dict(zip(['standard','sd','early','a','w','kappa'],key),first_helpful_h_ms=h,previous_grid_h_ms=prev.h_ms.iloc[0] if len(prev) else np.nan,grid_step_ms=.25,helpful_at_zero=bool(len(good) and h==0),first_helpful_row=good.row_id.iloc[0] if len(good) else '',minimum_improvement=z.improvement.min(),maximum_improvement=z.improvement.max()))
ss=pd.DataFrame(summary);ss.insert(0,'row_id',[f'H{i+1:05d}' for i in range(len(ss))]);save('verified_threshold_summary-b.csv',ss);save('single_line_field-b.csv',field)
# Correct two above-range continuous thresholds using the analytic winner function;
# the previous file is preserved, including its Monte Carlo extrapolation.
sys.path.insert(0,str(BASE/'src'));os.environ['REPRO_OUTPUT_DIR']=str(VER);track(BASE/'src/medals.py');import medals as M
d=read(BASE/'data/wind/marks.csv');old=read(ROOT/'winner_share_thresholds.csv');fixed=[]
for _,r in old.iterrows():
 z=d[d.race_id.eq(r.race_id)&d.status.eq('OK')].copy();z['place']=pd.to_numeric(z.place);z=z.sort_values('place');time=np.rint(pd.to_numeric(z.result).to_numpy()*1000).astype(int);place=z.place.to_numpy().astype(int);lane=pd.to_numeric(z.lane).to_numpy().astype(int)
 def prob(g):
  p,_=M.simple_probability(time,place,lane,g,'winner');assert p is not None;return p
 upper=max(10.,float(r.parent_lane_slope_ms));root=brentq(lambda g:prob(g)-.5,1e-12,upper,xtol=1e-12);row=r.to_dict();row['share_continuous_p50']=root/r.parent_lane_slope_ms;row['eps_largest_continuous_p50']=1-root/r.parent_lane_slope_ms;row['attainable_share_zero_to_one']=root<=r.parent_lane_slope_ms+1e-12;row['method']='Analytic winner probability root, allowing share >1 for an unattainable threshold';fixed.append(row)
save('winner_share_thresholds-c.csv',fixed)
js('single_line_assumptions-b.json',dict(field='Actual nine-championship sex/composition mixture, each championship weighted 1/9; synthesized as one common-offset line',field_size=N,response_share=0,true_offset='alpha=e+d=h; no response offset p',offset_grid_step_ms=.25,offset_min_ms=0,offset_max_ms=30,standard=['P','L'],L_reference_false_responders=ft,test='independent normal error SD as specified; two-SD review band; correct binary decision if settled correctly'))
progress('thresholds-b','Single-line verified-offset thresholds completed for every accuracy, early distribution, review setting, prevalence and both standards on a 0.25 ms grid. Above-range medal thresholds refined analytically in a new file.')
