import os
from pathlib import Path
from attrib_core_a import *
axes=loadjs(ROOT/'components_axes.json');cube=np.load(ROOT/'components-b.npz');rules=axes['rules'];champs=axes['championships'];rhos=np.array(axes['rho']);early=axes['early'];sds=axes['accuracy_sd']
aa=[0.,.5,.75,.9,1.];ww=[0.,.1,.25];kk=np.array([.05,.2,.5,1.,2.]);scopes={'nine':None,'WCH2022':champs.index('WCH2022'),'WCH2025':champs.index('WCH2025')}
oper=np.array([not r.startswith('ceiling') for r in rules]);mask=(rhos>=0)&(rhos<=1);ri0=np.flatnonzero(mask);P=cube['P'];L=cube['L'];base=[];front=[];cross=[];regret=[];regions=[];curves=[]
def combine(x,a,w):
 t=np.array([a*(1-w),1-a,a*w]);return np.stack([x[...,0:3]@t,x[...,3:6]@t,x[...,6:9]@t,x[...,9]],axis=-1)
def pareto(x):
 return [not any(np.all(y<=v+1e-10) and np.any(y<v-1e-10) for y in x) for v in x]
def addids(df,prefix):df.insert(0,'row_id',[f'{prefix}{i+1:07d}' for i in range(len(df))]);return df
attrpath=ROOT/'attribution_calls-b.csv';senspath=ROOT/'frontier_sensitivity-b.csv';firstA=firstF=True;arow=frow=0
with attrpath.open('x',encoding='utf-8',newline='') as af,senspath.open('x',encoding='utf-8',newline='') as ff:
 for ei,ek in enumerate(early):
  for si,sd in enumerate(sds):
   for a in aa:
    for w in ww:
     pv=combine(P[ei,si],a,w);lv=combine(L[:,ei,si],a,w)
     for scope,ci in scopes.items():
      pp=pv.mean(axis=0) if ci is None else pv[ci];ll=lv.mean(axis=1) if ci is None else lv[:,ci]
      meta=dict(scope=scope,early=ek,sd=sd,a=a,w=w)
      fdf=pd.DataFrame([dict(meta,rule=r,W=v[0],MR=v[1],M=v[2],V=v[3]) for r,v in zip(rules,pp)])
      fdf['frontier_WM']=pareto(pp[:,[0,2]]);fdf['frontier_WMV']=pareto(pp[:,[0,2,3]]);fdf.insert(0,'row_id',[f'F{frow+i+1:07d}' for i in range(len(fdf))]);frow+=len(fdf)
      fdf.to_csv(ff,index=False,header=firstF,float_format='%.12g');firstF=False
      if ek=='uniform20' and sd==2 and a==1 and w==0:base.extend(fdf.to_dict('records'))
      # rho-major, then rule; five prevalence totals share the same integrals.
      es=ll[:,:,0,None]+ll[:,:,1,None]+ll[:,:,2,None]*kk
      adf=pd.DataFrame(dict(rho=np.repeat(rhos,len(rules)),rule=np.tile(rules,len(rhos)),W=ll[:,:,0].ravel(),MR=ll[:,:,1].ravel(),M=ll[:,:,2].ravel(),V=ll[:,:,3].ravel()))
      for key,val in meta.items():adf[key]=val
      for ki,k in enumerate(kk):adf[f'E_kappa_{k:g}']=es[:,:,ki].ravel()
      adf.insert(0,'row_id',[f'L{arow+i+1:07d}' for i in range(len(adf))]);arow+=len(adf);adf.to_csv(af,index=False,header=firstA,float_format='%.12g');firstA=False
      if ek=='uniform20' and sd==2 and a==1 and w==0:curves.extend(adf.to_dict('records'))
      for ki,k in enumerate(kk):
       ev=es[:,:,ki];best=ev.min(axis=1);bestop=ev[:,oper].min(axis=1)
       for rj,r in enumerate(rules):
        er=ev[mask,rj];rr=(ev[:,rj]-best)[mask];rr_op=(ev[:,rj]-bestop)[mask]
        regret.append(dict(meta,kappa=k,rule=r,worst_E=er.max(),rho_worst_E=rhos[mask][np.argmax(er)],worst_regret=rr.max(),rho_worst_regret=rhos[mask][np.argmax(rr)],worst_regret_operational=rr_op.max(),actionable=bool(oper[rj])))
       for j,rho in enumerate(rhos):
        wins=';'.join(np.array(rules)[ev[j]<=best[j]+1e-10]);wops=';'.join(np.array(rules)[oper&(ev[j]<=bestop[j]+1e-10)])
        regions.append(dict(meta,kappa=k,rho=rho,best_E=best[j],best_rules=wins,best_actionable_E=bestop[j],best_actionable_rules=wops))
       for r in ['day_25_10','day_15_15']:
        delta=ev[:,rules.index(r)]-ev[:,0];changes=np.flatnonzero((delta[:-1]<-1e-10)&(delta[1:]>=-1e-10))
        intervals=[];bounds=[]
        for j in changes:
         crossing=rhos[j]-delta[j]*(rhos[j+1]-rhos[j])/(delta[j+1]-delta[j]);intervals.append(f'{crossing:.8f}');bounds.append(f'[{rhos[j]:.4f},{rhos[j+1]:.4f}]')
        cross.append(dict(meta,kappa=k,rule=r,stops_helping_interpolated=';'.join(intervals),grid_brackets=';'.join(bounds),rho_helpful=';'.join(f'{x:g}' for x,d in zip(rhos,delta) if d<-1e-10)))
     print('Compared',ek,sd,a,w,flush=True)
save('frontier_base-b.csv',base);save('attribution_calls_base-b.csv',curves)
save('automatic_crossings-b.csv',addids(pd.DataFrame(cross),'C'))
reg=pd.DataFrame(regret);grp=['scope','early','sd','a','w','kappa'];reg['minimax_regret_all']=reg.worst_regret<=reg.groupby(grp).worst_regret.transform('min')+1e-10
opmin=reg[reg.actionable].groupby(grp).worst_regret_operational.min().rename('operational_min');reg=reg.join(opmin,on=grp);reg['minimax_regret_operational']=reg.actionable&(reg.worst_regret_operational<=reg.operational_min+1e-10)
save('worst_case_regret-b.csv',addids(reg,'R'));save('winning_regions-b.csv',addids(pd.DataFrame(regions),'G'))
f=read(senspath);save('frontier_membership_summary-b.csv',f.groupby(['scope','rule']).agg(scenarios=('row_id','size'),on_WM=('frontier_WM','sum'),on_WMV=('frontier_WMV','sum')).reset_index())
# A reversal means one rule has strictly less W in one scenario and strictly more in another; likewise M and E under P.
revs=[]
for scope in scopes:
 fs=f[f.scope==scope]
 for metric in ['W','M']:
  pivot=fs.pivot(index=['early','sd','a','w'],columns='rule',values=metric)
  for i,r in enumerate(rules):
   for s in rules[i+1:]:
    delta=pivot[r]-pivot[s]
    if delta.min()<-1e-10 and delta.max()>1e-10:revs.append(dict(scope=scope,metric=metric,rule_a=r,rule_b=s,minimum_difference=delta.min(),maximum_difference=delta.max(),scenario_min=str(delta.idxmin()),scenario_max=str(delta.idxmax())))
save('rule_order_changes-b.csv',addids(pd.DataFrame(revs),'O'))
js('comparison_coverage-b.json',dict(frontier_rows=frow,attribution_rows=arow,review_settlement=aa,wrong_settled=ww,kappa=kk.tolist(),scopes=list(scopes),attribution_grid=rhos.tolist(),frontier_definition='No other rule weakly improves all displayed metrics and strictly improves at least one, tolerance 1e-10',order_reversal_count=len(revs),crossing_method='Linear interpolation within reported grid bracket; full helpful-grid list retained',total_unit='expected errors per championship; nine is unweighted championship mean'))
progress('comparisons-b','Purpose frontiers and all Letter attribution totals, crossing brackets, winning regions and worst-case regrets completed across every specified scenario. All five prevalence totals are columns of each attribution row.')
