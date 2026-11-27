from wind_support import *
OUT=ROOT/'repetition';OUT.mkdir(exist_ok=False)
co=read(COHORTS/'rounds.csv');co=co[co.verified_replay];cases=read(COHORTS/'changed_place_pairs.csv');assert len(co)==86 and co.heat_range_exceeds_cutoff_margin.sum()==64
def aggregate(a):
 ids=set(a.cohort_id);ca=cases[cases.cohort_id.isin(ids)];sf=a[a['round'].eq('SF')]
 return dict(rounds=len(a),time_places=int(a.q_slots.sum()),changed_time_places=len(ca),final_time_places=int(sf.q_slots.sum()),changed_final_places=int(ca['round'].eq('SF').sum()),wind_gap_exceeds_margin_rounds=int(a.heat_range_exceeds_cutoff_margin.sum()))
champ=[];cross=[];eventsex=[]
for (comp,year),a in co.groupby(['comp','year']):champ.append(dict(championship=comp+str(year),**aggregate(a)))
for (event,sex),a in co.groupby(['event','sex']):eventsex.append(dict(event=event,sex=sex,**aggregate(a)))
for c in champ:
 for e in eventsex:
  a=co[(co.comp+co.year.astype(str)).eq(c['championship'])&co.event.eq(e['event'])&co.sex.eq(e['sex'])];cross.append(dict(championship=c['championship'],event=e['event'],sex=e['sex'],**aggregate(a)))
save(OUT/'by-championship.csv',champ);save(OUT/'by-event-sex.csv',eventsex);save(OUT/'championship-event-sex.csv',cross)
finalchamps=sum(r['changed_final_places']>0 for r in champ);anychamps=sum(r['changed_time_places']>0 for r in champ)
