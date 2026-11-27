from shape_support import *
OUT=ROOT/'profile';OUT.mkdir(exist_ok=False)
d=raw_starts();keys=['athlete','sex','event','round'];classifiable=(((d.ruling=='valid')&(d.rt_ms>=100))|((d.ruling=='FS')&(d.rt_ms<100)))&np.isfinite(d.rt_ms)&d.athlete.ne('')
calls=d[classifiable];cols=keys+['start_id','rt_ms','ruling'];p=calls[calls.championship.eq('WCH2022')][cols].merge(calls[calls.championship.eq('WCH2025')][cols],on=keys,suffixes=('_eugene','_tokyo'))
p['difference_ms']=p.rt_ms_tokyo-p.rt_ms_eugene;p['mean_ms']=(p.rt_ms_tokyo+p.rt_ms_eugene)/2
ath=p.groupby('athlete').agg(eugene_mean_ms=('rt_ms_eugene','mean'),tokyo_mean_ms=('rt_ms_tokyo','mean'),median_pair_difference_ms=('difference_ms','median'),matched_strata=('difference_ms','size')).reset_index();ath['difference_ms']=ath.tokyo_mean_ms-ath.eugene_mean_ms;ath['mean_ms']=(ath.tokyo_mean_ms+ath.eugene_mean_ms)/2
sanity=dict(matched_performances=len(p),athletes=len(ath),eugene_reading_median_ms=float(p.rt_ms_eugene.median()),tokyo_reading_median_ms=float(p.rt_ms_tokyo.median()),athletes_with_positive_median_pair_difference=int(ath.median_pair_difference_ms.gt(0).sum()),athletes_with_positive_mean_difference=int(ath.difference_ms.gt(0).sum()),matched_false_start_readings_eugene=int(p.ruling_eugene.eq('FS').sum()),matched_false_start_readings_tokyo=int(p.ruling_tokyo.eq('FS').sum()))
assert (len(p),len(ath),p.rt_ms_eugene.median(),p.rt_ms_tokyo.median(),sanity['athletes_with_positive_median_pair_difference'])==(152,87,137,171,80)
percentiles=np.array([10,25,50,75,90]);q_e=np.percentile(p.rt_ms_eugene,percentiles);q_t=np.percentile(p.rt_ms_tokyo,percentiles);shift=q_t-q_e
rng=np.random.default_rng(20261127059);B=20000;clusters=[np.flatnonzero(p.athlete.eq(a).to_numpy()) for a in ath.athlete];E=p.rt_ms_eugene.to_numpy();T=p.rt_ms_tokyo.to_numpy();dif=ath.difference_ms.to_numpy();mean=ath.mean_ms.to_numpy();boots=np.empty((B,5));pairboot=np.empty((B,4));athvals=ath[['eugene_mean_ms','tokyo_mean_ms']].to_numpy()
for b in range(B):
 selected=rng.integers(0,len(ath),len(ath));ix=np.concatenate([clusters[i] for i in selected]);boots[b]=np.percentile(T[ix],percentiles)-np.percentile(E[ix],percentiles)
 diff=dif[selected];base=mean[selected];pairboot[b]=[diff.mean(),np.median(diff),diff.std(ddof=1),fit_slope(base,diff)]
curve=[dict(percentile=int(q),shift=float(s),low=float(np.quantile(boots[:,i],.025)),high=float(np.quantile(boots[:,i],.975)),eugene_percentile_ms=float(q_e[i]),tokyo_percentile_ms=float(q_t[i])) for i,(q,s) in enumerate(zip(percentiles,shift))]
statsrows=[]
for i,(name,value) in enumerate([('mean_difference_ms',dif.mean()),('median_difference_ms',np.median(dif)),('sd_difference_ms',dif.std(ddof=1)),('difference_on_mean_slope',fit_slope(mean,dif))]):statsrows.append(dict(metric=name,value=float(value),low=float(np.quantile(pairboot[:,i],.025)),high=float(np.quantile(pairboot[:,i],.975))))
span=boots[:,4]-boots[:,0];shapecontrast=dict(q90_minus_q10_shift_ms=float(shift[4]-shift[0]),low=float(np.quantile(span,.025)),high=float(np.quantile(span,.975)))
save(OUT/'matched-starts.csv',p);save(OUT/'athlete-values.csv',ath);save(OUT/'percentile-shifts.csv',curve);save(ROOT/'percentile_profile.csv',pd.DataFrame(curve)[['percentile','shift','low','high']]);save(OUT/'paired-statistics.csv',statsrows);js(OUT/'sanity.json',sanity);js(OUT/'profile-contrast.json',shapecontrast)
legal=p[p.ruling_eugene.eq('valid')&p.ruling_tokyo.eq('valid')&p.rt_ms_eugene.between(100,300)&p.rt_ms_tokyo.between(100,300)].copy();save(OUT/'legal-only-percentiles.csv',[dict(percentile=int(q),shift=float(s),performances=len(legal),athletes=legal.athlete.nunique()) for q,s in zip(percentiles,np.percentile(legal.rt_ms_tokyo,percentiles)-np.percentile(legal.rt_ms_eugene,percentiles))])
slope=statsrows[3]
