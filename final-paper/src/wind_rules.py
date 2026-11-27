"""Fixed-field wind-rule scoreboard and 10,000 joint truth simulations per round."""
from wind_support import *
from fractions import Fraction as Q
import itertools
from scipy.special import ndtr,ndtri
OUT=ROOT/'rules';OUT.mkdir(exist_ok=False)
co=read(COHORTS/'rounds.csv');co=co[co.verified_replay].copy();d=read(COHORTS/'analysis_marks.csv');own=read(ROOT/'pairs/direct-estimates.csv');own=own.set_index('event')
assert len(co)==86 and co.q_slots.sum()==245 and co.loc[co['round'].eq('SF'),'q_slots'].sum()==89
RULES=['R0_current','R1_adjusted','R2_margin_10ms','R2_margin_20ms','R2_margin_30ms','R3_certain_pairs','R4_ceiling'];N=10000;MODELS=['published_scale','own_estimate_normal'];rng=np.random.default_rng(20261127058)
scale=rng.uniform(.5,1.5,N);ownbeta={e:rng.normal(float(own.loc[e,'b']),float(own.loc[e,'se']),N) for e in ['100m','200m','hurdles']}
champs=sorted(set(co.comp+co.year.astype(str)));samples={model:{scope:np.zeros((N,len(RULES)),int) for scope in ['ALL','FINALS']+champs+[c+'_FINALS' for c in champs]} for model in MODELS}
def interval(ev,t,w):
 t=Q(str(t));w=Q(str(w));vals=[]
 for tt in [t-Q('.01'),t]:
  a=-Q('.0449')+Q('.009459')*tt if ev=='100m' else Q('.09' if ev=='200m' else '.093');b=Q('.0042' if ev=='100m' else '.01');vertex=a/(2*b)
  for ww in [w-Q('.1'),w]+([vertex] if w-Q('.1')<=vertex<=w else []):vals.append(tt+a*ww-b*ww*ww)
 return min(vals),max(vals)
record=[];roundstats=[];certificate=[];literal=[];global_r4={m:{scope:np.zeros(N,int) for scope in ['ALL','FINALS']+champs+[c+'_FINALS' for c in champs]} for m in MODELS};pointcount=0
for row in co.itertuples():
 a=d[d.event.eq(row.event)&d.comp.eq(row.comp)&d.year.eq(row.year)&d.sex.eq(row.sex)&d['round'].eq(row.round)].sort_values('mark_id').reset_index(drop=True)
 k=int(row.q_slots);q=np.flatnonzero(a.qual.eq('Q'));cand=np.flatnonzero(~a.qual.eq('Q'));old=set(np.flatnonzero(a.qual.eq('q')));current=set(q)|old;field=len(current);adjusted=a.zero_wind_time_s.to_numpy();pointorder=sorted(cand,key=lambda i:(adjusted[i],a.iloc[i].mark_id));oracle=set(pointorder[:k]);pointcount+=len(old-oracle)
 selections=[current,set(q)|oracle]
 for margin in [.01,.02,.03]:
  selected=old.copy()
  while True:
   outsider=min(set(cand)-selected,key=lambda i:(adjusted[i],a.iloc[i].mark_id));slow=max(selected,key=lambda i:(adjusted[i],a.iloc[i].mark_id))
   if adjusted[slow]-adjusted[outsider]<=margin+1e-10:break
   selected.remove(slow);selected.add(outsider)
  selections.append(set(q)|selected)
 # R3: maximum set of disjoint robust-improvement swaps among point replacements.
 gains=sorted(oracle-old,key=lambda i:(adjusted[i],a.iloc[i].mark_id));losses=sorted(old-oracle,key=lambda i:(adjusted[i],a.iloc[i].mark_id));lim={i:interval(row.event,a.iloc[i].time_s,a.iloc[i].wind) for i in set(gains+losses)}
 best=[];score=(-1,-1.)
 for perm in itertools.permutations(losses):
  edges=[(i,j) for i,j in zip(gains,perm) if lim[j][0]>lim[i][1]];newscore=(len(edges),sum(adjusted[j]-adjusted[i] for i,j in edges))
  if newscore>score:best=edges;score=newscore
 certain=old.copy()
 for i,j in best:
  certain.remove(j);certain.add(i);certificate.append(dict(cohort_id=row.cohort_id,incoming_mark_id=a.iloc[i].mark_id,outgoing_mark_id=a.iloc[j].mark_id,lower_still_air_improvement_ms=float((lim[j][0]-lim[i][1])*1000)))
 selections.append(set(q)|certain)
 ceiling=set(sorted(range(len(a)),key=lambda i:(adjusted[i],a.iloc[i].mark_id))[:field]);selections.append(ceiling)
 assert len(selections)==len(RULES) and all(len(s)==field for s in selections) and all(set(q)<=s for s in selections[:-1])
 c=row.comp+str(row.year);scopes=['ALL',c]+(['FINALS',c+'_FINALS'] if row.round=='SF' else [])
 masks=[]
 for rule,S in zip(RULES,selections):
  mask=np.array([i in S for i in range(len(a))]);masks.append(mask);point_unfair=len(oracle-S)
  eligible_selected=set(S)-set(q);outside=set(cand)-set(S)
  literal_bad=sum(any(adjusted[j]<adjusted[i]-1e-10 for j in outside) for i in eligible_selected)
  literal.append(dict(cohort_id=row.cohort_id,rule=rule,benchmark_replacement_unfair=point_unfair,literal_any_faster_excluded_count=literal_bad))
  record.append(dict(cohort_id=row.cohort_id,championship=c,event=row.event,sex=row.sex,round=row.round,rule=rule,time_places=k,field_places=field,places_changed=len(current-S),unfair_time_places_if_published_true=point_unfair,changed_automatic_places=len(set(q)-S),selected_mark_ids=';'.join(a.iloc[i].mark_id for i in sorted(S))))
 # Truncated N(0,.2²) error conditioned to the rule-book support (-.1,0].
 heats=sorted(a.race_id.unique());heatindex=pd.Categorical(a.race_id,categories=heats).codes;U=rng.random((N,len(heats)));errors=.2*ndtri(ndtr(-.5)+U*(ndtr(0)-ndtr(-.5)));W=a.wind.to_numpy()[None,:]+errors[:,heatindex];T=a.time_s.to_numpy()[None,:]-.01*rng.random((N,len(a)))
 for model in MODELS:
  if model=='published_scale':
   C=(-.0449+.009459*T)*W-.0042*W*W if row.event=='100m' else (.09 if row.event=='200m' else .093)*W-.01*W*W
   truth=T+scale[:,None]*C
  else:
   family='hurdles' if row.event in ['100mH','110mH'] else row.event;truth=T-ownbeta[family][:,None]*W
  trueq=cand[np.argsort(truth[:,cand],axis=1,kind='stable')[:,:k]]
  for j,mask in enumerate(masks):
   unfair=np.sum(~mask[trueq],axis=1)
   for scope in scopes:samples[model][scope][:,j]+=unfair
   roundstats.append(dict(model=model,cohort_id=row.cohort_id,championship=c,event=row.event,sex=row.sex,round=row.round,rule=RULES[j],expected_unfair=float(unfair.mean()),p05=float(np.quantile(unfair,.05)),p95=float(np.quantile(unfair,.95))))
  fulloracle=np.argsort(truth,axis=1,kind='stable')[:,:field];globalbad=np.sum(~masks[-1][fulloracle],axis=1)
  for scope in scopes:global_r4[model][scope]+=globalbad
 print('F simulated',row.cohort_id,flush=True)
assert pointcount==32
records=pd.DataFrame(record);save(OUT/'record-by-round.csv',records);save(OUT/'rounding-certificates.csv',certificate);save(OUT/'literal-fairness-diagnostic.csv',literal);save(OUT/'uncertainty-by-round.csv',roundstats)
roll=[]
for scope in ['ALL','FINALS']+champs+[c+'_FINALS' for c in champs]:
 x=records if scope=='ALL' else records[records['round'].eq('SF')] if scope=='FINALS' else records[records.championship.eq(scope.replace('_FINALS',''))&((records['round'].eq('SF')) if scope.endswith('_FINALS') else True)]
 for rule,a in x.groupby('rule'):
  roll.append(dict(scope=scope,rule=rule,places_changed=int(a.places_changed.sum()),unfair_if_published_true=int(a.unfair_time_places_if_published_true.sum()),changed_automatic_places=int(a.changed_automatic_places.sum()),time_place_denominator=int(a.time_places.sum()),field_place_denominator=int(a.field_places.sum())))
save(OUT/'record-rollup.csv',roll);unc=[];globalstats=[]
for model in MODELS:
 for scope,arr in samples[model].items():
  for j,rule in enumerate(RULES):unc.append(dict(model=model,scope=scope,rule=rule,expected_unfair=float(arr[:,j].mean()),p05=float(np.quantile(arr[:,j],.05)),p95=float(np.quantile(arr[:,j],.95)),mc_se=float(arr[:,j].std(ddof=1)/np.sqrt(N))))
  x=global_r4[model][scope];globalstats.append(dict(model=model,scope=scope,expected_global_unfair_R4=float(x.mean()),p05=float(np.quantile(x,.05)),p95=float(np.quantile(x,.95))))
save(OUT/'uncertainty-rollup.csv',unc);save(OUT/'ceiling-global-field-unfairness.csv',globalstats)
for model in MODELS:
 save(OUT/(model+'-total-draws.csv'),pd.DataFrame(samples[model]['ALL'],columns=RULES))
rr=pd.DataFrame(roll);uu=pd.DataFrame(unc)
assert rr.query("scope=='ALL' and rule=='R0_current'").unfair_if_published_true.iloc[0]==32 and rr.query("scope=='FINALS' and rule=='R0_current'").unfair_if_published_true.iloc[0]==13
needs={'R0_current':'Published raw times only','R1_adjusted':'One wind reading per heat and a wind model','R2_margin_10ms':'Wind/model plus a 10 ms switch margin','R2_margin_20ms':'Wind/model plus a 20 ms switch margin','R2_margin_30ms':'Wind/model plus a 30 ms switch margin','R3_certain_pairs':'Wind/model, centisecond/tenth rounding bounds, exact swap certificates','R4_ceiling':'Ceiling only; remove automatic-qualification protection'}
def uncertainty(model,scope,rule):return uu[uu.model.eq(model)&uu.scope.eq(scope)&uu.rule.eq(rule)].iloc[0]

js(OUT/"protocol.json",dict(seed=20261127058,draws=N,models=MODELS,scale="Uniform(.5,1.5), one shared draw across rounds",heat_wind="Shared truncated N(0,.2**2) in [-.1,0] per heat",latent_time="Uniform in preceding printed hundredth",own_slope="Independent normal draw per fitted family, shared across its rounds; untruncated signs",field_sizes_preserved=True,automatic_qualifiers_preserved_except_ceiling=True))
