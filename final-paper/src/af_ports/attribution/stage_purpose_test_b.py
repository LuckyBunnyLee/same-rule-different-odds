import os
from pathlib import Path
from evaluator_e import *
e=Evaluator();axes=loadjs(ROOT/'components_axes.json');rows=[]
for rho in axes['rho']:
 for scope in ['nine','WCH2022','WCH2025']:
  for rule in ['current','review_25_10','verified','alarm_test_25_10']:
   for a,w in [(0.,0.),(.5,0.),(1.,0.),(1.,.25)]:
    v=e.aggregate(rule,scope,standard='P',rho=rho,early='uniform20',accuracy=2.,resolution=a,wrong_review=w)
    rows.append(dict(scope=scope,rho=rho,rule=rule,a=a,w=w,sd=2,early='uniform20',kappa=.5,**v,E=v['W']+.5*v['M']))
 e.cache.clear();e.cell_cache.clear();e.endpoint_cache.clear();e.scalar_cache.clear()
df=pd.DataFrame(rows);df.insert(0,'row_id',[f'P{i+1:05d}' for i in range(len(df))]);save('purpose_test_response_share-b.csv',df)
save('purpose_test_summary-b.csv',pd.DataFrame(rows).query("scope=='nine' and rho in [0,.5,1] and a==1 and w==0").reset_index(drop=True).assign(row_id=lambda d:[f'Y{i+1:04d}' for i in range(len(d))]))
progress('purpose-test-b','Added a separate Purpose diagnostic: a physical test measures e+d, not p. The Purpose frontier assumes p=0 for that test; this extra table varies p while keeping the Purpose right limit at 100+alpha.')
