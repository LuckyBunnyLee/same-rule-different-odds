import os
from pathlib import Path
"""Held-out qualifying replay and frozen-rule simulations; no athlete names or network."""
import importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('windheld_core',Path(__file__).with_name('core-a.py'));c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
import numpy as np,pandas as pd
from scipy.special import ndtr,ndtri
N=10000;PHYSICAL_SEED=20261127058;COEFFICIENT_SEED=20261128062
co=c.load('source-rounds.csv');co=co[co.verified_replay].copy();d=c.load('source-analysis_marks.csv');cand=c.load('source-candidate_membership.csv');cases=c.load('source-changed_place_pairs.csv');models=c.load('fold-models-a.csv');full=c.load('source-pairs-direct-estimates.csv').set_index('event')
champs=sorted(set(co.comp+co.year.astype(str)));original13=set(cases.loc[cases['round'].eq('SF'),'outgoing_mark_id'])
assert len(co)==86 and co.q_slots.sum()==245 and len(original13)==13
replay=[];losses=[]
for r in co.itertuples():
    a=cand[cand.cohort_id==r.cohort_id].copy();k=int(r.q_slots);old=set(a.loc[a.official_q,'mark_id']);champ=r.comp+str(r.year);fit=models[(models.held_out==champ)&(models.family==c.family(r.event))].iloc[0]
    result=c.replay_bounds(a,k,a.time_s.to_numpy()-fit.beta*a.wind.to_numpy(),old)
    published=c.replay_bounds(a,k,a.zero_wind_time_s.to_numpy(),old)
    replay.append(dict(cohort_id=r.cohort_id,championship=champ,event=r.event,sex=r.sex,round=r.round,time_places=k,published_changed=published['changed'],heldout_changed=result['changed'],heldout_low=result['low'],heldout_high=result['high'],heldout_boundary_tie=result['boundary_tie'],original13_still_displaced=len((old-result['point'])&original13),original13_certainly_displaced=len(result['certain_loss']&original13),original13_possibly_displaced=len(result['possible_loss']&original13),training_beta=fit.beta,training_se=fit.se))
    for mid in sorted(old-result['point']):losses.append(dict(cohort_id=r.cohort_id,championship=champ,event=r.event,round=r.round,outgoing_mark_id=mid,in_original13=mid in original13))
replay=c.save('heldout-replay-rounds-a.csv',replay);c.save('heldout-replay-losses-a.csv',losses)
roll=[]
for scope,events in c.SCOPES.items():
    for champ in champs+['TOTAL']:
        a=replay[replay.event.isin(events)&((replay.championship==champ) if champ!='TOTAL' else True)];sf=a[a['round']=='SF']
        roll.append(dict(scope=scope,championship=champ,rounds=len(a),time_places=int(a.time_places.sum()),published_changed=int(a.published_changed.sum()),heldout_changed=int(a.heldout_changed.sum()),heldout_low=int(a.heldout_low.sum()),heldout_high=int(a.heldout_high.sum()),final_time_places=int(sf.time_places.sum()),published_final_changed=int(sf.published_changed.sum()),heldout_final_changed=int(sf.heldout_changed.sum()),heldout_final_low=int(sf.heldout_low.sum()),heldout_final_high=int(sf.heldout_high.sum()),original13_still_displaced=int(sf.original13_still_displaced.sum()),boundary_ties=int(a.heldout_boundary_tie.sum())))
roll=c.save('heldout-replay-summary-a.csv',roll)
rr=roll[(roll.scope=='ALL')&(roll.championship=='TOTAL')].iloc[0];assert rr.published_changed==32 and rr.published_final_changed==13
RULES=['R0_current','R1_adjusted','R2_margin_10ms','R2_margin_20ms','R4_ceiling']
rng=np.random.default_rng(PHYSICAL_SEED);scale=rng.uniform(.5,1.5,N)
oldbeta={fam:rng.normal(float(full.loc[fam,'b']),float(full.loc[fam,'se']),N) for fam in c.FAMILIES}
coef_rng=np.random.default_rng(COEFFICIENT_SEED);joint={};independent={};correlation_rows=[];coefficient_rows=[]
influences=c.load('fold-coefficient-influences-a.csv')
for fam in c.FAMILIES:
    a=influences[influences.family==fam].pivot(index='athlete_id',columns='held_out',values='influence').reindex(columns=champs).to_numpy()
    cov=a.T@a;sd=np.sqrt(np.diag(cov));cor=cov/sd[:,None]/sd[None,:];val,vec=np.linalg.eigh(cor);root=vec@np.diag(np.sqrt(np.maximum(val,0)))@vec.T
    Z=coef_rng.normal(size=(N,len(champs)));Zjoint=Z@root.T
    fit=models[models.family==fam].set_index('held_out').loc[champs]
    bj=fit.beta.to_numpy()[None,:]+Zjoint*fit.se.to_numpy()[None,:];bi=fit.beta.to_numpy()[None,:]+Z*fit.se.to_numpy()[None,:]
    for j,champ in enumerate(champs):
        joint[(champ,fam)]=bj[:,j];independent[(champ,fam)]=bi[:,j]
        for draw,v in enumerate(bj[:,j],1):coefficient_rows.append(dict(draw=draw,championship=champ,family=fam,beta=v))
        for k,other in enumerate(champs):correlation_rows.append(dict(family=fam,championship=champ,other_championship=other,training_overlap_correlation=float(cor[j,k])))
c.save('simulation-coefficient-correlations-a.csv',correlation_rows);c.save('simulation-coefficient-draws-a.csv',coefficient_rows)
modelnames=['in_sample_normal','heldout_joint_normal','heldout_independent_normal']
scopes=['ALL','FINALS','STRAIGHT_ONLY','STRAIGHT_FINALS']+champs+[x+'_FINALS' for x in champs]
samples={model:{scope:np.zeros((N,len(RULES)),dtype=int) for scope in scopes} for model in modelnames}
selection_rows=[]
for row in co.itertuples():
    a=d[d.event.eq(row.event)&d.comp.eq(row.comp)&d.year.eq(row.year)&d.sex.eq(row.sex)&d['round'].eq(row.round)].sort_values('mark_id').reset_index(drop=True)
    k=int(row.q_slots);q=set(np.flatnonzero(a.qual.eq('Q')));indices=np.flatnonzero(~a.qual.eq('Q'));old=set(np.flatnonzero(a.qual.eq('q')));current=q|old;field=len(current);adjusted=a.zero_wind_time_s.to_numpy();pointorder=sorted(indices,key=lambda i:(adjusted[i],a.iloc[i].mark_id));oracle=set(pointorder[:k]);selections=[current,q|oracle]
    for margin in (.01,.02):
        selected=old.copy()
        while True:
            outsider=min(set(indices)-selected,key=lambda i:(adjusted[i],a.iloc[i].mark_id));slow=max(selected,key=lambda i:(adjusted[i],a.iloc[i].mark_id))
            if adjusted[slow]-adjusted[outsider]<=margin+1e-10:break
            selected.remove(slow);selected.add(outsider)
        selections.append(q|selected)
    selections.append(set(sorted(range(len(a)),key=lambda i:(adjusted[i],a.iloc[i].mark_id))[:field]))
    masks=[]
    for rule,S in zip(RULES,selections):
        assert len(S)==field
        if rule!='R4_ceiling':assert q<=S
        masks.append(np.array([i in S for i in range(len(a))]))
        selection_rows.append(dict(cohort_id=row.cohort_id,rule=rule,places_changed=len(current-S),unfair_if_published_true=len(oracle-S),changed_automatic_places=len(q-S),selected_mark_ids=';'.join(a.iloc[i].mark_id for i in sorted(S))))
    # Same physical random-number sequence as the repository's frozen original protocol.
    heats=sorted(a.race_id.unique());hi=pd.Categorical(a.race_id,categories=heats).codes
    U=rng.random((N,len(heats)));errors=.2*ndtri(ndtr(-.5)+U*(ndtr(0)-ndtr(-.5)));wind=a.wind.to_numpy()[None,:]+errors[:,hi];time=a.time_s.to_numpy()[None,:]-.01*rng.random((N,len(a)))
    champ=row.comp+str(row.year);fam=c.family(row.event)
    active=['ALL',champ]+(['FINALS',champ+'_FINALS'] if row.round=='SF' else [])+(['STRAIGHT_ONLY']+(['STRAIGHT_FINALS'] if row.round=='SF' else []) if row.event!='200m' else [])
    for model,beta in [('in_sample_normal',oldbeta[fam]),('heldout_joint_normal',joint[(champ,fam)]),('heldout_independent_normal',independent[(champ,fam)])]:
        truth=time-beta[:,None]*wind;trueq=indices[np.argsort(truth[:,indices],axis=1,kind='stable')[:,:k]]
        for j,mask in enumerate(masks):
            unfair=np.sum(~mask[trueq],axis=1)
            for scope in active:samples[model][scope][:,j]+=unfair
    print('Simulated',row.cohort_id,flush=True)
c.save('rule-selections-a.csv',selection_rows)
statistics=[];draw_rows=[]
source=c.load('source-rules-uncertainty-rollup.csv')
for model in modelnames:
    for scope,arr in samples[model].items():
        for j,rule in enumerate(RULES):
            values=arr[:,j];lo,hi=np.quantile(values,[.05,.95]);statistics.append(dict(model=model,scope=scope,rule=rule,mean=float(values.mean()),p05=float(lo),p95=float(hi),p05_4=f'{lo:.4f}',p95_4=f'{hi:.4f}',mc_se=float(values.std(ddof=1)/np.sqrt(N)),draws=N))
            if model=='in_sample_normal' and scope in ('ALL','FINALS'):
                old=source[(source.model=='own_estimate_normal')&(source.scope==scope)&(source.rule==rule)].iloc[0];assert abs(values.mean()-old.expected_unfair)<1e-10,(scope,rule,values.mean(),old.expected_unfair)
        if scope in ('ALL','FINALS','STRAIGHT_ONLY','STRAIGHT_FINALS'):
            for i in range(N):draw_rows.append(dict(model=model,scope=scope,draw=i+1,**dict(zip(RULES,map(int,arr[i])))))
stats=c.save('rule-simulation-summary-a.csv',statistics);c.save('rule-simulation-draw-totals-a.csv',draw_rows)
orders=[]
for model in modelnames:
    for scope in ('ALL','FINALS','STRAIGHT_ONLY','STRAIGHT_FINALS'):
        a=stats[(stats.model==model)&(stats.scope==scope)].sort_values('mean');orders.append(dict(model=model,scope=scope,ascending_rule_order=';'.join(a.rule)))
c.save('rule-order-a.csv',orders)
c.dump('part2-method-a.json',{'simulation_draws':N,'physical_seed':PHYSICAL_SEED,'coefficient_seed':COEFFICIENT_SEED,'original_own_estimate_simulation_reproduced_exactly':True,'primary_model':'heldout_joint_normal','heldout_coefficients':'Per held-out championship and event family, normal with training-only coefficient and athlete-cluster SE. Correlation across held-out coefficients comes from shared-athlete score influences in overlapping training sets; different families independent. Same family/championship coefficient shared across its rounds. Signs untruncated.','sensitivity_model':'heldout_independent_normal: same per-championship marginals, independent across championships.','physical_protocol':'Same original random sequence: wind error common to a heat, truncated N(0,0.2^2) on [-0.1,0]; latent time uniform within preceding hundredth.','rule_selections':'All four implementable rule selections remain fixed to the published equation. Only the simulated truth distribution changes, exactly the requested Table 4 column. Ceiling changes automatic qualifiers and is not an implementable protected-Q rule.','uncertainty':'p05/p95 are simulated truth-distribution quantiles, not confidence intervals for the means. Monte Carlo SE is also reported.','replay':'Fixed original 86 retained rounds; protection of Q and fixed recorded time-place counts. Own replay uses held-out linear family correction t-beta*wind.','original13_interpretation':'Number of the originally displaced final qualifiers still displaced under held-out coefficients; not an assertion about subsequent final performance.'})
c.write('PROGRESS-b.md','# Parts 1 and 2 complete\n\nThe qualifying replay uses coefficients estimated without each evaluated championship. The rule simulation changes only the truth distribution, retaining the original rule selections, physical-error model and field sizes. The original own-estimate simulation means reproduce exactly. The primary new simulation accounts for covariance across overlapping training fits; an independent-fold sensitivity is also saved.\n\n| Part | Files |\n|---|---|\n| Pair validation | part1-metrics-a.csv; fold-models-a.csv; heldout-pairs-a.csv |\n| Qualifying replay | heldout-replay-rounds-a.csv; heldout-replay-summary-a.csv |\n| Rule simulation | rule-simulation-summary-a.csv; rule-simulation-draw-totals-a.csv; rule-order-a.csv |\n| Methods | part1-method-a.json; part2-method-a.json |\n\nNext: enumerate every excluded-round resolution, continuous scale sensitivity and straight-only results, then verify and write the result. PROGRESS.md remains unchanged. No network, deletions or athlete names.\n')
print(roll[(roll.scope.isin(['ALL','STRAIGHT_ONLY']))&(roll.championship=='TOTAL')].to_string(index=False),flush=True)
print(stats[(stats.scope=='ALL')].to_string(index=False),flush=True)
