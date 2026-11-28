import os
from pathlib import Path
"""Enumerate excluded-round resolutions and the continuous published-effect scale. Offline, no names."""
import importlib.util,itertools
from pathlib import Path
from fractions import Fraction as F
spec=importlib.util.spec_from_file_location('windheld_core',Path(__file__).with_name('core-a.py'));c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
import numpy as np,pandas as pd
co=c.load('source-rounds.csv');marks=c.load('eligible-starts-a.csv');excluded=co[~co.verified_replay].copy();assert len(excluded)==19 and co.missing_wind_finishers.sum()==0
def all_sets(a,k,values):
    point,strict,tied,slots=c.replay_sets(a,k,np.asarray(values,float))
    return [strict|set(choice) for choice in itertools.combinations(sorted(tied),slots)]
def field(r):
    return marks[marks.event.eq(r.event)&marks.comp.eq(r.comp)&marks.year.eq(r.year)&marks.sex.eq(r.sex)&marks['round'].eq(r.round)&(~marks.qual.eq('Q'))].copy()
resolutions=[];summary=[];diagnostic=[]
for r in excluded.itertuples():
    a=field(r);k=int(r.q_slots);old=set(a.loc[a.qual.eq('q'),'mark_id']);assert len(old)==k
    raw=all_sets(a,k,a.time_s);values=a.time_s.to_numpy()+np.array([c.support.corr(e,t,w) for e,t,w in zip(a.event,a.time_s,a.wind)]);adjusted=all_sets(a,k,values)
    rows=[]
    def add(policy,before,after,wind_attributable):
        row=dict(cohort_id=r.cohort_id,event=r.event,comp=r.comp,year=r.year,sex=r.sex,round=r.round,time_places=k,policy=policy,wind_attributable=wind_attributable,baseline_ids=';'.join(sorted(before)),adjusted_ids=';'.join(sorted(after)),changed=len(after-before),displaced_recorded=len(old-after),baseline_record_mismatch=len(before-old))
        rows.append(row);resolutions.append(row)
    for before in raw:
        for after in adjusted:add('all_raw_boundary_tie_resolutions',before,after,True)
    compatible=any(old==before for before in raw)
    protected=set()
    if not compatible:
        for after in adjusted:add('recorded_list_comparison_includes_preexisting_mismatch',old,after,False)
        possible=set.union(*raw);protected=old-possible
        assert protected,'An incompatible recorded list must have an out-of-raw-cut qualifier'
        rest=a[~a.mark_id.isin(protected)].copy();remaining=k-len(protected)
        assert remaining>0
        raw_rest=all_sets(rest,remaining,rest.time_s);assert any(old-protected==x for x in raw_rest)
        corrected=rest.time_s.to_numpy()+np.array([c.support.corr(e,t,w) for e,t,w in zip(rest.event,rest.time_s,rest.wind)])
        for before in raw_rest:
            for after in all_sets(rest,remaining,corrected):add('recorded_exception_protected_remaining_time_places_reranked',before|protected,after|protected,True)
        ranks=a.sort_values(['time_s','mark_id']).reset_index(drop=True)
        for i,z in ranks.iterrows():
            if z.mark_id in protected:diagnostic.append(dict(cohort_id=r.cohort_id,mark_id=z.mark_id,raw_rank=i+1,time_s=z.time_s,time_places=k,interpretation='Recorded q outside every raw-cutoff resolution; underlying administrative reason not established from supplied inputs'))
    wind=[x['changed'] for x in rows if x['wind_attributable']];recorded=[x['displaced_recorded'] for x in rows]
    summary.append(dict(cohort_id=r.cohort_id,event=r.event,comp=r.comp,year=r.year,sex=r.sex,round=r.round,time_places=k,reason=r.exclusion_reasons,raw_tie_resolutions=len(raw),adjusted_tie_resolutions=len(adjusted),total_resolutions=len(rows),recorded_list_compatible_with_raw_ties=compatible,protected_exception_places=len(protected),wind_change_low=min(wind),wind_change_high=max(wind),recorded_displacement_low=min(recorded),recorded_displacement_high=max(recorded)))
    print('Enumerated',r.cohort_id,len(rows),'resolutions',flush=True)
ex=c.save('excluded-rounds-a.csv',summary);c.save('excluded-resolutions-a.csv',resolutions);c.save('unresolved-recorded-exception-a.csv',diagnostic)
all_summary=[]
for scope,events in c.SCOPES.items():
    for final in (False,True):
        a=co[co.event.isin(events)&(co['round'].eq('SF') if final else True)];known=a[a.verified_replay];unc=ex[ex.event.isin(events)&(ex['round'].eq('SF') if final else True)]
        fixed=int(known.changed_places.sum());all_summary.append(dict(scope=scope,finals_only=final,rounds=len(a),reproduced_rounds=len(known),excluded_rounds=len(unc),time_places=int(a.q_slots.sum()),reproduced_time_places=int(known.q_slots.sum()),published_changes_in_reproduced=fixed,excluded_time_places=int(unc.time_places.sum()),wind_changed_low=fixed+int(unc.wind_change_low.sum()),wind_changed_high=fixed+int(unc.wind_change_high.sum()),recorded_displacement_low=fixed+int(unc.recorded_displacement_low.sum()),recorded_displacement_high=fixed+int(unc.recorded_displacement_high.sum())))
all_summary=c.save('all-round-bounds-a.csv',all_summary)
# Exact-rational continuous effect-scale envelope on the same verified final fields.
def corr_fraction(event,t,w):
    return (-F('.0449')+F('.009459')*t)*w-F('.0042')*w*w if event=='100m' else F('.09' if event=='200m' else '.093')*w-F('.01')*w*w
groups=[];breaks={F('.5'),F('1.5')}
for r in co[co.verified_replay&co['round'].eq('SF')].itertuples():
    a=field(r);records=[]
    for z in a.itertuples():
        t=F(str(z.time_s));w=F(str(z.wind));records.append(dict(mark_id=z.mark_id,t=t,C=corr_fraction(r.event,t,w)))
    old=set(a.loc[a.qual.eq('q'),'mark_id']);k=int(r.q_slots)
    for x,y in itertools.combinations(records,2):
        if x['C']==y['C']:continue
        crossing=(y['t']-x['t'])/(x['C']-y['C'])
        if F('.5')<=crossing<=F('1.5'):breaks.add(crossing)
    groups.append((r.event,r.cohort_id,k,old,records))
breaks=sorted(breaks);scales=[(x,'boundary') for x in breaks]+[((x+y)/2,'open_interval') for x,y in zip(breaks[:-1],breaks[1:])]
for x in [F('.5'),F('.75'),F('1'),F('1.25'),F('1.5')]:scales.append((x,'printed_grid'))
scale_rows=[]
for scale,kind in scales:
    for scope,events in [('ALL',c.EVENTS),('STRAIGHT_ONLY',['100m','100mH','110mH'])]:
        low=high=point=seats=rounds=0
        for ev,cohort,k,old,records in groups:
            if ev not in events:continue
            ordered=sorted(records,key=lambda r:(r['t']+scale*r['C'],r['mark_id']));threshold=ordered[k-1]['t']+scale*ordered[k-1]['C']
            strict={r['mark_id'] for r in records if r['t']+scale*r['C']<threshold};tied={r['mark_id'] for r in records if r['t']+scale*r['C']==threshold};remaining=k-len(strict)
            low+=len(strict-old)+max(0,remaining-len(tied&old));high+=len(strict-old)+min(remaining,len(tied-old));point+=len({r['mark_id'] for r in ordered[:k]}-old);seats+=k;rounds+=1
        scale_rows.append(dict(scope=scope,scale=float(scale),scale_numerator=scale.numerator,scale_denominator=scale.denominator,location=kind,rounds=rounds,final_time_places=seats,changed_point=point,changed_low=low,changed_high=high))
scales_out=c.save('continuous-scale-states-a.csv',scale_rows);scale_summary=[]
for scope in ('ALL','STRAIGHT_ONLY'):
    a=scales_out[scales_out.scope==scope];scale_summary.append(dict(scope=scope,scale_low=.5,scale_high=1.5,continuous_final_changes_low=int(a.changed_low.min()),continuous_final_changes_high=int(a.changed_high.max()),final_time_places=int(a.final_time_places.iloc[0]),states_evaluated=len(a),breakpoints=len(breaks)))
c.save('continuous-scale-summary-a.csv',scale_summary)
original=c.load('source-variants-sensitivity.csv')
for label,scale in [('published_half',.5),('published_0.75',.75),('published',1.),('published_1.25',1.25),('published_1.5',1.5)]:
    a=scales_out[(scales_out.scope=='ALL')&(scales_out.location=='printed_grid')&(scales_out.scale==scale)].iloc[0];b=original[original.variant==label].iloc[0];assert a.changed_point==b.final_places_changed
straight=c.load('heldout-replay-summary-a.csv');straight=straight[(straight.scope=='STRAIGHT_ONLY')&(straight.championship=='TOTAL')].iloc[0];assert straight.published_changed==23 and straight.time_places==162 and straight.published_final_changed==10 and straight.final_time_places==56
c.dump('part3-method-a.json',{'excluded_rounds':len(ex),'all_rounds':len(co),'all_time_places':int(co.q_slots.sum()),'missing_wind_finishers':int(co.missing_wind_finishers.sum()),'tie_resolution':'Enumerate every subset at the printed raw cut-off and every subset at an adjusted tie. Automatic Q and cohort seat counts fixed. No lower-ranked arbitrary runner can replace a strict faster runner.','mismatch_resolution':'For the sole recorded q outside every raw-tie resolution: enumerate ordinary raw ranking with the recorded number of time places, and the alternative that protects the out-of-raw-cut recorded exception and reranks the remaining time places. Underlying administrative cause is not established; no external data fetched.','two_envelopes':'Wind-change envelope compares each admissible raw baseline with its adjusted selection. Recorded-displacement envelope also compares the adjusted set directly with recorded q, and may include preexisting mismatch rather than a wind effect. Report both; do not label the latter entirely wind-caused.','continuous_scale':'Exact rational affine time functions t+scale*C at every pairwise crossing in [0.5,1.5], every open interval midpoint and the five printed grid values. Both tie endpoints included as selection bounds.','not_inferred':'No actual extra-thousandth timing, appeal, administrative rationale or athlete identity is inferred from the input.'})
c.write('PROGRESS-c.md','# All three parts complete; final verification next\n\nThe excluded-round audit lists every excluded cohort, seat count, reason and admissible raw/adjusted tie resolution. One untied recorded-list exception is reported separately; both ordinary raw ranking and protected-exception treatments are enumerated. Wind-attributable changes and displacement from the recorded list have separate envelopes. The continuous effect-scale range uses exact rational crossings and interval states, and reproduces every printed grid total.\n\n| Part | Main files |\n|---|---|\n| Held-out pairs | part1-metrics-a.csv; fold-models-a.csv; heldout-pairs-a.csv |\n| Held-out replay/simulation | heldout-replay-summary-a.csv; rule-simulation-summary-a.csv |\n| Exclusions | excluded-rounds-a.csv; excluded-resolutions-a.csv; unresolved-recorded-exception-a.csv |\n| All-round envelopes | all-round-bounds-a.csv |\n| Continuous scale | continuous-scale-states-a.csv; continuous-scale-summary-a.csv |\n| Methods | part1-method-a.json; part2-method-a.json; part3-method-a.json |\n\nStraight-only totals reproduce the Appendix and are present in the held-out and simulation files. Next: independent checks and the file/row-cited final result. Earlier progress versions retained. No network, deletes, overwrites or athlete names.\n')
print(ex.to_string(index=False),flush=True);print(all_summary[all_summary.scope.isin(['ALL','STRAIGHT_ONLY'])].to_string(index=False),flush=True);print(scale_summary,flush=True)
