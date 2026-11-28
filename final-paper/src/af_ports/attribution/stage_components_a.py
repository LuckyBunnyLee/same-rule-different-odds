import os
from pathlib import Path
from evaluator_c import *
assert loadjs(ROOT/'evaluator_config-b.json')['passed'];e=Evaluator();rules=e.data['rules'];champs=e.data['target'];rhos=np.round(np.arange(-.5,1.5001,.05),2);accuracies=[1.,2.,3.,5.]
P=np.empty((len(EARLY),len(accuracies),len(champs),len(rules),10));L=np.empty((len(rhos),len(EARLY),len(accuracies),len(champs),len(rules),10))
def vector(c):return np.r_[c['W'],c['MR'],c['M'],c['V']]
for j,kind in enumerate(EARLY):
 for k,sd in enumerate(accuracies):
  for ci,c in enumerate(champs):
   for ri,r in enumerate(rules):P[j,k,ci,ri]=vector(e.components(r,c,early=kind,accuracy=sd))
print('Purpose components complete',flush=True)
for i,rho in enumerate(rhos):
 for j,kind in enumerate(EARLY):
  for k,sd in enumerate(accuracies):
   for ci,c in enumerate(champs):
    for ri,r in enumerate(rules):L[i,j,k,ci,ri]=vector(e.components(r,c,standard='L',rho=rho,early=kind,accuracy=sd))
 e.cache.clear();e.cell_cache.clear();e.endpoint_cache.clear();e.scalar_cache.clear()
 print('Letter components rho',rho,flush=True)
assert np.isfinite(P).all() and np.isfinite(L).all() and P.min()>-1e-12 and L.min()>-1e-12
with (ROOT/'components-a.npz').open('xb') as f:np.savez_compressed(f,P=P,L=L)
js('components_axes.json',dict(rules=rules,championships=champs,rho=rhos.tolist(),early=EARLY,accuracy_sd=accuracies,components=['W_correct_review','W_fallback','W_wrong_review','MR_correct_review','MR_fallback','MR_wrong_review','M_correct_review','M_fallback','M_wrong_review','V'],review_combination='a*(1-w), 1-a, a*w'))
progress('components','All P and L/rho component integrals computed for every rule, four early distributions, four test accuracies and all nine championships; review/prevalence mixtures remain exact linear operations.')
