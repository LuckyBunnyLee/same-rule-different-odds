from wind_support import *
import itertools
OUT=ROOT/'pairs';OUT.mkdir(exist_ok=False)
d=load_marks();z,conflicts,ambiguous=athlete_sample(d)
save(OUT/'ambiguous-id-rows.csv',conflicts[['mark_id','athlete_id','championship','event','sex','round','heat','time_s','wind']])
save(OUT/'analysis-starts.csv',z[['mark_id','athlete_id','athlete_champ_event','championship','event','sex','round','round_cell','heat','time_s','wind']])
order={'PR':0,'R1':1,'RP':2,'R2':3,'SF':4,'F':5};pairs=[]
for key,a in z.groupby('athlete_champ_event'):
 a=a.assign(round_order=a['round'].map(order)).sort_values('round_order')
 for (_,i),(_,j) in itertools.combinations(a.iterrows(),2):
  assert i['round']!=j['round'];ref=(i.time_s+j.time_s)/2
  pred=corr(i.event,ref,i.wind)-corr(j.event,ref,j.wind)
  pairs.append(dict(athlete_id=i.athlete_id,championship=i.championship,event=i.event,sex=i.sex,mark_i=i.mark_id,mark_j=j.mark_id,round_i=i['round'],round_j=j['round'],transition=i.event+'|'+i.sex+'|'+i['round']+'>'+j['round'],time_i_s=i.time_s,time_j_s=j.time_s,wind_i=i.wind,wind_j=j.wind,wind_difference_mps=j.wind-i.wind,predicted_difference_s=pred,predicted_using_each_time_s=i.correction_s-j.correction_s,observed_difference_s=j.time_s-i.time_s))
p=pd.DataFrame(pairs)
for c in ['observed_difference_s','predicted_difference_s','predicted_using_each_time_s']:
 p[c+'_adjusted']=p[c]-p.groupby('transition')[c].transform('mean')
p['observed_adjusted_difference_s']=p.observed_difference_s_adjusted
p['observed_favourable_gain_s']=np.sign(p.predicted_difference_s)*p.observed_adjusted_difference_s
p['predicted_favourable_gain_s']=p.predicted_difference_s.abs()
save(OUT/'all-pairs.csv',p)
save(ROOT/'figure_pairs.csv',p[['event','sex','predicted_difference_s','observed_adjusted_difference_s','predicted_difference_s_adjusted']])
cal=[];plain=[]
for label,events in [('ALL',EVENTS)]+[(ev,[ev]) for ev in EVENTS]:
 a=p[p.event.isin(events)];r,_=regress(a,'observed_difference_s',['predicted_difference_s'],['transition']);r.update(event=label);cal.append(r)
 q=a[a.wind_difference_mps.abs().ge(1-1e-9)]
 plain.append(dict(event=label,faster_in_favourable_wind=int(q.observed_favourable_gain_s.gt(0).sum()),pairs=len(q),athletes=q.athlete_id.nunique(),median_observed_gain_s=q.observed_favourable_gain_s.median(),median_predicted_gain_s=q.predicted_favourable_gain_s.median()))
direct=[]
for label,events in [('100m',['100m']),('200m',['200m']),('hurdles',['100mH','110mH']),('ALL',EVENTS)]:
 a=z[z.event.isin(events)];r,_=regress(a,'time_s',['wind'],['athlete_champ_event','round_cell']);r.update(event=label,typical_time_s=float(a.time_s.median()),published_slope_at_calm_s_per_mps=float(-np.mean([(-.0449+.009459*t) if ev=='100m' else .09 if ev=='200m' else .093 for ev,t in zip(a.event,a.time_s)])))
 direct.append(r)
save(OUT/'calibration.csv',cal);save(OUT/'direct-estimates.csv',direct);save(OUT/'plain-count.csv',plain)
own=r # unused; the event-specific direct coefficients are the B inputs
means=p.groupby('transition').agg(pairs=('athlete_id','size'),round_difference_s=('observed_difference_s','mean'),predicted_round_difference_s=('predicted_difference_s','mean')).reset_index();save(OUT/'round-adjustments.csv',means)
alternate=[]
for label,events in [('ALL',EVENTS)]+[(ev,[ev]) for ev in EVENTS]:
 r,_=regress(p[p.event.isin(events)],'observed_difference_s',['predicted_using_each_time_s'],['transition']);alternate.append(dict(event=label,**r))
save(OUT/'calibration-own-time-sensitivity.csv',alternate)
validation=dict(passed=True,raw_eligible_starts=len(d),athlete_analysis_starts=len(z),pairs=len(p),athletes=p.athlete_id.nunique(),ambiguous_ids_excluded=len(ambiguous),all_rows_of_ambiguous_ids_excluded=int(d.athlete_id.isin(ambiguous).sum()),no_same_round_pairs=True,pair_predictor='Negative correction difference at the mean printed time of the two runs; both predictor and outcome residualized by event/sex/round transition.',cluster='athlete across all rounds and championships',fixed_effects='Direct estimate: athlete x championship x event (including sex), plus event x sex x round')
js(OUT/'validation.json',validation)
r=cal[0];q=plain[0]
