import os
from pathlib import Path
"""Executed gate: reproduce the stored nine-championship scoreboard from primitives."""
from attrib_core_a import *
B,P=sources();out=ROOT/'base-a';out.mkdir(exist_ok=False)
raw,hist=P.load();off=read(VER/'model/offsets.csv').set_index('championship');ref=loadjs(VER/'model/reference.json');model=loadjs(VER/'model/model.json');expected=read(VER/'comparison/model_scoreboard.csv');guard=1.645*model['u']
errors=np.load(track(VER/'impact/shared_errors_d.npz'));delta=errors['calibration_error'];measurement=errors['check_error'];assert delta.shape==(5000,18)
details=[];rng=np.random.default_rng(20261126)
for ci,c in enumerate(off.index):
 if c not in P.TARGET:continue
 g=raw[raw.championship.eq(c)].copy();o=float(off.loc[c,'offset']);se=float(off.loc[c,'se'])
 for policy in ['current','guard','calibration','installation']:
  values={key:np.zeros(5000) for key in ['wrong','review','wrong0']}
  for (sex,comp),cell in g.groupby(['sex','composition_ms']):
   p=B.probabilities(policy,ref[sex+'_exgauss']['params'],o+comp,o,o+delta[:,ci],se,o+measurement[:,ci],guard)
   values['wrong']+=len(cell)*p['wrong'];values['review']+=len(cell)*p['review'];values['wrong0']+=len(cell)*p['wrong_unresolved']
  p=B.probabilities(policy,ref['M_exgauss']['params'],o,o,o+delta[:,ci],se,o+measurement[:,ci],guard)
  details.append(dict(championship=c,policy=policy,W=float(values['wrong'].mean()),W0=float(values['wrong0'].mean()),M=float(np.mean(p['invalid_retained'])),M0=float(np.mean(p['invalid_unresolved'])),V=float(values['review'].mean())))
 # Preserve every RNG-consuming bootstrap call in the original order. Only L
 # (race-updated per-line) is scored; the discarded W/day calls still advance RNG.
 for version,lag in [('W','race'),('L','race'),('W','day'),('L','day')]:
  cut,low,high,active,meta=P.bootstrap_limits(g,version,5000,rng,lag)
  if version=='L' and lag=='race':
   with (out/(c+'-limits.npz')).open('xb') as f:np.savez_compressed(f,cut=cut,low=low,high=high,active=active,start_id=g.start_id.to_numpy(dtype=str))
   v=P.score_from_limits(g,ref,o,cut,low,high,active)
   details.append(dict(championship=c,policy='day_one',W=float(v['wrong'].mean()),W0=float(v['wrong_current_fallback'].mean()),M=float(v['early'].mean()),M0=float(v['early_current_fallback'].mean()),V=float(v['review'].mean())))
 print('Base regenerated',c,flush=True)
detail=pd.DataFrame(details);save('base-a/by-championship.csv',detail);rows=[]
for r in expected.itertuples():
 a=detail[detail.policy.eq(r.policy)];assert len(a)==9
 actual=dict(wrong_all_reviews=a.W.mean(),wrong_no_reviews=a.W0.mean(),early_all_reviews_pct=100*a.M.mean(),early_no_reviews_pct=100*a.M0.mean(),reviews=a.V.mean())
 for metric,value in actual.items():
  target=float(getattr(r,metric));error=float(value-target);rows.append(dict(policy=r.policy,metric=metric,expected=target,reproduced=float(value),difference=error,passed=abs(error)<1e-12))
save('CHECK-base.csv',rows)
assert all(r['passed'] for r in rows),[r for r in rows if not r['passed']]
js('base-a/config.json',dict(draws=5000,seed=20261126,guard_ms=guard,target=P.TARGET,passed=True,checks=len(rows),maximum_absolute_error=max(abs(r['difference']) for r in rows),scope='Recomputed original integrals and bootstrap limits; no stored scoreboard value used as an evaluated result.'))
progress('base','PASS: all 25 scoreboard cells reproduced within 1e-12; original 5,000 bootstrap draws and shared errors regenerated before any attribution work.')
print(pd.DataFrame(rows).to_string(index=False))
