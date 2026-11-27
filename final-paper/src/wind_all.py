"""All-event wind replay with exact rational certificates."""
from pathlib import Path
import os,sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT
OUTPUT=Path(os.environ['REPRO_OUTPUT_DIR'])
sys.dont_write_bytecode=True
import json,hashlib,itertools,runpy,contextlib,time
from fractions import Fraction as F
import numpy as np
import pandas as pd
OUT=OUTPUT/'wind_all'
EVENTS=['100m','200m','100mH','110mH'];KEY=['event','comp','year','sex','round'];HASHES={}
def read(rel):
 p=BASE/rel;HASHES[rel]=hashlib.sha256(p.read_bytes()).hexdigest();return pd.read_csv(p,keep_default_na=False)
def save(name,rows,columns=None):
 d=rows if isinstance(rows,pd.DataFrame) else pd.DataFrame(rows,columns=columns)
 with (OUT/(name+'.csv')).open('x',encoding='utf-8',newline='') as f:d.to_csv(f,index=False,float_format='%.12g')
def js(name,obj):
 with (OUT/(name+'.json')).open('x',encoding='utf-8') as f:json.dump(obj,f,indent=2,default=lambda x:x.item() if hasattr(x,'item') else str(x));f.write('\n')
def correction(event,t,w):
 if event=='100m':return (-.0449+.009459*t)*w-.0042*w*w
 return (.090 if event=='200m' else .093)*w-.010*w*w
def exact(event,t,w):
 a=(-F('.0449')+F('.009459')*t) if event=='100m' else F('.090' if event=='200m' else '.093')
 b=F('.0042' if event=='100m' else '.010')
 return t+a*w-b*w*w
def bounds(event,t,w):
 t=F(str(t));w=F(str(w));loww=w-F('.10');highw=w;values=[]
 for tt in [t-F('.01'),t]:
  a=(-F('.0449')+F('.009459')*tt) if event=='100m' else F('.090' if event=='200m' else '.093')
  b=F('.0042' if event=='100m' else '.010');vertex=a/(2*b)
  ws=[loww,highw]+([vertex] if loww<=vertex<=highw else [])
  values.extend(exact(event,tt,ww) for ww in ws)
 return min(values),max(values)
def main():
 OUT.mkdir(exist_ok=False)
 started=time.monotonic()
 marks=read('data/wind/marks.csv');meta=read('data/wind/race_metadata.csv');rules=read('data/lanes/official_rules.csv')
 reference=OUTPUT/'wind'
 original=json.loads((reference/'summary-b.json').read_text());print('Unchanged 100 m source replay complete:',original['verified_q_cohorts'],'rounds,',original['new_qualifiers'],'changes.',flush=True)
 sanity=[]
 for ev,t in [('100m',10.),('200m',20.),('100mH',13.),('110mH',13.)]:
  c=correction(ev,t,.3);assert c>0;sanity.append(dict(check='tailwind sign',event=ev,time_s=t,wind_mps=.3,still_air_s=t+c,expected='slower',passed=True))
 for t,w,expect in [(10.02,-.3,10.005),(10.01,.3,10.025)]:
  value=t+correction('100m',t,w);assert round(value,3)==expect;sanity.append(dict(check='brief example',event='100m',time_s=t,wind_mps=w,still_air_s=value,expected=expect,passed=True))
 save('formula_checks',sanity)
 d=marks.merge(meta[['race_id','wind','pdf_wind']],on='race_id',suffixes=('_mark','_race'),validate='many_to_one')
 assert len(d)==len(marks)
 for col in ['wind_mark','wind_race','pdf_wind']:d[col]=pd.to_numeric(d[col],errors='coerce')
 assert ((d[['wind_mark','wind_race','pdf_wind']].max(axis=1)-d[['wind_mark','wind_race','pdf_wind']].min(axis=1)).fillna(0)<1e-8).all()
 d['wind']=d.wind_mark.combine_first(d.wind_race).combine_first(d.pdf_wind);d['time_s']=pd.to_numeric(d.result,errors='coerce')
 eligible=d[d.event.isin(EVENTS)&d.status.eq('OK')&d.time_s.notna()].copy()
 assert not eligible.duplicated(['race_id','lane']).any()
 d=eligible[eligible.wind.notna()].copy();d['zero_wind_time_s']=[t+correction(e,t,w) for e,t,w in zip(d.event,d.time_s,d.wind)]
 assert d.groupby('race_id').wind.nunique().max()==1
 fields=['mark_id','athlete_id','race_id','comp','year','event','sex','round','heat','place','lane','qual','time_s','wind','zero_wind_time_s']
 save('analysis_marks',d[fields]);cohorts=[];heatpairs=[];seats=[];changes=[];caserows=[];candidates_out=[];membership_bounds=[];certpairs=[]
 for key,allgroup in eligible.groupby(KEY,sort=True):
  k=int(allgroup.qual.eq('q').sum())
  if not k:continue
  context=dict(zip(KEY,key));context['cohort_id']='-'.join(map(str,key));ev=context['event'];g=allgroup[allgroup.wind.notna()].copy()
  g['zero_wind_time_s']=[t+correction(ev,t,w) for t,w in zip(g.time_s,g.wind)]
  raw_candidates=g[~g.qual.eq('Q')].copy();raw=raw_candidates.sort_values(['time_s','mark_id']);new=raw_candidates.sort_values(['zero_wind_time_s','mark_id'])
  old_ids=set(allgroup.loc[allgroup.qual.eq('q'),'mark_id']);raw_ids=set(raw.head(k).mark_id);new_ids=set(new.head(k).mark_id)
  rawtie=len(raw)>k and abs(raw.iloc[k-1].time_s-raw.iloc[k].time_s)<1e-9
  newtie=len(new)>k and abs(new.iloc[k-1].zero_wind_time_s-new.iloc[k].zero_wind_time_s)<1e-9
  reconstruct=raw_ids==old_ids;missing_wind=int(allgroup.wind.isna().sum());reasons=[]
  if missing_wind:reasons.append('missing_wind')
  if not reconstruct:reasons.append('raw_list_mismatch')
  if rawtie:reasons.append('raw_cutoff_tie')
  if newtie:reasons.append('adjusted_cutoff_tie')
  verified=not reasons
  heats=g.groupby('race_id',as_index=False).agg(wind=('wind','first'),heat=('heat','first'));ref=float(g.time_s.median())
  localpairs=[]
  for (_,a),(_,b) in itertools.combinations(heats.iterrows(),2):
   p=dict(**context,race_a=a.race_id,heat_a=a.heat,wind_a=a.wind,race_b=b.race_id,heat_b=b.heat,wind_b=b.wind,wind_difference_mps=abs(a.wind-b.wind),reference_time_s=ref,worth_s=abs(correction(ev,ref,a.wind)-correction(ev,ref,b.wind)),verified_replay=verified)
   localpairs.append(p);heatpairs.append(p)
  boundary_margin=(raw.iloc[k].time_s-raw.iloc[k-1].time_s) if len(raw)>k else np.nan
  windrange=(max(correction(ev,ref,w) for w in heats.wind)-min(correction(ev,ref,w) for w in heats.wind)) if len(heats) else np.nan
  row=dict(**context,heats=len(heats),finishers=len(allgroup),q_slots=k,automatic_Q_slots=int(allgroup.qual.eq('Q').sum()),verified_replay=verified,raw_reconstructs_q=reconstruct,raw_boundary_tie=rawtie,adjusted_boundary_tie=newtie,missing_wind_finishers=missing_wind,exclusion_reasons=';'.join(reasons),reference_time_s=ref,raw_boundary_margin_s=boundary_margin,heat_correction_range_s=windrange,heat_range_exceeds_cutoff_margin=bool(windrange>boundary_margin+1e-10),changed_places=len(new_ids-old_ids) if verified else 0,final_time_places=k if context['round']=='SF' and verified else 0)
  if verified:
   assert len(raw_ids)==len(new_ids)==k and raw_ids==old_ids
   nonq=raw_candidates[~raw_candidates.mark_id.isin(old_ids)].sort_values(['time_s','mark_id'])
   for winner in raw_candidates[raw_candidates.mark_id.isin(old_ids)].itertuples():
    different=nonq[nonq.race_id.ne(winner.race_id)];assert len(different)>0
    opponent=different.iloc[0];margin=opponent.time_s-winner.time_s;worth=abs(correction(ev,winner.time_s,winner.wind)-correction(ev,winner.time_s,opponent.wind))
    seats.append(dict(**context,qualifier_mark_id=winner.mark_id,qualifier_heat=winner.heat,qualifier_time_s=winner.time_s,qualifier_wind_mps=winner.wind,opponent_mark_id=opponent.mark_id,opponent_heat=opponent.heat,opponent_time_s=opponent.time_s,opponent_wind_mps=opponent.wind,raw_margin_s=margin,wind_difference_worth_s=worth,wind_worth_exceeds_margin=bool(margin<worth-1e-10),qualifier_loses=winner.mark_id not in new_ids))
   records=list(raw_candidates.itertuples());limits={r.mark_id:bounds(ev,r.time_s,r.wind) for r in records};guaranteed_in={};guaranteed_out={}
   for r in records:
    lo,hi=limits[r.mark_id];worst_rank=1+sum(limits[o.mark_id][0]<=hi for o in records if o.mark_id!=r.mark_id);best_rank=1+sum(limits[o.mark_id][1]<lo for o in records if o.mark_id!=r.mark_id)
    guaranteed_in[r.mark_id]=worst_rank<=k;guaranteed_out[r.mark_id]=best_rank>k
    membership_bounds.append(dict(**context,mark_id=r.mark_id,printed_time_s=r.time_s,wind_mps=r.wind,lower_still_air_s=float(lo),upper_still_air_s=float(hi),best_rank_bound=best_rank,worst_rank_bound=worst_rank,guaranteed_selected=worst_rank<=k,guaranteed_not_selected=best_rank>k,official_q=r.mark_id in old_ids,adjusted_q=r.mark_id in new_ids))
    candidates_out.append(dict(**context,**{f:getattr(r,f) for f in fields if f not in context},official_q=r.mark_id in old_ids,adjusted_q=r.mark_id in new_ids))
   incoming=new[new.mark_id.isin(new_ids-old_ids)];outgoing=new[new.mark_id.isin(old_ids-new_ids)];assert len(incoming)==len(outgoing)
   for direction,z in [('gains_q',incoming),('loses_q',outgoing)]:
    for r in z.itertuples():changes.append(dict(**context,change=direction,**{f:getattr(r,f) for f in fields if f not in context},guaranteed_selected=guaranteed_in[r.mark_id],guaranteed_not_selected=guaranteed_out[r.mark_id]))
   for (_,a),(_,b) in zip(incoming.iterrows(),outgoing.iterrows()):
    gap=b.zero_wind_time_s-a.zero_wind_time_s;assert gap>0
    min_gap=limits[b.mark_id][0]-limits[a.mark_id][1]
    caserows.append(dict(**context,incoming_mark_id=a.mark_id,incoming_heat=a.heat,incoming_place=a.place,incoming_lane=a.lane,incoming_time_s=a.time_s,incoming_wind_mps=a.wind,incoming_still_air_s=a.zero_wind_time_s,outgoing_mark_id=b.mark_id,outgoing_heat=b.heat,outgoing_place=b.place,outgoing_lane=b.lane,outgoing_time_s=b.time_s,outgoing_wind_mps=b.wind,outgoing_still_air_s=b.zero_wind_time_s,adjusted_gap_ms=1000*gap,pair_gap_lower_bound_ms=float(min_gap*1000),incoming_guaranteed=guaranteed_in[a.mark_id],outgoing_guaranteed=guaranteed_out[b.mark_id],pair_inversion_certain=min_gap>0,pair_memberships_certain=guaranteed_in[a.mark_id] and guaranteed_out[b.mark_id]))
   cg=sum(guaranteed_in[r.mark_id] for r in incoming.itertuples());cl=sum(guaranteed_out[r.mark_id] for r in outgoing.itertuples())
   row.update(certain_incoming=int(cg),certain_outgoing=int(cl),certain_changed_places_lower_bound=int(max(cg,cl)),certain_fixed_pair_changes=sum(guaranteed_in[a.mark_id] and guaranteed_out[b.mark_id] for (_,a),(_,b) in zip(incoming.iterrows(),outgoing.iterrows())))
   # Independently recount the floating selection using exact rational arithmetic.
   exact_ids={r.mark_id for r in sorted(records,key=lambda r:(exact(ev,F(str(r.time_s)),F(str(r.wind))),r.mark_id))[:k]};assert exact_ids==new_ids
  else:row.update(certain_incoming=0,certain_outgoing=0,certain_changed_places_lower_bound=0,certain_fixed_pair_changes=0)
  cohorts.append(row)
 cohorts=pd.DataFrame(cohorts);heatpairs=pd.DataFrame(heatpairs);seats=pd.DataFrame(seats);changes=pd.DataFrame(changes);cases=pd.DataFrame(caserows)
 save('rounds',cohorts);save('heat_pairs',heatpairs);save('time_place_exposure',seats);save('qualifier_changes',changes);save('changed_place_pairs',cases);save('candidate_membership',candidates_out);save('rounding_membership_bounds',membership_bounds)
 # Denominator reconciliation against next-round entries, using source round order.
 reconciliations=[]
 for co in cohorts[cohorts.verified_replay].itertuples():
  rounds=['PR','R1','RP','R2','SF','F'];meet=marks[marks.event.eq(co.event)&marks.comp.eq(co.comp)&marks.year.eq(co.year)&marks.sex.eq(co.sex)];present=set(meet['round'])
  if co.round=='SF':next_round='F'
  elif co.round=='PR':next_round='R1'
  elif co.round=='RP':next_round='SF'
  else:next_round='R2' if 'R2' in present else 'SF'
  observed=int(meet['round'].eq(next_round).sum())
  parallel=int((meet['round'].eq('R1')&meet.qual.isin(['Q','q'])).sum()) if co.round=='RP' else 0
  reconciliations.append(dict(cohort_id=co.cohort_id,event=co.event,comp=co.comp,year=co.year,sex=co.sex,round=co.round,next_round=next_round,automatic_places=co.automatic_Q_slots,time_places=co.q_slots,expected_field=co.automatic_Q_slots+co.q_slots,parallel_direct_places=parallel,expected_combined_field=co.automatic_Q_slots+co.q_slots+parallel,observed_next_round_rows=observed,field_reconciles=observed==co.automatic_Q_slots+co.q_slots+parallel))
 save('field_reconciliation',reconciliations)
 summaries=[];windstats=[];exclusions=[]
 for label in EVENTS+['ALL','STRAIGHT_ONLY']:
  evs=EVENTS if label=='ALL' else ['100m','100mH','110mH'] if label=='STRAIGHT_ONLY' else [label]
  co=cohorts[cohorts.event.isin(evs)];verified=co[co.verified_replay];st=seats[seats.event.isin(evs)];ca=cases[cases.event.isin(evs)];sf=st[st['round'].eq('SF')];final=ca[ca['round'].eq('SF')]
  summaries.append(dict(event=label,rounds_found=len(co),rounds_reproduced=len(verified),rounds_excluded=len(co)-len(verified),q_places_found=int(co.q_slots.sum()),time_places=len(st),wind_exposed_places=int(st.wind_worth_exceeds_margin.sum()),changed_places=len(ca),certain_changed_places_lower_bound=int(verified.certain_changed_places_lower_bound.sum()),certain_incoming=int(verified.certain_incoming.sum()),certain_outgoing=int(verified.certain_outgoing.sum()),certain_fixed_pair_changes=int(verified.certain_fixed_pair_changes.sum()),final_time_places=len(sf),final_wind_exposed_places=int(sf.wind_worth_exceeds_margin.sum()),changed_final_places=len(final),wch_final_time_places=int((sf.comp=='WCH').sum()),og_final_time_places=int((sf.comp=='OG').sum()),changed_wch_final_places=int((final.comp=='WCH').sum()),changed_og_final_places=int((final.comp=='OG').sum())))
  for population,cc in [('all_found_rounds',co),('verified_rounds',verified)]:
   hp=heatpairs[heatpairs.cohort_id.isin(cc.cohort_id)];mx=hp.wind_difference_mps.max();atmax=hp[np.isclose(hp.wind_difference_mps,mx)]
   windstats.append(dict(event=label,population=population,rounds=len(cc),heat_pairs=len(hp),median_wind_difference_mps=hp.wind_difference_mps.median(),median_pair_worth_s=hp.worth_s.median(),largest_wind_difference_mps=mx,worth_at_largest_wind_difference_min_s=atmax.worth_s.min(),worth_at_largest_wind_difference_max_s=atmax.worth_s.max(),largest_any_pair_worth_s=hp.worth_s.max(),rounds_heat_range_exceeds_cutoff_margin=int(cc.heat_range_exceeds_cutoff_margin.sum()),share_rounds_heat_range_exceeds_cutoff_margin=cc.heat_range_exceeds_cutoff_margin.mean()))
  for reason in ['missing_wind','raw_list_mismatch','raw_cutoff_tie','adjusted_cutoff_tie']:
   exclusions.append(dict(event=label,reason=reason,rounds=int(co.exclusion_reasons.str.split(';').map(lambda x:reason in x).sum())))
 summary=pd.DataFrame(summaries);save('summary',summary);save('wind_statistics',windstats);save('exclusion_counts',exclusions)
 checks=[];rr=summary[summary.event.eq('100m')].iloc[0]
 expected={'rounds_reproduced':32,'time_places':92,'wind_exposed_places':22,'final_wind_exposed_places':10,'final_time_places':28,'changed_places':8,'changed_wch_final_places':5}
 for metric,value in expected.items():checks.append(dict(metric=metric,brief=value,reproduced=int(rr[metric]),matches=int(rr[metric])==value))
 w=pd.DataFrame(windstats);w=w[w.event.eq('100m')&w.population.eq('verified_rounds')].iloc[0]
 for metric,value in [('median_wind_difference_mps',.45),('largest_wind_difference_mps',3.5)]:checks.append(dict(metric=metric,brief=value,reproduced=float(w[metric]),matches=abs(float(w[metric])-value)<1e-9))
 save('paper_reproduction',checks)
 # Whole-table comparison to the unchanged producer, not just headline agreement.
 originalco=pd.read_csv(reference/'round-wind-scale-b.csv');ourco=cohorts[cohorts.event.eq('100m')]
 for r in originalco.itertuples():
  z=ourco[ourco.comp.eq(r.comp)&ourco.year.eq(r.year)&ourco.sex.eq(r.sex)&ourco['round'].eq(r.round)].iloc[0]
  assert z.verified_replay==r.verified_replay and z.q_slots==r.q_slots and z.changed_places==r.new_q_places
 oldchanges=pd.read_csv(reference/'qualification-changes-b.csv');newchanges=changes[changes.event.eq('100m')];assert set(zip(oldchanges.mark_id,oldchanges.change))==set(zip(newchanges.mark_id,newchanges.change))
 js('input_hashes',HASHES)
 for path,digest in HASHES.items():assert hashlib.sha256((BASE/path).read_bytes()).hexdigest()==digest
 valid=dict(passed=True,seconds=time.monotonic()-started,source_100m_run_unchanged=True,whole_100m_round_table_and_changed_ids_match=True,exact_fraction_all_retained_selections=True,formula_sign_and_two_brief_examples_pass=True,time_rounding_interval='(printed - 0.01, printed]; closed superset used for conservative bounds',wind_rounding_interval='(printed - 0.10, printed] m/s; closed superset for conservative bounds',wind_shared_by_heat='Actual heat wind is common; marginal rank bounds relax dependence, conservatively.',source_hashes_unchanged=True,all_written_under_task_folder=True,rounds_found=len(cohorts),rounds_retained=int(cohorts.verified_replay.sum()),changed_places=len(cases),changed_final_places=int(cases['round'].eq('SF').sum()))
 js('validation',valid);print(summary.to_json(orient='records'),flush=True);print(json.dumps(valid,indent=2),flush=True)
if __name__=='__main__':main()
