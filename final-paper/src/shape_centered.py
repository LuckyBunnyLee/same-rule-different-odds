from shape_support import *
from scipy.stats._morestats import _anderson_ksamp_midrank
OUT=ROOT/'centered';OUT.mkdir(exist_ok=False)
d=legal_starts(raw_starts());assert len(d)==6408 and d.championship.nunique()==18
d['group']=d.sex+'|'+d.event_type;d['cell']=d.championship+'|'+d['group'];d['profile']=np.where(d.championship.eq('WCH2022'),'Eugene',np.where(d.championship.eq('WCH2025'),'Tokyo','Others'))
d['baseline_ms']=d.groupby('cell').rt_ms.transform('median');d['residual_ms']=d.rt_ms-d.baseline_ms
primary=d.copy();primary['version']='sex_event_median'
secondary=d[d.athlete.ne('')].copy();secondary=secondary[secondary.groupby('athlete').championship.transform('nunique').ge(2)].copy();fitted,error=athlete_fe_residual(secondary);secondary['residual_ms']=error;recentre=secondary.groupby('cell').residual_ms.transform('median');secondary['residual_ms']-=recentre;secondary['baseline_ms']=fitted+recentre;secondary['version']='athlete_and_cell_effects'
versions=[primary,secondary];descriptives=[];cutrows=[];testrows=[];supported=[];rng=np.random.default_rng(20261127060);PERMS=1999
def describe(a):
 x=a.residual_ms.to_numpy();sd=x.std(ddof=1);mu=x.mean()
 return dict(starts=len(a),athletes=a.loc[a.athlete.ne(''),'athlete'].nunique(),championships=a.championship.nunique(),mean_ms=mu,median_ms=np.median(x),sd_ms=sd,skewness=stats.skew(x,bias=False),q05_ms=np.quantile(x,.05),q10_ms=np.quantile(x,.10),q90_ms=np.quantile(x,.90),q95_ms=np.quantile(x,.95),share_below_mean_minus_2sd=float(np.mean(x<mu-2*sd)),share_below_zero_minus_2sd=float(np.mean(x< -2*sd)))
def permutation_test(a,label_a,label_b):
 z=a[a.profile.isin([label_a,label_b])].copy();values=z.residual_ms.to_numpy();unique,bins=np.unique(values,return_inverse=True);races=pd.Categorical(z.race_id);raceid=races.codes;R=len(races.categories);N=len(z)
 hist=np.zeros((R,len(unique)),float);np.add.at(hist,(raceid,bins),1)
 raceinfo=z.assign(race_code=raceid).groupby('race_code').agg(profile=('profile','first'),event=('event','first'),sex=('sex','first'),round=('round','first')).reindex(range(R))
 assert z.groupby('race_id').profile.nunique().max()==1
 observed=raceinfo.profile.eq(label_a).to_numpy(float);pool=hist.sum(0);cum=np.cumsum(pool);Bj=cum-pool/2;den=Bj*(N-Bj)-N*pool/4;assert np.all(den>0)
 def statistics(counts):
  n=counts.sum(1)[:,None];other=N-n;cs=np.cumsum(counts,axis=1);ks=np.max(np.abs((N*cs-cum*n)/(n*other)),axis=1);mid=cs-counts/2;delta=N*mid-Bj*n
  ad=(N-1)/N*np.sum(pool/N*delta*delta/den,axis=1)*(1/n[:,0]+1/other[:,0]);return ks,ad
 obsks,obsad=statistics((observed @ hist)[None,:]);ya=z.loc[z.profile.eq(label_a),'residual_ms'].to_numpy();yb=z.loc[z.profile.eq(label_b),'residual_ms'].to_numpy()
 assert abs(obsks[0]-stats.ks_2samp(ya,yb,method='asymp').statistic)<1e-10
 check=_anderson_ksamp_midrank([ya,yb],np.sort(values),unique,2,np.array([len(ya),len(yb)]),N);assert abs(obsad[0]-check)<1e-8
 strata=list(raceinfo.groupby(['event','sex','round']).groups.values());ksvals=[];advals=[]
 for start in range(0,PERMS,128):
  b=min(128,PERMS-start);assignment=np.zeros((b,R),float)
  for ids in strata:
   ids=np.array(list(ids));k=int(observed[ids].sum())
   if k==len(ids):assignment[:,ids]=1
   elif k:
    chosen=np.argsort(rng.random((b,len(ids))),axis=1)[:,:k];np.put_along_axis(assignment,ids[chosen],1,axis=1)
  ks,ad=statistics(assignment @ hist);ksvals.extend(ks);advals.extend(ad)
 return dict(comparison=label_a+' vs '+label_b,starts_a=len(ya),starts_b=len(yb),races_a=int(observed.sum()),races_b=int(R-observed.sum()),ks_stat=float(obsks[0]),ks_p=(1+np.sum(np.array(ksvals)>=obsks[0]-1e-12))/(PERMS+1),ad_midrank_raw_stat=float(obsad[0]),ad_p=(1+np.sum(np.array(advals)>=obsad[0]-1e-12))/(PERMS+1),permutations=PERMS)
for a in versions:
 version=a.version.iloc[0];a=a.copy();a['lower_row_ms']=100-a.baseline_ms;a['upper_row_ms']=300-a.baseline_ms
 cuts=a.groupby('group').agg(common_lower_ms=('lower_row_ms','max'),common_upper_ms=('upper_row_ms','min')).reset_index();assert cuts.common_lower_ms.lt(cuts.common_upper_ms).all();a=a.merge(cuts,on='group',validate='many_to_one');a['in_common_support']=a.residual_ms.ge(a.common_lower_ms-1e-9)&a.residual_ms.le(a.common_upper_ms+1e-9)
 for r in cuts.itertuples():
  b=a[a['group'].eq(r.group)];cutrows.append(dict(version=version,group=r.group,common_lower_ms=r.common_lower_ms,common_upper_ms=r.common_upper_ms,all_starts=len(b),retained_starts=int(b.in_common_support.sum())))
 for support,b in [('all_legal',a),('common_support',a[a.in_common_support])]:
  for profile,g in b.groupby('profile'):descriptives.append(dict(version=version,support=support,profile=profile,**describe(g)))
  for la,lb in [('Eugene','Tokyo'),('Eugene','Others'),('Tokyo','Others')]:
   result=permutation_test(b,la,lb);testrows.append(dict(version=version,support=support,**result));print('B tests',version,support,la,lb,'KS',result['ks_p'],'AD',result['ad_p'],flush=True)
 supported.append(a)
tests=pd.DataFrame(testrows);allp=np.r_[tests.ks_p.to_numpy(),tests.ad_p.to_numpy()];order=np.argsort(allp);adjusted=np.empty(len(allp));adjusted[order]=np.minimum(1,np.maximum.accumulate(allp[order]*(len(allp)-np.arange(len(allp)))));tests['ks_p_holm']=adjusted[:len(tests)];tests['ad_p_holm']=adjusted[len(tests):]
desc=pd.DataFrame(descriptives);save(OUT/'shape-descriptives.csv',desc);save(OUT/'shape-tests.csv',tests);save(OUT/'common-support-cuts.csv',cutrows);save(OUT/'centred-readings.csv',pd.concat(supported,ignore_index=True)[['start_id','race_id','athlete','championship','event','event_type','sex','round','group','profile','version','rt_ms','baseline_ms','residual_ms','common_lower_ms','common_upper_ms','in_common_support']])
centres=primary.groupby(['championship','group']).agg(starts=('start_id','size'),median_ms=('baseline_ms','first')).reset_index();save(OUT/'championship-cell-medians.csv',centres)
summary=dict(legal_starts=6408,championships=18,primary_cell='championship x sex x event_type (flat / 200m / hurdles)',secondary_starts=len(secondary),secondary_athletes=secondary.athlete.nunique(),secondary_championships=secondary.championship.nunique(),permutation_unit='whole race, label assignment stratified by exact event / sex / round, preserving race counts in each group',permutations=PERMS,holm_family_tests=len(allp),common_support_rule='For each sex/event_type, max(100 - fitted baseline) to min(300 - fitted baseline), common across every represented championship and row; upper as well as lower truncation aligned.',pvalue_conditioning='Conditional on fitted centring effects and estimated support cuts; they are not re-estimated inside permutations.')
js(OUT/'validation.json',summary)
