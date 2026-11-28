import os
from pathlib import Path
"""Independent checks for the held-out analysis; all writes new, no names or network."""
import importlib.util,json,hashlib,itertools
from pathlib import Path
spec=importlib.util.spec_from_file_location('windheld_core',Path(__file__).with_name('core-a.py'));c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
import numpy as np,pandas as pd
checks=[]
def check(label,passed,detail=''):
    assert passed,label;checks.append(dict(check=label,passed=True,detail=detail))
inputs=json.loads((c.WORK/'input-hashes-a.json').read_text())
for path,expected in inputs.items():check('input hash unchanged: '+Path(path).name,hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected)
p=c.load('pairs-a.csv');held=c.load('heldout-pairs-a.csv');z=c.load('repeat-starts-a.csv');models=c.load('fold-models-a.csv');met=c.load('part1-metrics-a.csv')
for column in ['y_adjusted','own_pred_adjusted','published_pred_adjusted']:held[column]=pd.to_numeric(held[column],errors='coerce')
check('pair sample reproduces',len(p)==2095 and p.athlete_id.nunique()==618)
source=Path(os.environ['AF_REPRO_OUTPUT'])/'wind_extended/pairs/all-pairs.csv'
orig=pd.read_csv(source);merged=p.merge(orig,on=['athlete_id','championship','event','sex','mark_i','mark_j'],validate='one_to_one')
check('every pair agrees with original producer',len(merged)==2095 and np.allclose(merged.y,merged.observed_difference_s,atol=1e-12) and np.allclose(merged.published_pred,merged.predicted_difference_s,atol=1e-12))
for champ,a in held.groupby('championship'):
    train=p[p.championship!=champ]
    for row in a.itertuples():
        base=train[train.transition==row.transition]
        if not len(base):assert not row.supported;continue
        fit=models[(models.held_out==champ)&(models.family==('hurdles' if row.event in ['100mH','110mH'] else row.event))].iloc[0]
        assert abs(row.y_adjusted-(row.y-base.y.mean()))<1e-11
        assert abs(row.own_pred_adjusted-fit.beta*(row.dw-base.dw.mean()))<1e-11
        assert abs(row.published_pred_adjusted-(row.published_pred-base.published_pred.mean()))<1e-11
check('training-only offsets and family coefficients for every pair',True)
check('unseen repechage support handled explicitly',int((~held.supported).sum())==108 and int(held.supported.sum())==1987 and set(held.loc[~held.supported,'championship'])=={'OG2024'})
# One refitted bootstrap coefficient checked against a literal expanded-data FE regression.
ath=sorted(p.athlete_id.unique());counts=np.random.default_rng(20261128061).multinomial(len(ath),np.ones(len(ath))/len(ath));amap=dict(zip(ath,counts))
a,X,y=c.coefficient_design(z,['100m']);keep=(a.championship!='WCH2025').to_numpy();ww=a.athlete_id.map(amap).to_numpy();expanded=a.loc[keep].iloc[np.repeat(np.arange(keep.sum()),ww[keep])]
original,_=c.support.regress(expanded,'time_s',['wind'],['athlete_champ_event','round_cell'])
weighted=np.linalg.pinv(X[keep].T@(ww[keep,None]*X[keep]),rcond=1e-11)@(X[keep].T@(ww[keep]*y[keep]))
check('bootstrap moment fit equals expanded-data original FE fit',abs(weighted[0]-original['b'])<1e-9)
# Independently verify the multi-membership race/athlete inclusion-exclusion identity.
a=held[held.supported].head(120);score=np.random.default_rng(61).normal(size=len(a));ath=a.athlete_id.to_numpy();r1=a.race_i.to_numpy();r2=a.race_j.to_numpy()
adj=(ath[:,None]==ath[None,:])|(r1[:,None]==r1[None,:])|(r1[:,None]==r2[None,:])|(r2[:,None]==r1[None,:])|(r2[:,None]==r2[None,:])
brute=float(np.sum(score[:,None]*score[None,:]*adj))
def meat(keys,s):
    g=pd.factorize(keys)[0];sums=np.bincount(g,weights=s);return float(sums@sums)
rp=np.array(['|'.join(sorted((x,y))) for x,y in zip(r1,r2)])
formula=meat(ath,score)+meat(np.r_[r1,r2],np.r_[score,score])-meat(rp,score)-meat(np.r_[np.char.add(np.char.add(ath.astype(str),'|'),r1.astype(str)),np.char.add(np.char.add(ath.astype(str),'|'),r2.astype(str))],np.r_[score,score])+meat(np.char.add(np.char.add(ath.astype(str),'|'),rp.astype(str)),score)
check('two-way race-incidence covariance counts every dependent pair once',abs(brute-formula)<1e-9)
replay=c.load('heldout-replay-rounds-a.csv');cand=c.load('source-candidate_membership.csv');losses=c.load('heldout-replay-losses-a.csv')
for row in replay.itertuples():
    a=cand[cand.cohort_id==row.cohort_id];old=set(a.loc[a.official_q,'mark_id']);new=set(a.assign(value=a.time_s-row.training_beta*a.wind).sort_values(['value','mark_id']).head(int(row.time_places)).mark_id)
    expected=set(losses.loc[losses.cohort_id==row.cohort_id,'outgoing_mark_id']);assert old-new==expected
check('every held-out qualifying loss independently reranked',True)
sim=c.load('rule-simulation-summary-a.csv');reference=c.load('source-rules-uncertainty-rollup.csv')
for row in sim[(sim.model=='in_sample_normal')&sim.scope.isin(['ALL','FINALS'])].itertuples():
    old=reference[(reference.model=='own_estimate_normal')&(reference.scope==row.scope)&(reference.rule==row.rule)].iloc[0];assert abs(row.mean-old.expected_unfair)<1e-10
check('original own-estimate simulation reproduced exactly',True)
resolution=c.load('excluded-resolutions-a.csv');excluded=c.load('excluded-rounds-a.csv')
check('all excluded cohorts present',len(excluded)==19 and excluded.time_places.sum()==72)
for row in excluded.itertuples():
    a=resolution[resolution.cohort_id==row.cohort_id];assert len(a)==row.total_resolutions
    for r in a.itertuples():
        before=set(r.baseline_ids.split(';'));after=set(r.adjusted_ids.split(';'));assert len(before)==len(after)==row.time_places and len(after-before)==r.changed
    wind=a[a.wind_attributable];assert wind.changed.min()==row.wind_change_low and wind.changed.max()==row.wind_change_high
check('all stored admissible resolution sets and extrema verified',True)
scale=c.load('continuous-scale-states-a.csv');summary=c.load('continuous-scale-summary-a.csv')
for row in summary.itertuples():
    a=scale[scale.scope==row.scope];assert a.changed_low.min()==row.continuous_final_changes_low and a.changed_high.max()==row.continuous_final_changes_high
check('continuous-scale extrema agree with complete state table',True)
check('all pooled bootstrap intervals use full resamples',met[met.fold=='POOLED'].bootstrap_replicates.eq(2000).all())
check('pooled two-way covariance not clipped',not met[met.fold=='POOLED'].negative_variance_clipped.astype(str).eq('True').any())
check('four-decimal interval fields agree with raw endpoints',all(f'{r.lo:.4f}'==f'{float(r.lo4):.4f}' and f'{r.hi:.4f}'==f'{float(r.hi4):.4f}' for r in met.itertuples()))
c.save('verification-a.csv',checks)
c.dump('verification-a.json',{'passed':True,'checks':len(checks),'source_pair_file_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'no_network':True,'no_input_writes':True,'no_athlete_name_columns':True,'note':'The report is generated only after these checks. Explicit mismatch conventions are assumptions, not inferred administrative facts.'})
print('PASS',len(checks),'checks. Source hashes, every pair/prediction, bootstrap fit, covariance identity, every qualifying loss, simulation reproduction and exhaustive stored resolutions verified.')
