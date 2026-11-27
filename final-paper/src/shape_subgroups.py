from shape_support import *
OUT=ROOT/'subgroups';OUT.mkdir(exist_ok=False)
d=legal_starts(raw_starts());d=d[d.athlete.ne('')].copy();keys=['athlete','sex','event','round'];means=d.groupby(keys+['championship']).rt_ms.mean().reset_index();rng=np.random.default_rng(20261127061);B=20000;rows=[];matches=[];athletes=[];contrasts=[];coverage=[]
for champ in ['WCH2022','WCH2025']:
 target=d[d.championship.eq(champ)].copy();reference=means[means.championship.ne(champ)].groupby(keys).agg(reference_ms=('rt_ms','mean'),reference_championships=('championship','nunique')).reset_index();target=target.merge(reference,on=keys,how='left',validate='many_to_one');missing=int(target.reference_ms.isna().sum());z=target[target.reference_ms.notna()].copy();z['difference_ms']=z.rt_ms-z.reference_ms
 ranks=z.groupby('athlete').agg(reference_mean_ms=('reference_ms','mean'),mean_difference_ms=('difference_ms','mean')).reset_index().sort_values(['reference_mean_ms','athlete']);ranks['speed_third']='middle'
 ids=np.array_split(np.arange(len(ranks)),3);ranks.loc[ranks.index[ids[0]],'speed_third']='fastest';ranks.loc[ranks.index[ids[2]],'speed_third']='slowest'
 z=z.merge(ranks[['athlete','speed_third','reference_mean_ms']],on='athlete',validate='many_to_one');matches.append(z);athletes.append(ranks.assign(championship=champ));allids=sorted(z.athlete.unique())
 groups=[('All matched starts',np.ones(len(z),bool)),('Heats',z['round'].isin(['PR','R1','R2','RP'])),('Semifinals',z['round'].eq('SF')),('Finals',z['round'].eq('F')),('Men',z.sex.eq('M')),('Women',z.sex.eq('W')),('Fastest-reacting third',z.speed_third.eq('fastest')),('Slowest-reacting third',z.speed_third.eq('slowest'))]
 matrix=np.full((len(allids),len(groups)),np.nan);startcounts=[];refmeans=[]
 for j,(label,mask) in enumerate(groups):
  a=z[mask];vals=a.groupby('athlete').difference_ms.mean().reindex(allids);matrix[:,j]=vals.to_numpy();startcounts.append(len(a));refmeans.append(a.reference_ms.mean())
 counts=rng.multinomial(len(allids),np.full(len(allids),1/len(allids)),size=B);presence=np.isfinite(matrix);den=counts @ presence.astype(float);assert (den>0).all();boot=(counts @ np.nan_to_num(matrix))/den
 for j,(label,_) in enumerate(groups):
  values=matrix[:,j];values=values[np.isfinite(values)];rows.append(dict(championship=champ,subgroup=label,athletes=len(values),starts=startcounts[j],mean_shift_ms=values.mean(),ci95_low=float(np.quantile(boot[:,j],.025)),ci95_high=float(np.quantile(boot[:,j],.975)),median_athlete_shift_ms=np.median(values),reference_reading_mean_ms=refmeans[j]))
 for name,left,right in [('slowest_minus_fastest',7,6),('finals_minus_heats',3,1),('women_minus_men',5,4)]:
  contrast=boot[:,left]-boot[:,right];observed=float(np.nanmean(matrix[:,left])-np.nanmean(matrix[:,right]));contrasts.append(dict(championship=champ,contrast=name,difference_ms=observed,ci95_low=float(np.quantile(contrast,.025)),ci95_high=float(np.quantile(contrast,.975))))
 coverage.append(dict(championship=champ,identified_legal_target_starts=len(target),matched_starts=len(z),unmatched_target_starts=missing,matched_athletes=len(allids),minimum_reference_championships=int(z.reference_championships.min()),maximum_reference_championships=int(z.reference_championships.max())))
save(OUT/'subgroup-shifts.csv',rows);save(OUT/'subgroup-contrasts.csv',contrasts);save(OUT/'matched-target-starts.csv',pd.concat(matches,ignore_index=True)[['start_id','athlete','championship','sex','event','round','rt_ms','reference_ms','reference_championships','difference_ms','speed_third','reference_mean_ms']]);save(OUT/'athlete-reference-ranks.csv',pd.concat(athletes,ignore_index=True));save(OUT/'coverage.csv',coverage)
