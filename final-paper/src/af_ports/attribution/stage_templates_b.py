import os
from pathlib import Path
from evaluator_b import *
import inspect,pickle
assert loadjs(ROOT/'base-a/config.json')['passed']
B,P=sources();raw,_=P.load();off=read(VER/'model/offsets.csv').set_index('championship');ref=loadjs(VER/'model/reference.json');cfg=loadjs(ROOT/'base-a/config.json');errors=np.load(track(VER/'impact/shared_errors_d.npz'));delta=errors['calibration_error'];measurement=errors['check_error'];target=P.TARGET
templates={};guardvalues=sorted(set([float(g) for g in np.arange(0,30.0001,2.5)]+[15.2,cfg['guard_ms']]))
rules=['current']+[f'guard_{g:.9f}' for g in guardvalues]+['day_25_10','day_15_15','review_25_10','review_15_15','verified','alarm_test_25_10','alarm_test_15_15','ceiling_paper','ceiling_exact','paper_installation']
for rule in rules:templates[rule]={}
activation=[]
def nextday(g,active):
 result=np.zeros_like(active);ix={x:i for i,x in enumerate(g.index)}
 by={}
 for race in P.races_for(g):by.setdefault(race['line'],[]).append(race)
 for line,races in by.items():
  cols=[ix[r['indices'][0]] for r in races];act=active[:,cols];first=np.argmax(act,axis=1);has=act.any(axis=1)
  for j in np.unique(first[has]):
   assert j>0;selected=np.flatnonzero(has&(first==j));date=races[j-1]['date'];dest=[ix[i] for r in races if r['date']>date for i in r['indices']]
   if dest:result[np.ix_(selected,dest)]=True
 return result
for ci,c in enumerate(off.index):
 if c not in target:continue
 g=raw[raw.championship.eq(c)].copy();alpha=float(off.loc[c,'offset']);se=float(off.loc[c,'se']);old=np.load(ROOT/'base-a'/(c+'-limits.npz'));assert np.array_equal(old['start_id'],g.start_id.to_numpy())
 savedalt=np.load(ROOT/(c+'-15-15-limits.npz'));alt=(savedalt['cut'],savedalt['low'],savedalt['high'],savedalt['active']);cache={'25_10':(old['cut'],old['low'],old['high'],old['active']),'15_15':alt[:4]};after={s:nextday(g,v[3]) for s,v in cache.items()}
 for rule in rules:templates[rule][c]=[]
 for (sex,comp),cell in g.groupby(['sex','composition_ms']):
  mask=(g.sex.eq(sex)&g.composition_ms.eq(comp)).to_numpy();n=len(cell);base=dict(sex=sex,comp=float(comp),n=n,kind='static')
  def add(rule,Fm,Pm,Bm):templates[rule][c].append(dict(base,F=Fm,P=Pm,B=Bm))
  add('current',point(100),point(100),point(100))
  for guard in guardvalues:add(f'guard_{guard:.9f}',point(100-guard),point(100-guard),point(100-guard))
  for setting,(cut,low,high,active) in cache.items():
   L=low[:,mask];U=high[:,mask];fallback=np.clip(100,L,U);add('day_'+setting,empirical(L),empirical(U),empirical(fallback))
   add('review_'+setting,empirical(np.minimum(100,L)),empirical(np.maximum(100,U)),point(100))
   templates['alarm_test_'+setting][c].append(dict(sex=sex,comp=float(comp),n=n,kind='verified',p_active=float(after[setting][:,mask].mean())))
  templates['verified'][c].append(dict(sex=sex,comp=float(comp),n=n,kind='verified',p_active=1.))
  est=alpha+delta[:,ci];add('ceiling_paper',empirical(100+est),empirical(100+est),empirical(100+est));add('ceiling_exact',point(100+alpha),point(100+alpha),point(100+alpha))
  Lt=99.5+np.minimum(0,est-1.96*se);Ut=100.5+np.maximum(0,est+1.96*se);t=np.minimum(100,100+alpha+measurement[:,ci]-2.5);v=np.maximum(100,100+alpha+measurement[:,ci]+2.5);q=t>80;keep=v<120
  flag=measure([(np.minimum(80,Lt),np.full(5000,1/5000)),(t,q/5000),(np.array([80.]),np.array([-q.mean()]))]);pas=measure([(v,keep/5000),(np.array([120.]),np.array([-keep.mean()])),(np.maximum(120,Ut),np.full(5000,1/5000))]);add('paper_installation',flag,pas,point(100))
 for setting,value in after.items():
  for sid,p in zip(g.start_id,value.mean(0)):activation.append(dict(championship=c,start_id=sid,setting=setting,next_day_test_activation_probability=float(p)))
 print('Templates built',c,flush=True)
save('test_activation_probabilities-b.csv',activation)
data=dict(templates=templates,offsets=off.offset.to_dict(),target=target,reference=ref,guard_values=guardvalues,rules=[r for r in rules if r!='paper_installation'])
with (ROOT/'templates-b.pkl').open('xb') as f:pickle.dump(data,f,protocol=4)
e=Evaluator();expected=read(VER/'comparison/model_scoreboard.csv');mapped={'current':'current','guard':f"guard_{cfg['guard_ms']:.9f}",'day_one':'day_25_10','installation':'paper_installation','calibration':'ceiling_paper'};checks=[]
for r in expected.itertuples():
 for a,suffix in [(1.,'all_reviews'),(0.,'no_reviews')]:
  val=e.aggregate(mapped[r.policy],resolution=a)
  for metric,key,mult in [('wrong_'+suffix,'W',1),('early_'+suffix+'_pct','M',100)]:
   x=val[key]*mult;want=float(getattr(r,metric));checks.append(dict(policy=r.policy,metric=metric,expected=want,reproduced=x,error=x-want,passed=abs(x-want)<1e-12))
 val=e.aggregate(mapped[r.policy]);checks.append(dict(policy=r.policy,metric='reviews',expected=r.reviews,reproduced=val['V'],error=val['V']-r.reviews,passed=abs(val['V']-r.reviews)<1e-12))
save('CHECK-evaluator-base-b.csv',checks);assert all(r['passed'] for r in checks),[r for r in checks if not r['passed']]
js('evaluator_config-b.json',dict(passed=True,rules=data['rules'],guard_values=guardvalues,normal_quadrature_order_per_segment=32,model_true_offset_resolution='championship: preserves the paper nine-meet model; empirical line-shift record is separate',purpose_test_response_share=0,ceiling_exact='knows alpha but not rho: cut 100+alpha',ceiling_paper='same cut with original fitted calibration errors; needed for exact printed-base reproduction',review_error='settled wrong means the correct binary decision is reversed',maximum_base_error=max(abs(r['error']) for r in checks)))
progress('evaluator-b','PASS: the new single endpoint evaluator independently reproduces all 25 stored base cells; both alarm settings, review regions and next-day test activation prepared.')
print(pd.DataFrame(checks).to_string(index=False))
