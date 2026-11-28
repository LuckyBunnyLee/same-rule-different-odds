import os
from pathlib import Path
from evaluator_d import *
axes=loadjs(ROOT/'components_axes.json');old=np.load(ROOT/'components-a.npz');P=old['P'].copy();L=old['L'].copy();e=Evaluator();rules=axes['rules'];champs=axes['championships'];accuracy=axes['accuracy_sd'];rhos=axes['rho'];changed=['verified','alarm_test_25_10','alarm_test_15_15']
def vector(c):return np.r_[c['W'],c['MR'],c['M'],c['V']]
for standard in ['P','L']:
 for i,rho in enumerate([0.] if standard=='P' else rhos):
  for ei,early in enumerate(EARLY):
   for si,sd in enumerate(accuracy):
    for ci,champ in enumerate(champs):
     for rule in changed:
      v=vector(e.components(rule,champ,standard,rho,early,sd));j=rules.index(rule)
      if standard=='P':P[ei,si,ci,j]=v
      else:L[i,ei,si,ci,j]=v
  e.cache.clear();e.cell_cache.clear();e.endpoint_cache.clear();e.scalar_cache.clear();print('Refined',standard,rho,flush=True)
with (ROOT/'components-b.npz').open('xb') as f:np.savez_compressed(f,P=P,L=L)
js('integration_refinement.json',dict(reason='Inverse-CDF quadrature showed a worst 32/64 difference of 0.0001156311 expected errors in a sensitivity component; replaced by direct normal-variate quadrature',range_SD=[-10,10],order_per_segment=32,P_max_change=float(abs(P-old['P']).max()),L_max_change=float(abs(L-old['L']).max()),unchanged='Every static rule and every exact base-reproduction cell',final_evaluator='evaluator_d.py',supersedes='components-a.npz; all -a comparison and threshold tables'))
progress('components-b','Normal-error integration refined on the normal variate, replacing inverse-CDF tail quadrature. New component cube preserves every static rule and exact base-reproduction cell.')
