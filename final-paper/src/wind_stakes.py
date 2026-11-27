from wind_support import *
OUT=ROOT/'stakes';OUT.mkdir(exist_ok=False)
cases=read(COHORTS/'changed_place_pairs.csv');cases=cases[cases['round'].eq('SF')];assert len(cases)==13
marks=read(BASE/'data/wind/marks.csv');numeric=load_marks();lookup=marks.set_index('mark_id');rows=[];finalrecords=[]
for r in cases.itertuples():
 old=lookup.loc[r.outgoing_mark_id];new=lookup.loc[r.incoming_mark_id]
 final=marks[marks.athlete_id.eq(old.athlete_id)&marks.comp.eq(r.comp)&marks.year.eq(r.year)&marks.event.eq(r.event)&marks.sex.eq(r.sex)&marks['round'].eq('F')]
 assert len(final)>0
 semifinal=numeric[numeric.comp.eq(r.comp)&numeric.year.eq(r.year)&numeric.event.eq(r.event)&numeric.sex.eq(r.sex)&numeric['round'].eq('SF')].sort_values(['still_air_s','mark_id']);assert r.outgoing_mark_id in set(semifinal.mark_id)
 outgoing_rank=int(np.flatnonzero(semifinal.mark_id.eq(r.outgoing_mark_id))[0]+1);incoming_rank=int(np.flatnonzero(semifinal.mark_id.eq(r.incoming_mark_id))[0]+1)
 positions=[];medals=[]
 for f in final.itertuples():
  place=pd.to_numeric(f.place,errors='coerce');medal={1:'gold',2:'silver',3:'bronze'}.get(place,'') if f.status=='OK' else ''
  positions.append(f'{f.status}: place {f.place}, time {f.result}');medals.append(medal)
  finalrecords.append(dict(championship=r.comp+str(r.year),event=r.event,sex=r.sex,qualifier_mark_id=r.outgoing_mark_id,athlete_id=old.athlete_id,final_mark_id=f.mark_id,final_place=f.place,final_status=f.status,final_time=f.result,medal=medal))
 rows.append(dict(championship=r.comp+str(r.year),event=r.event,sex=r.sex,outgoing_mark_id=r.outgoing_mark_id,outgoing_athlete_id=old.athlete_id,incoming_mark_id=r.incoming_mark_id,incoming_athlete_id=new.athlete_id,still_air_gap_ms=r.adjusted_gap_ms,final_outcome='; '.join(positions),medal=';'.join(m for m in medals if m),outgoing_all_semifinal_still_air_rank=outgoing_rank,incoming_all_semifinal_still_air_rank=incoming_rank,semifinal_finishers=len(semifinal)))
save(OUT/'final-stakes.csv',rows);save(OUT/'observed-final-records.csv',finalrecords)
gaps=np.array([r['still_air_gap_ms'] for r in rows]);medalrows=[r for r in rows if r['medal']];golds=[r for r in rows if 'gold' in r['medal']]
summary=dict(changed_final_places=13,median_still_air_gap_ms=float(np.median(gaps)),largest_still_air_gap_ms=float(gaps.max()),observed_medallists_among_original_qualifiers=len(medalrows),observed_gold_medallists=len(golds));js(OUT/'summary.json',summary)
