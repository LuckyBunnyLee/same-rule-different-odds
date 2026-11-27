"""Independent reference halves for speed ranking and shift comparison."""
from shape_support import *
OUT=ROOT/'split_histories';OUT.mkdir(exist_ok=False)
d=legal_starts(raw_starts());d=d[d.athlete.ne('')].copy();keys=['athlete','sex','event','round'];means=d.groupby(keys+['championship']).rt_ms.mean().reset_index();results=[];rowdata=[];rng=np.random.default_rng(20261127062);B=20000
for champ in ['WCH2022','WCH2025']:
 refs=[]
 for key,g in means[means.championship.ne(champ)].groupby(keys):
  g=g.assign(year=g.championship.str[-4:].astype(int),priority=g.championship.str[:3].map({'WIC':0,'OG2':1,'WCH':2}).fillna(1)).sort_values(['year','priority','championship'])
  if len(g)<2:continue
  refs.append(dict(zip(keys,key))|dict(classification_reference_ms=g.rt_ms.iloc[::2].mean(),comparison_reference_ms=g.rt_ms.iloc[1::2].mean(),classification_championships=';'.join(g.championship.iloc[::2]),comparison_championships=';'.join(g.championship.iloc[1::2])))
 z=d[d.championship.eq(champ)].merge(pd.DataFrame(refs),on=keys,how='inner',validate='many_to_one');z['difference_ms']=z.rt_ms-z.comparison_reference_ms
 athletes=z.groupby('athlete').agg(classification_reference_ms=('classification_reference_ms','mean'),difference_ms=('difference_ms','mean'),starts=('start_id','size')).reset_index().sort_values(['classification_reference_ms','athlete']);athletes['third']='middle';parts=np.array_split(np.arange(len(athletes)),3);athletes.loc[athletes.index[parts[0]],'third']='fastest';athletes.loc[athletes.index[parts[2]],'third']='slowest'
 fast=athletes[athletes.third.eq('fastest')].difference_ms.to_numpy();slow=athletes[athletes.third.eq('slowest')].difference_ms.to_numpy();fboot=np.mean(fast[rng.integers(0,len(fast),(B,len(fast)))],axis=1);sboot=np.mean(slow[rng.integers(0,len(slow),(B,len(slow)))],axis=1);delta=sboot-fboot
 results.append(dict(championship=champ,matched_athletes=len(athletes),matched_starts=len(z),fastest_third_athletes=len(fast),slowest_third_athletes=len(slow),fastest_shift_ms=fast.mean(),fastest_low=float(np.quantile(fboot,.025)),fastest_high=float(np.quantile(fboot,.975)),slowest_shift_ms=slow.mean(),slowest_low=float(np.quantile(sboot,.025)),slowest_high=float(np.quantile(sboot,.975)),slowest_minus_fastest_ms=slow.mean()-fast.mean(),contrast_low=float(np.quantile(delta,.025)),contrast_high=float(np.quantile(delta,.975))))
 for r in z.itertuples():assert not set(r.classification_championships.split(';'))&set(r.comparison_championships.split(';'))
 rowdata.append(z)
save(OUT/'split-reference-speed-thirds.csv',results);save(OUT/'split-reference-starts.csv',pd.concat(rowdata,ignore_index=True)[['start_id','athlete','championship','event','sex','round','rt_ms','classification_reference_ms','comparison_reference_ms','classification_championships','comparison_championships','difference_ms']])
