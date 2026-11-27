from wind_support import *
import wind_support
wind_support.absorb=wind_support.sparse_absorb
OUT=ROOT/'start_wind';OUT.mkdir(exist_ok=False)
s=read(BASE/'data/starts.csv');m=read(BASE/'data/wind/marks.csv');meta=read(BASE/'data/wind/race_metadata.csv')
for a in [m,meta]:a['wind']=pd.to_numeric(a.wind,errors='coerce')
wm=m.groupby('race_id').wind.first();meta['pdf_wind']=pd.to_numeric(meta.pdf_wind,errors='coerce');meta['wind']=meta.wind.combine_first(meta.race_id.map(wm)).combine_first(meta.pdf_wind)
s['rt_ms']=pd.to_numeric(s.rt,errors='coerce')*1000
outdoor=set(m.loc[m.comp.isin(['WCH','OG']),'comp']+m.loc[m.comp.isin(['WCH','OG']),'year'].astype(str))
z=s[s.championship.isin(outdoor)&s.ruling.eq('valid')&s.rt_ms.between(100,300)].merge(meta[['race_id','wind']],on='race_id',how='left',validate='many_to_one');missing=int(z.wind.isna().sum());z=z.dropna(subset=['wind']).copy()
z['athlete_id']=z.athlete.where(z.athlete.ne(''),'missing_'+z.index.astype(str));z['design_cell']=z.championship+'|'+z.event+'|'+z.sex+'|'+z['round']
within=[]
for c,a in [('ALL_WITHIN_CHAMPIONSHIP',z)]+list(z.groupby('championship')):
 race,intern=regress(a,'rt_ms',['wind'],['athlete_id','design_cell'],'race_id');ath,_=regress(a,'rt_ms',['wind'],['athlete_id','design_cell'],'athlete_id')
 within.append(dict(championship=c,**race,athlete_cluster_lo=ath['lo'],athlete_cluster_hi=ath['hi']))
save(OUT/'within-wind-slopes.csv',within)
# Same crossed-random-intercept ML engine and fixed-effect definition as the paper.
path=BASE/'src/lmm.py';HASHES[path.name]=hashlib.sha256(path.read_bytes()).hexdigest();sys.path.insert(0,str(BASE/'src'))
import lmm
z['comp_year']=z.championship;z['athlete_id2']=z.athlete_id
formula="C(sex, Treatment('M')) + C(round, Treatment('R1')) + C(event_type, Treatment('flat')) + C(comp_year, Sum)"
models=[]
for suffix in ['', ' + wind']:
 model=lmm.fit_formula(formula+suffix,z,'rt_ms',['race_id','athlete_id2'],method='ML');models.append(model);print('Offset model',suffix or 'baseline','converged',model.converged,flush=True)
levels=sorted(z.comp_year.unique());offsets=[]
for i,c in enumerate(levels):
 vals=[]
 for model in models:
  ix=[j for j,n in enumerate(model.names) if n.startswith('C(comp_year, Sum)')];L=np.zeros(len(model.names))
  if i<len(ix):L[ix[i]]=1
  else:L[ix]=-1
  vals.append(model.contrast(L))
 offsets.append(dict(championship=c,baseline_offset_ms=vals[0][0],wind_offset_ms=vals[1][0],change_ms=vals[1][0]-vals[0][0]))
save(OUT/'offset-changes.csv',offsets)
means=z.groupby('championship').agg(mean_rt_ms=('rt_ms','mean'),mean_wind_mps=('wind','mean'),starts=('rt_ms','size')).reset_index();means=means.merge(pd.DataFrame(offsets),on='championship');save(OUT/'championship-means.csv',means)
x=means.mean_wind_mps.to_numpy();y=means.mean_rt_ms.to_numpy();r=float(np.corrcoef(x,y)[0,1]);r2=r*r;offsetr=float(np.corrcoef(x,means.baseline_offset_ms)[0,1]);maxchange=max(abs(r['change_ms']) for r in offsets);windcoef=models[1].coef('wind')
summary=dict(starts=len(z),athletes=z.athlete_id.nunique(),championships=len(levels),missing_wind_excluded=missing,within_slope=within[0],maximum_absolute_offset_change_ms=maxchange,raw_championship_mean_rt_wind_R2=r2,baseline_offset_mean_wind_R2=offsetr**2,offset_variance_fraction_reduction=1-np.var(means.wind_offset_ms)/np.var(means.baseline_offset_ms),crossed_model_wind_coefficient_ms_per_mps=windcoef[0],crossed_model_wind_lo=windcoef[1],crossed_model_wind_hi=windcoef[2],baseline_converged=models[0].converged,wind_model_converged=models[1].converged,offset_scope='Eight outdoor championships, identical complete-wind sample, sum-to-zero contrasts; this is not a refit over all 18 meets.')
js(OUT/'summary.json',summary)
