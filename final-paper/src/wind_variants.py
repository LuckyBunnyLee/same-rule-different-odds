"""Fixed-cohort sensitivity, retaining bounds when a variant creates a boundary tie."""
from wind_support import *
OUT=ROOT/'variants';OUT.mkdir(exist_ok=False)
co=read(COHORTS/'rounds.csv');co=co[co.verified_replay];cand=read(COHORTS/'candidate_membership.csv');cases=read(COHORTS/'changed_place_pairs.csv');original13=set(cases.loc[cases['round'].eq('SF'),'outgoing_mark_id']);assert len(co)==86 and co.q_slots.sum()==245 and len(original13)==13
own=read(ROOT/'pairs/direct-estimates.csv');betas=dict(zip(own.event,own.b));summ=[];details=[];ties=[];guaranteed_sets=[]
variants=[('published_half',.5),('published_0.75',.75),('published',1.),('published_1.25',1.25),('published_1.5',1.5),('own_estimate',None)]
for label,scale in variants:
 total=final=low=high=flow=fhigh=0;certain_out=set();possible_out=set();point_out=set();ntie=0
 for r in co.itertuples():
  a=cand[cand.cohort_id.eq(r.cohort_id)].copy();k=int(r.q_slots);old=set(a.loc[a.official_q,'mark_id'])
  if scale is None:
   family='hurdles' if r.event in ['100mH','110mH'] else r.event;a['adjusted_s']=a.time_s-betas[family]*a.wind
  else:a['adjusted_s']=a.time_s+scale*(a.zero_wind_time_s-a.time_s)
  a=a.sort_values(['adjusted_s','mark_id']);new=set(a.head(k).mark_id);threshold=a.iloc[k-1].adjusted_s;strict=set(a.loc[a.adjusted_s.lt(threshold-1e-9),'mark_id']);tied=set(a.loc[(a.adjusted_s-threshold).abs().le(1e-9),'mark_id']);slots=k-len(strict)
  lo=len(strict-old)+max(0,slots-len(tied&old));hi=len(strict-old)+min(slots,len(tied-old));n=len(new-old);assert lo<=n<=hi
  definite_loss=old-(strict|tied);potential_loss=old-strict
  if slots==len(tied):definite_loss=potential_loss=old-(strict|tied)
  tie=slots<len(tied);ntie+=tie
  if tie:
   for mid in sorted(tied):ties.append(dict(variant=label,cohort_id=r.cohort_id,event=r.event,round=r.round,mark_id=mid,was_official_q=mid in old,boundary_adjusted_s=threshold,tied_candidates=len(tied),available_slots=slots))
  total+=n;low+=lo;high+=hi
  if r.round=='SF':
   final+=n;flow+=lo;fhigh+=hi;certain_out|=definite_loss;possible_out|=potential_loss;point_out|=old-new
  for mid in sorted(old-new):details.append(dict(variant=label,cohort_id=r.cohort_id,event=r.event,comp=r.comp,year=r.year,sex=r.sex,round=r.round,outgoing_mark_id=mid,in_original_13=mid in original13,boundary_tie=tie))
 guaranteed_sets.append((label,scale,certain_out&original13))
 summ.append(dict(variant=label,scale=scale,places_changed=total,places_changed_min=low,places_changed_max=high,final_places_changed=final,final_places_changed_min=flow,final_places_changed_max=fhigh,original_13_still_displaced=len(point_out&original13),original_13_certainly_displaced=len(certain_out&original13),original_13_possibly_displaced=len(possible_out&original13),new_boundary_ties=ntie))
baseline=next(r for r in summ if r['variant']=='published');assert baseline['places_changed']==32 and baseline['final_places_changed']==13
intersection=set.intersection(*[s for _,scale,s in guaranteed_sets if scale is not None]);allintersection=set.intersection(*[s for _,_,s in guaranteed_sets]);globalmin=min(r['final_places_changed_min'] for r in summ);globalmax=max(r['final_places_changed_max'] for r in summ)
save(OUT/'sensitivity.csv',summ);save(OUT/'losses-by-variant.csv',details);save(OUT/'new-cutoff-ties.csv',ties);save(ROOT/'sensitivity.csv',summ)
js(OUT/'intersection.json',dict(half_to_one_and_half_common_original_13=len(intersection),common_outgoing_mark_ids=sorted(intersection),all_variants_including_own_common=len(allintersection),all_variants_common_ids=sorted(allintersection),final_places_min=globalmin,final_places_max=globalmax,all_final_counts_unchanged_by_new_boundary_ties=all(r['final_places_changed_min']==r['final_places_changed_max'] for r in summ)))
