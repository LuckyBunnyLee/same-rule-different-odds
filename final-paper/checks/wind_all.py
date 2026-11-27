"""Independent decimal recount of the all-event wind replay."""
from pathlib import Path
import os,sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT
OUTPUT=Path(os.environ['REPRO_OUTPUT_DIR'])
import csv,json,hashlib,itertools
from decimal import Decimal as D,getcontext
getcontext().prec=40
OUT=OUTPUT/'wind_all'
def read(path):
 with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def adjusted(event,t,w):
 if event=='100m':return t-D('.0449')*w+D('.009459')*t*w-D('.0042')*w*w
 return t+D('.09' if event=='200m' else '.093')*w-D('.01')*w*w
def limit(event,t,w):
 # Linear in time and concave in wind: endpoints and the wind vertex suffice.
 values=[]
 for tt in [t-D('.01'),t]:
  a=-D('.0449')+D('.009459')*tt if event=='100m' else D('.09' if event=='200m' else '.093');b=D('.0042' if event=='100m' else '.01')
  low=w-D('.05');high=w+D('.05');vertex=a/(2*b)
  for ww in [low,high]+([vertex] if low<=vertex<=high else []):values.append(adjusted(event,tt,ww))
 return min(values),max(values)
marks=read(BASE/'data/wind/marks.csv');meta={r['race_id']:r for r in read(BASE/'data/wind/race_metadata.csv')};groups={}
for r in marks:
 if r['event'] not in ['100m','200m','100mH','110mH'] or r['status']!='OK':continue
 try:t=D(r['result'])
 except:continue
 wind=next((x for x in [r['wind'],meta[r['race_id']]['wind'],meta[r['race_id']]['pdf_wind']] if x!=''),None)
 assert wind is not None
 rr=dict(r,t=t,w=D(wind));rr['t0']=adjusted(r['event'],t,D(wind));key=tuple(r[c] for c in ['event','comp','year','sex','round']);groups.setdefault(key,[]).append(rr)
cohort_output={r['cohort_id']:r for r in read(OUT/'rounds.csv')};candidate_output={(r['cohort_id'],r['mark_id']):r for r in read(OUT/'candidate_membership.csv')};bounds_output={(r['cohort_id'],r['mark_id']):r for r in read(OUT/'rounding_membership_bounds.csv')}
counts={};found=retained=exposure=certified=allchanges=0;expected_changes=set();boundschecks=0;auto_checks=0
for key,g in groups.items():
 old={r['mark_id'] for r in g if r['qual']=='q'};k=len(old)
 if not k:continue
 found+=1;cid='-'.join(key);co=cohort_output[cid];ev=key[0];cand=[r for r in g if r['qual']!='Q'];raw=sorted(cand,key=lambda r:(r['t'],r['mark_id']));new=sorted(cand,key=lambda r:(r['t0'],r['mark_id']))
 rawids={r['mark_id'] for r in raw[:k]};newids={r['mark_id'] for r in new[:k]}
 rawtie=len(raw)>k and abs(raw[k-1]['t']-raw[k]['t'])<D('1e-9');newtie=len(new)>k and abs(new[k-1]['t0']-new[k]['t0'])<D('1e-9');keep=rawids==old and not rawtie and not newtie
 assert keep==(co['verified_replay']=='True'),cid
 if not keep:continue
 retained+=1;auto_checks+=1;assert len(newids)==len(old)==k and all(r['qual']!='Q' for r in cand)
 incoming=newids-old;outgoing=old-newids;assert len(incoming)==len(outgoing)
 allchanges+=len(incoming)
 for r in cand:
  target=candidate_output[cid,r['mark_id']];assert (target['official_q']=='True')==(r['mark_id'] in old) and (target['adjusted_q']=='True')==(r['mark_id'] in newids)
 expected_changes.update((cid,mid,'gains_q') for mid in incoming);expected_changes.update((cid,mid,'loses_q') for mid in outgoing)
 for r in [r for r in cand if r['mark_id'] in old]:
  opp=min((o for o in cand if o['mark_id'] not in old and o['race_id']!=r['race_id']),key=lambda o:(o['t'],o['mark_id']))
  worth=abs((adjusted(ev,r['t'],r['w'])-r['t'])-(adjusted(ev,r['t'],opp['w'])-r['t']));flag=opp['t']-r['t']<worth-D('1e-10');exposure+=flag
 limits={r['mark_id']:limit(ev,r['t'],r['w']) for r in cand};gi=go=0
 for r in cand:
  mid=r['mark_id'];lo,hi=limits[mid];best=1+sum(limits[o['mark_id']][1]<lo for o in cand if o['mark_id']!=mid);worst=1+sum(limits[o['mark_id']][0]<=hi for o in cand if o['mark_id']!=mid);reported=bounds_output[cid,mid]
  assert best==int(reported['best_rank_bound']) and worst==int(reported['worst_rank_bound'])
  assert (worst<=k)==(reported['guaranteed_selected']=='True') and (best>k)==(reported['guaranteed_not_selected']=='True')
  assert abs(lo-D(reported['lower_still_air_s']))<D('1e-9') and abs(hi-D(reported['upper_still_air_s']))<D('1e-9');boundschecks+=1
  if mid in incoming:gi+=worst<=k
  if mid in outgoing:go+=best>k
 certified+=max(gi,go);assert max(gi,go)==int(co['certain_changed_places_lower_bound'])
actual={(r['cohort_id'],r['mark_id'],r['change']) for r in read(OUT/'qualifier_changes.csv')};assert expected_changes==actual
summary=next(r for r in read(OUT/'summary.csv') if r['event']=='ALL')
assert found==int(summary['rounds_found']) and retained==int(summary['rounds_reproduced']) and allchanges==int(summary['changed_places']) and certified==int(summary['certain_changed_places_lower_bound']) and exposure==int(summary['wind_exposed_places'])
for path,digest in json.loads((OUT/'input_hashes.json').read_text()).items():assert hashlib.sha256((BASE/path).read_bytes()).hexdigest()==digest
result=dict(passed=True,independent_decimal_rounds_found=found,independent_decimal_rounds_retained=retained,changed_places=allchanges,exposed_places=exposure,certain_changed_places_lower_bound=certified,candidate_interval_and_rank_checks=boundschecks,automatic_and_time_place_count_checks=auto_checks,changed_mark_ids_match=True,source_hashes_unchanged=True)
with (OUT/'independent_validation.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result,indent=2))
