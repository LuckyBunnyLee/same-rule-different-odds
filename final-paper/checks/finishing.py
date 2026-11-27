"""Independent dense-design, enumeration and equation check."""
from pathlib import Path
import os,sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT
OUTPUT=Path(os.environ['REPRO_OUTPUT_DIR'])
sys.dont_write_bytecode=True
import pandas as pd,numpy as np,json,itertools,hashlib
OUT=OUTPUT/'finishing'
def read(name):return pd.read_csv(OUT/(name+'.csv'))
def get(name):return json.loads((OUT/(name+'.json')).read_text())
m=pd.read_csv(BASE/'data/wind/marks.csv',keep_default_na=False);s=pd.read_csv(BASE/'data/starts.csv',keep_default_na=False)
for d in [m,s]:d['lane']=pd.to_numeric(d.lane,errors='coerce')
s=s[s.lane.notna()].copy();m=m[m.lane.notna()].copy()
merged=m.merge(s[['race_id','lane','event','sex','round']],on=['race_id','lane'],how='inner',suffixes=('','_rt'),validate='one_to_one')
for field in ['event','sex','round']:assert merged[field].eq(merged[field+'_rt']).all()
t=m[m.comp.eq('WCH')&m.year.eq(2025)&m.event.isin(['100m','100mH'])&m.status.eq('OK')].copy();t=t[t.groupby('athlete_id').race_id.transform('nunique').ge(2)];t['finish_ms']=pd.to_numeric(t.result)*1000
X=np.column_stack([pd.get_dummies(t.athlete_id,dtype=float),pd.get_dummies(t.race_id,dtype=float),t.lane]);b=np.linalg.lstsq(X,t.finish_ms,rcond=1e-10)[0][-1]
slopes=read('lane_fixed_effects');r=slopes[slopes.championship.eq('WCH2025')&slopes.line.eq('100m_line')&slopes.outcome.eq('finish_ms')&~slopes.matched_reactions].iloc[0];assert abs(b-r.b)<1e-7
br=read('between_analysis_rows');ae=br.athlete_id+'|'+br.event+'|'+br.sex;cell=br.event+'|'+br.sex+'|'+br['round']
cols=[br.shift_ms.to_numpy()]
for (ev,sx),_ in br[~br.event.eq('100m')].groupby(['event','sex']):cols.append(np.where(br.event.eq(ev)&br.sex.eq(sx),br.wind,0))
Xb=np.column_stack(cols+[pd.get_dummies(ae,dtype=float).to_numpy(),pd.get_dummies(cell,dtype=float).to_numpy()]);bb=np.linalg.lstsq(Xb,br.time_adjusted_ms,rcond=1e-10)[0][0];assert abs(bb-get('between_transfer')['b'])<1e-7
wind=read('wind_equivalents');windchecks=0
for _,r in wind.iterrows():
 for t0 in [10,11]:
  for direction,sign in [('tailwind',1),('headwind',-1)]:
   w=sign*r[f'{direction}_at_{t0}s_mps'];correction=-.0449*w+.009459*t0*w-.0042*w*w
   assert abs(correction-sign*r.delay_ms/1000)<1e-10;windchecks+=1
p=pd.read_csv(OUTPUT/'medals/per_final.csv');p=p[p.g_ms.eq(3.8)].rename(columns={'p_winner':'probability_winner','p_order':'probability_medal_order'});medals=get('medal_probabilities');medalchecks=0
for metric,ks in [('winner',[1,2,3]),('medal_order',[1,2,3,4])]:
 values=p.loc[p['probability_'+metric].gt(0),'probability_'+metric].to_numpy();mass=np.zeros(len(values)+1)
 for outcomes in itertools.product([0,1],repeat=len(values)):
  probability=np.prod([value if changed else 1-value for changed,value in zip(outcomes,values)]);mass[sum(outcomes)]+=probability
 for k in ks:assert abs(mass[k:].sum()-medals[metric][str(k)])<1e-12;medalchecks+=1
assert len(slopes)==104 and len(read('lane_first_differences'))==52
assert np.isfinite(slopes[['b','se','lo','hi']].to_numpy()).all()
fd=read('lane_first_differences');assert np.isfinite(fd[['b','se','lo','hi']].to_numpy()).all() and fd.se.gt(0).all()
ap=read('same_athlete_pairs');assert len(ap)==3775 and ap.strict_reversal.sum()==70
assert not ((ap.championship_i==ap.championship_j)).any()
for path,digest in get('inputs').items():assert hashlib.sha256((BASE/path).read_bytes()).hexdigest()==digest
# No name-bearing source field was selected or exported; athlete IDs are permitted.
result=dict(passed=True,dense_tokyo_finish_slope=b,dense_between_championship_slope=bb,joined_event_sex_round_consistent=True,wind_equation_checks=windchecks,independent_medal_enumeration_checks=medalchecks,finite_lane_models=104,positive_finite_first_difference_intervals=52,input_hashes_unchanged=True,same_athlete_pairs_verified=len(ap))
with (OUT/'independent_validation.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result,indent=2))
