"""Finishing-time fits and conditional transfer replays."""
from pathlib import Path
import os,sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT
OUTPUT=Path(os.environ['REPRO_OUTPUT_DIR'])
sys.dont_write_bytecode=True
import json,csv,itertools,hashlib,time
import numpy as np
import pandas as pd
from scipy import stats,sparse
from scipy.sparse.csgraph import connected_components
from scipy.optimize import brentq
OUT=OUTPUT/'finishing'
LINE={'100m':'100m_line','100mH':'100m_line','110mH':'110mH_line','200m':'200m_stagger','60m':'60m_line','60mH':'60m_line'}
INPUTS={}
def read(rel):
 p=BASE/rel;INPUTS[rel]=hashlib.sha256(p.read_bytes()).hexdigest()
 return pd.read_csv(p,keep_default_na=False)
def save(name,d):
 if not isinstance(d,pd.DataFrame):d=pd.DataFrame(d)
 with (OUT/(name+'.csv')).open('x',encoding='utf-8',newline='') as f:d.to_csv(f,index=False,float_format='%.12g')
def js(name,d):
 with (OUT/(name+'.json')).open('x',encoding='utf-8') as f:json.dump(d,f,indent=2,default=lambda x:x.item() if hasattr(x,'item') else str(x));f.write('\n')
def code(s):return pd.factorize(s,sort=True)[0]
def absorb(mat,factors):
 z=np.array(mat,float,copy=True)
 if z.ndim==1:z=z[:,None]
 gs=[code(g) for g in factors]
 for iteration in range(10000):
  old=z.copy()
  for g in gs:
   counts=np.bincount(g)
   for k in range(z.shape[1]):z[:,k]-=(np.bincount(g,weights=z[:,k])/counts)[g]
  if np.max(np.abs(z-old))<1e-10:return z
 raise ValueError('Absorption failed to converge')
def ferank(factors):
 if not factors:return 0
 if len(factors)==1:return len(set(factors[0]))
 a,b=[code(x) for x in factors];A=a.max()+1;B=b.max()+1
 graph=sparse.coo_matrix((np.ones(len(a)),(a,A+b)),shape=(A+B,A+B));graph=graph+graph.T
 return int(A+B-connected_components(graph,directed=False,return_labels=False))
def fit(d,y,x,fes,clusters):
 cols=[y]+list(x);z=absorb(d[cols].to_numpy(float),[d[f] for f in fes]) if fes else d[cols].to_numpy(float)
 Y=z[:,0];X=z[:,1:];inv=np.linalg.pinv(X.T @ X,rcond=1e-12);beta=inv @ X.T @ Y;e=Y-X @ beta
 rank=np.linalg.matrix_rank(X,tol=1e-8);K=ferank([d[f] for f in fes])+rank;n=len(d)
 assert rank==len(x),(y,x,'not identified')
 def meat(keys):
  g=code(keys);G=g.max()+1;scores=np.zeros((G,len(x)))
  np.add.at(scores,g,X*e[:,None])
  return scores.T @ scores*G/(G-1)*(n-1)/max(1,n-K),G
 if len(clusters)==1:M,G=meat(d[clusters[0]]);df=G-1
 else:
  # Dyadic race clustering: a first difference touches two races; also
  # capture a semifinal appearing as destination in one pair and origin in another.
  names=sorted(set(d[clusters[0]])|set(d[clusters[1]]));lookup={v:i for i,v in enumerate(names)}
  a=d[clusters[0]].map(lookup).to_numpy();b=d[clusters[1]].map(lookup).to_numpy();scores=np.zeros((len(names),len(x)));row_scores=X*e[:,None]
  np.add.at(scores,a,row_scores);np.add.at(scores,b,row_scores)
  # Retain the diagonal counted at both incident races. This positive
  # sandwich exceeds the dyadic covariance by a PSD diagonal-score term,
  # avoiding negative finite-sample variances in sparse line cells.
  M=(scores.T @ scores)*len(names)/(len(names)-1)*(n-1)/max(1,n-K)
  df=min(d[clusters[0]].nunique(),d[clusters[1]].nunique())-1;G=len(names)
 cov=inv @ M @ inv;se=np.sqrt(np.maximum(0,np.diag(cov)));crit=stats.t.ppf(.975,df)
 return dict(b=float(beta[0]),se=float(se[0]),lo=float(beta[0]-crit*se[0]),hi=float(beta[0]+crit*se[0]),n=n,clusters=int(G),df=int(df),parameters=int(K),athletes=int(d.athlete_id.nunique()) if 'athlete_id' in d else None),dict(beta=beta,e=e,X=X,Y=Y,inv=inv)
def main():
 OUT.mkdir(exist_ok=False)
 start=time.monotonic()
 s=read('data/starts.csv');m=read('data/wind/marks.csv');rm=read('data/wind/race_metadata.csv');races=read('data/derived/races.csv');wf=read('data/derived/rt_waveform.csv');force=read('data/lanes/rt_waveform_lanes.csv');rules=read('data/lanes/official_rules.csv')
 for d in [s,m,force]:d['lane']=pd.to_numeric(d.lane,errors='coerce')
 s['rt_ms']=pd.to_numeric(s.rt,errors='coerce')*1000;s['line']=s.event.map(LINE)
 v=s[s.ruling.eq('valid')&s.rt_ms.between(100,300)&s.lane.notna()].copy()
 m['championship']=m.comp+m.year.astype(str);m['line']=m.event.map(LINE);m['finish_ms']=pd.to_numeric(m.result,errors='coerce')*1000;m['wind']=pd.to_numeric(m.wind,errors='coerce')
 assert not s[s.lane.notna()].duplicated(['race_id','lane']).any()
 assert not m[m.lane.notna()].duplicated(['race_id','lane']).any()
 # Starts use a separate anonymous ID namespace; race/lane is the join key.
 d=m[m.status.eq('OK')&m.finish_ms.notna()&m.lane.notna()].merge(v[['race_id','lane','rt_ms']],on=['race_id','lane'],how='left',validate='one_to_one')
 d['net_ms']=d.finish_ms-d.rt_ms
 save('equation_rows',d[d.rt_ms.notna()][['mark_id','finish_ms','rt_ms','net_ms']])
 d_all=d.copy()
 ambiguous=d[d.duplicated(['athlete_id','event','sex','round','championship'],keep=False)]
 ambiguous_ids=set(ambiguous.athlete_id)
 save('ambiguous_identity_rows',ambiguous[['mark_id','athlete_id','race_id','championship','event','sex','round','lane','finish_ms']])
 d=d[~d.athlete_id.isin(ambiguous_ids)].copy()
 print('Excluded ambiguous athlete IDs from athlete-control analyses:',len(ambiguous_ids),'rows:',len(d_all)-len(d),flush=True)
 outdoor=sorted(m.loc[m.comp.isin(['WCH','OG']), 'championship'].unique());assert len(outdoor)==8
 # Exact paper reference: first average within event/sex/round/championship,
 # then equally average the seven other championship means; target starts weight cells.
 cells=['event','sex','round'];vo=v[v.championship.isin(outdoor)]
 means=vo.groupby(cells+['championship']).rt_ms.mean().reset_index()
 shifts=[];expanded=[]
 for c in outdoor:
  reference=means[means.championship.ne(c)].groupby(cells).agg(reference_ms=('rt_ms','mean'),reference_championships=('championship','nunique')).reset_index()
  a=vo[vo.championship.eq(c)].merge(reference,on=cells,how='left',validate='many_to_one');a['excess_ms']=a.rt_ms-a.reference_ms
  for line,g in a.groupby('line'):
   shifts.append(dict(championship=c,line=line,shift_ms=g.excess_ms.mean(),starts=len(g),races=g.race_id.nunique(),reference_min_championships=g.reference_championships.min(),reference_max_championships=g.reference_championships.max()))
  expanded.append(a[['championship','event','sex','round','line','rt_ms','reference_ms','excess_ms','reference_championships']])
 shifts=pd.DataFrame(shifts);save('start_line_shifts',shifts);save('reference_cells',pd.concat(expanded,ignore_index=True))
 target=v[v.championship.eq('WCH2025')&v.line.eq('100m_line')]
 rx=absorb(target[['lane','rt_ms']].to_numpy(),[target.race_id]);slope=float(rx[:,0]@rx[:,1]/(rx[:,0]@rx[:,0]))
 sx=rx[:,0];err=rx[:,1]-slope*sx;g=code(target.race_id);G=len(set(g));scores=np.bincount(g,weights=sx*err);se=np.sqrt((scores @ scores)/(sx @ sx)**2*G/(G-1)*(len(target)-1)/(len(target)-G-1));crit=stats.t.ppf(.975,G-1)
 sanity=[]
 for c,expected in [('WCH2022',[-21,-19,-16]),('WCH2025',[30,24,1.5])]:
  for line,expect in zip(['100m_line','110mH_line','200m_stagger'],expected):
   actual=float(shifts[(shifts.championship==c)&(shifts.line==line)].iloc[0].shift_ms)
   sanity.append(dict(championship=c,line=line,paper_ms=expect,reproduced_ms=actual,difference_ms=actual-expect,within_paper_rounding=bool(abs(actual-expect)<(.1 if expect==1.5 else .5))))
 sanity.append(dict(championship='WCH2025',line='100m_line_lane_slope',paper_ms=3.8,reproduced_ms=slope,difference_ms=slope-3.8,within_paper_rounding=bool(abs(slope-3.8)<.05)))
 save('sanity',sanity);js('reaction_sanity',dict(b=slope,lo=slope-crit*se,hi=slope+crit*se,n=len(target),races=G))
 print('Sanity',json.dumps(sanity),flush=True)
 slopes=[];fds=[]
 round_order={'PR':0,'R1':1,'R2':2,'SF':3,'F':4}
 for (c,line),a in d.groupby(['championship','line']):
  for outcome,matched in [('finish_ms',False),('finish_ms',True),('net_ms',True),('rt_ms',True)]:
   z=a[a.rt_ms.notna()].copy() if matched else a.copy()
   z=z[z.groupby('athlete_id').race_id.transform('nunique').ge(2)].copy()
   result,_=fit(z,outcome,['lane'],['athlete_id','race_id'],['race_id'])
   slopes.append(dict(championship=c,line=line,outcome=outcome,matched_reactions=matched,**result))
  # Adjacent observed rounds within athlete/event; no same-round pairs.
  pairs=[]
  for (_,event,sex),aa in a.groupby(['athlete_id','event','sex']):
   aa=aa.assign(round_n=aa['round'].map(round_order)).sort_values('round_n')
   for i,j in zip(aa.to_dict('records')[:-1],aa.to_dict('records')[1:]):
    if i['round_n']>=j['round_n']:continue
    pairs.append(dict(athlete_id=i['athlete_id'],event=event,sex=sex,origin_race=i['race_id'],destination_race=j['race_id'],transition=event+'|'+sex+'|'+i['round']+'>'+j['round'],d_lane=j['lane']-i['lane'],d_finish_ms=j['finish_ms']-i['finish_ms'],d_net_ms=j['net_ms']-i['net_ms'],d_rt_ms=j['rt_ms']-i['rt_ms'],d_wind=j['wind']-i['wind']))
  pair=pd.DataFrame(pairs)
  for outcome in ['d_finish_ms','d_net_ms']:
   z=pair.dropna(subset=[outcome]).copy()
   # Wind change at each event/sex; indoors have no wind covariate.
   x=['d_lane']
   if not c.startswith('WIC'):
    z=z.dropna(subset=['d_wind'])
    for (ev,sx),_ in z.groupby(['event','sex']):
     col='wind_'+ev+'_'+sx;z[col]=np.where(z.event.eq(ev)&z.sex.eq(sx),z.d_wind,0)
     if np.ptp(z[col])>0:x.append(col)
   result,_=fit(z,outcome,x,['transition'],['origin_race','destination_race'])
   fds.append(dict(championship=c,line=line,outcome=outcome,**result))
  print('Lane fits',c,line,flush=True)
 slopes=pd.DataFrame(slopes);fds=pd.DataFrame(fds);save('lane_fixed_effects',slopes);save('lane_first_differences',fds)
 z=slopes[slopes.outcome.eq('finish_ms')&~slopes.matched_reactions].copy();targetrow=z[z.championship.eq('WCH2025')&z.line.eq('100m_line')].iloc[0]
 ranking=dict(total_lines=len(z),tokyo_finish_b_ms_per_lane=targetrow.b,positive_rank_descending=int(1+(z.b>targetrow.b).sum()),absolute_rank_descending=int(1+(z.b.abs()>abs(targetrow.b)).sum()),contains_zero=bool(targetrow.lo<=0<=targetrow.hi),contains_3_8=bool(targetrow.lo<=3.8<=targetrow.hi),half_width_ms_per_lane=(targetrow.hi-targetrow.lo)/2)
 js('lane_rank',ranking)
 # Between-championship transfer, wind-adjusted 100 m and flexible wind slopes elsewhere.
 between=d[d.championship.isin(outdoor)&d.wind.notna()].merge(shifts[['championship','line','shift_ms']],on=['championship','line'],validate='many_to_one')
 t=between.finish_ms/1000;w=between.wind
 between['time_adjusted_ms']=np.where(between.event.eq('100m'),1000*(t-.0449*w+.009459*t*w-.0042*w*w),between.finish_ms)
 between['athlete_event']=between.athlete_id+'|'+between.event+'|'+between.sex
 between=between[between.groupby('athlete_event').championship.transform('nunique').ge(2)].copy()
 between['design_cell']=between.event+'|'+between.sex+'|'+between['round'];x=['shift_ms']
 for (ev,sx),_ in between[~between.event.eq('100m')].groupby(['event','sex']):
  col='wind_'+ev+'_'+sx;between[col]=np.where(between.event.eq(ev)&between.sex.eq(sx),between.wind,0);x.append(col)
 result,intern=fit(between,'time_adjusted_ms',x,['athlete_event','design_cell'],['championship'])
 deletions=[]
 for c in outdoor:
  r,_=fit(between[between.championship.ne(c)],'time_adjusted_ms',x,['athlete_event','design_cell'],['championship'])
  deletions.append(dict(omitted=c,b=r['b']))
 jack=np.array([r['b'] for r in deletions]);jackse=np.sqrt((len(jack)-1)/len(jack)*np.sum((jack-jack.mean())**2));critical=stats.t.ppf(.975,7)
 result.update(jackknife_se=jackse,jackknife_lo=result['b']-critical*jackse,jackknife_hi=result['b']+critical*jackse,detectable_slope_80pct=(critical+stats.norm.ppf(.8))*result['se'],jackknife_detectable_slope_80pct=(critical+stats.norm.ppf(.8))*jackse)
 # Exact Rademacher wild score test, eight independent championship signs.
 xx=intern['X'];beta=intern['beta'];gg=code(between.championship)
 wild=[]
 for null in [0.,1.]:
  Yn=intern['Y']-null*xx[:,0];other=xx[:,1:];bn=np.linalg.lstsq(other,Yn,rcond=None)[0];en=Yn-other @ bn
  efficient_x=xx[:,0]-other @ np.linalg.lstsq(other,xx[:,0],rcond=None)[0]
  score=np.bincount(gg,weights=efficient_x*en)
  obs=abs(score.sum());vals=[abs(np.array(sign)@score) for sign in itertools.product([-1,1],repeat=8)]
  wild.append(dict(null_slope=null,wild_score_p=float(np.mean(np.array(vals)>=obs-1e-8)),sign_patterns=256))
 js('between_transfer',result);save('between_leave_one_out',deletions);save('between_wild_tests',wild)
 save('between_analysis_rows',between[['mark_id','athlete_id','championship','event','sex','round','line','lane','finish_ms','wind','time_adjusted_ms','shift_ms']])
 save('between_coefficients',[dict(term=term,coefficient=float(value)) for term,value in zip(x,intern['beta'])])
 # Direct matched Tokyo 100 m versus 200 m difference-in-differences.
 # Standardize other events for the fitted wind covariates as well.
 between['contrast_time_ms']=between.time_adjusted_ms-between[x[1:]].to_numpy()@intern['beta'][1:]
 wide=between[between.event.isin(['100m','200m'])].groupby(['athlete_id','sex','round','championship','event']).contrast_time_ms.mean().unstack('event').dropna()
 wide['gap_ms']=wide['100m']-wide['200m'];wide=wide.reset_index();wide['athlete_round']=wide.athlete_id+'|'+wide.sex+'|'+wide['round'];wide['tokyo']=wide.championship.eq('WCH2025').astype(float)
 tokyoids=set(wide.loc[wide.tokyo.eq(1),'athlete_round']);wide=wide[wide.athlete_round.isin(tokyoids)];wide=wide[wide.groupby('athlete_round').championship.transform('nunique').ge(2)]
 matched=[]
 for key,a in wide.groupby('athlete_round'):
  tok=a[a.tokyo.eq(1)].iloc[0];other=a[a.tokyo.eq(0)]
  matched.append(dict(athlete_id=tok.athlete_id,sex=tok.sex,round=tok['round'],other_championships=len(other),tokyo_gap_ms=tok.gap_ms,other_gap_ms=other.gap_ms.mean(),difference_ms=tok.gap_ms-other.gap_ms.mean()))
 matches=pd.DataFrame(matched);save('tokyo_100_200_matches',matches)
 # Athlete is the independent resampling unit; aggregate their matched rounds first.
 athletevals=matches.groupby('athlete_id').difference_ms.mean().to_numpy();rng=np.random.default_rng(20261129)
 boot=np.mean(athletevals[rng.integers(0,len(athletevals),(20000,len(athletevals)))],axis=1)
 js('tokyo_100_200_contrast',dict(athletes=len(athletevals),athlete_rounds=len(matches),b=athletevals.mean(),lo=np.quantile(boot,.025),hi=np.quantile(boot,.975),predicted_full_transfer_ms=float(shifts.query("championship=='WCH2025' and line=='100m_line'").shift_ms.iloc[0]-shifts.query("championship=='WCH2025' and line=='200m_stagger'").shift_ms.iloc[0])))
 print('Between championships and matched Tokyo contrast complete',flush=True)
 # Wind equivalents: solve for a tailwind advantage or headwind penalty against calm.
 wind=[]
 for ms in [18.4,15.5,34,21,30,51,28]:
  row=dict(delay_ms=ms)
  for calm in [10.,11.]:
   def advantage(w):return (-.0449+.009459*calm)*w-.0042*w*w
   row[f'tailwind_at_{int(calm)}s_mps']=brentq(lambda w:advantage(w)-ms/1000,0,3)
   row[f'headwind_at_{int(calm)}s_mps']=brentq(lambda w:-advantage(-w)-ms/1000,0,3)
  wind.append(row)
 save('wind_equivalents',wind)
 # Full-transfer replays use raw printed finishing times and subtract the reproduced line shift.
 replay=d_all[d_all.championship.isin(outdoor)].merge(shifts[['championship','line','shift_ms']],on=['championship','line'],validate='many_to_one');replay['adjusted_ms']=replay.finish_ms-replay.shift_ms
 winning=[];pairdetails=[]
 for (event,sex),a in replay.groupby(['event','sex']):
  for kind in ['final_winner','fastest_any_round']:
   aa=a[a['round'].eq('F')&pd.to_numeric(a.place,errors='coerce').eq(1)] if kind=='final_winner' else a.loc[a.groupby('championship').finish_ms.idxmin()]
   assert len(aa)==8
   count=0;ties=0
   for (_,i),(_,j) in itertools.combinations(aa.iterrows(),2):
    before=i.finish_ms-j.finish_ms;after=i.adjusted_ms-j.adjusted_ms;reverse=before*after< -1e-8;count+=reverse;ties+=abs(before)<1e-8
    pairdetails.append(dict(event=event,sex=sex,kind=kind,championship_i=i.championship,championship_j=j.championship,time_i_ms=i.finish_ms,time_j_ms=j.finish_ms,adjusted_i_ms=i.adjusted_ms,adjusted_j_ms=j.adjusted_ms,strict_reversal=reverse,printed_tie=abs(before)<1e-8))
   oldset=set(aa.loc[aa.finish_ms.eq(aa.finish_ms.min()),'championship']);newset=set(aa.loc[np.isclose(aa.adjusted_ms,aa.adjusted_ms.min(),atol=1e-8,rtol=0),'championship'])
   winning.append(dict(event=event,sex=sex,kind=kind,championship_pairs=28,strict_reversals=int(count),printed_ties=int(ties),fastest_before=';'.join(sorted(oldset)),fastest_after=';'.join(sorted(newset)),fastest_championship_changes=oldset!=newset))
 save('championship_time_replays',winning);save('championship_time_replay_pairs',pairdetails)
 # Same event and exact round pairs. A championship/round has one start per athlete.
 pair_replay=replay[~replay.athlete_id.isin(ambiguous_ids)]
 assert not pair_replay.duplicated(['athlete_id','event','sex','round','championship']).any()
 athletepairs=[]
 for (aid,event,sex,round_),a in pair_replay.groupby(['athlete_id','event','sex','round']):
  for (_,i),(_,j) in itertools.combinations(a.sort_values('championship').iterrows(),2):
   before=i.finish_ms-j.finish_ms;after=i.adjusted_ms-j.adjusted_ms
   athletepairs.append(dict(athlete_id=aid,event=event,sex=sex,round=round_,championship_i=i.championship,championship_j=j.championship,time_i_ms=i.finish_ms,time_j_ms=j.finish_ms,adjusted_i_ms=i.adjusted_ms,adjusted_j_ms=j.adjusted_ms,strict_reversal=bool(before*after< -1e-8),printed_tie=bool(abs(before)<1e-8),eugene_tokyo={i.championship,j.championship}=={'WCH2022','WCH2025'}))
 ap=pd.DataFrame(athletepairs);save('same_athlete_pairs',ap);summ=[]
 for label,z in [('all',ap),('Eugene2022_Tokyo2025',ap[ap.eugene_tokyo])]:
  summ.append(dict(scope=label,pairs=len(z),athletes=z.athlete_id.nunique(),strict_reversals=int(z.strict_reversal.sum()),share_all_pairs=z.strict_reversal.mean(),printed_ties=int(z.printed_tie.sum()),share_untied_pairs=z.loc[~z.printed_tie,'strict_reversal'].mean()))
 save('same_athlete_summary',summ)
 rec=replay.copy();rec['any_flag']=rec.record.ne('');rec['PB']=rec.record.str.contains(r'(?:^|[ =;,])PB(?:$|[ ;,])',regex=True);rec['SB']=rec.record.str.contains(r'(?:^|[ =;,])SB(?:$|[ ;,])',regex=True)
 rec['record_only']=rec.record.str.contains(r'WR|OR|CR|AR|NR',regex=True);record=rec.groupby(['championship','line']).agg(finishers=('mark_id','size'),any_flag=('any_flag','sum'),record_only=('record_only','sum'),personal_best=('PB','sum'),season_best=('SB','sum')).reset_index().merge(shifts[['championship','line','shift_ms']],on=['championship','line'])
 for col in ['any_flag','record_only','personal_best','season_best']:record[col+'_per100']=100*record[col]/record.finishers
 save('record_rates_by_line',record)
 overall=rec.groupby('championship').agg(finishers=('mark_id','size'),any_flag=('any_flag','sum'),record_only=('record_only','sum'),personal_best=('PB','sum'),season_best=('SB','sum')).reset_index()
 for col in ['any_flag','record_only','personal_best','season_best']:overall[col+'_per100']=100*overall[col]/overall.finishers
 save('record_rates_championship',overall)
 # Existing existing medal probabilities, no replays or time draws here.
 probs=pd.read_csv(OUTPUT/'medals/per_final.csv');probs=probs[probs.g_ms.eq(3.8)].rename(columns={'p_winner':'probability_winner','p_order':'probability_medal_order','det_winner':'deterministic_winner','det_order':'deterministic_medal_order','comp':'championship'});assert len(probs)==31
 distributions=[];medals={}
 for kind,thresholds in [('winner',[1,2,3]),('medal_order',[1,2,3,4])]:
  values=probs['probability_'+kind].to_numpy();mass=np.array([1.])
  for value in values:mass=np.convolve(mass,[1-value,value])
  distributions.extend(dict(metric=kind,number_changed=k,probability=x) for k,x in enumerate(mass));medals[kind]={str(k):float(mass[k:].sum()) for k in thresholds};medals[kind]['nonzero_probabilities']=int((values>0).sum());medals[kind]['expected']=float(values.sum())
 js('medal_probabilities',medals);save('medal_count_distributions',distributions)
 subsets=[]
 for kind,thresholds in [('winner',[1,2,3]),('medal_order',[1,2,3,4])]:
  selected=probs[probs['deterministic_'+kind].eq(1)]
  values=selected['probability_'+kind].to_numpy();mass=np.array([1.])
  for value in values:mass=np.convolve(mass,[1-value,value])
  for k in thresholds:subsets.append(dict(metric=kind,candidate_finals=len(selected),at_least=k,probability=float(mass[k:].sum()),all_candidates_change_probability=float(np.prod(values))))
 save('medal_deterministic_candidate_probabilities',subsets)
 save('medal_candidate_finals',probs[probs.deterministic_winner.eq(1)|probs.deterministic_medal_order.eq(1)][['year','championship','event','sex','probability_winner','probability_medal_order','deterministic_winner','deterministic_medal_order']])
 # Waveform file is race-level Ready Time; lane-level onset fields are in its companion.
 wfvalid=wf[wf.wf_ok.astype(str).str.lower().eq('true')].copy();wfvalid['championship']=wfvalid.comp+wfvalid.year.astype(str);wfvalid['line']=wfvalid.event.map(LINE)
 wfcounts=wfvalid.groupby(['championship','line']).agg(race_records=('race_id','size'),distinct_races=('race_id','nunique')).reset_index();save('waveform_race_counts',wfcounts)
 f=force.copy();f['onset_5pct_s']=pd.to_numeric(f.onset_5pct_s,errors='coerce');f['red_minus_onset_ms']=pd.to_numeric(f.red_minus_onset_ms,errors='coerce')
 f=f[f.onset_5pct_s.notna()&f.red_minus_onset_ms.notna()];f=f.merge(races[['race_id','comp','year','event']],on='race_id',validate='many_to_one');f['championship']=f.comp+f.year.astype(str);f['line']=f.event.map(LINE);f['onset_ms']=f.onset_5pct_s*1000
 save('force_trace_lines',f.groupby(['championship','line']).agg(traces=('lane','size'),races=('race_id','nunique'),onset_median_ms=('onset_ms','median'),detection_gap_median_ms=('red_minus_onset_ms','median')).reset_index())
 save('force_trace_championship',f.groupby('championship').agg(traces=('lane','size'),races=('race_id','nunique'),onset_median_ms=('onset_ms','median'),detection_gap_median_ms=('red_minus_onset_ms','median')).reset_index())
 save('available_advancement_rules',rules)
 js('inputs',INPUTS)
 for path,digest in INPUTS.items():assert hashlib.sha256((BASE/path).read_bytes()).hexdigest()==digest
 log=dict(passed=True,seconds=time.monotonic()-start,finish_rows=len(d),finish_rows_with_valid_reaction=int(d.rt_ms.notna().sum()),legal_starts=len(v),outdoor_championships=len(outdoor),lane_cells=int(slopes.groupby(['championship','line']).ngroups),lane_models=len(slopes),first_difference_models=len(fds),between_starts=len(between),between_athletes=between.athlete_id.nunique(),no_network=True,all_input_hashes_preserved=True)
 js('validation',log);print(json.dumps(log,indent=2),flush=True)
if __name__=='__main__':main()
