"""Final-text arithmetic for the common test and dependent alarm replay."""
from pathlib import Path
import os,json,ast
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def metrics_from_recipes(metrics):
 recipes=json.loads((ROOT/'data/af3_paper_evidence.json').read_text());rows=[]
 # Compact frontier tables are derived outputs, not part of the original large
 # reference catalogue. Resolve their explicit row IDs directly from this run.
 import csv,re
 required={k for q in recipes.values()for k in q['keys']}
 for document in ['paper_numbers.csv','supplement_numbers.csv']:
  with(ROOT/'data'/document).open(encoding='utf-8')as f:
   required.update(k for r in csv.DictReader(f)for k in r['metrics'].split())
 cache={}
 for key in sorted(required):
  if key in metrics:continue
  match=re.fullmatch(r'af\.attribution\.(frontier_(?:sensitivity|base)-b)\.(F\d+)\.(\w+)',key)
  if not match:continue
  file=match[1]+'.csv'
  if file not in cache:cache[file]=pd.read_csv(OUT/'af_attribution/work'/file,float_precision='round_trip')
  a=cache[file];where=a[a.row_id.eq(match[2])];assert len(where)==1,(key,file)
  source='af_attribution/work/'+file+'#'+match[2]+'/'+match[3];value=float(where[match[3]].iloc[0])
  row=dict(metric=key,value=value,source=source,scope='fresh compact frontier row')
  metrics[key]=row;rows.append(row)

 config=json.loads((OUT/'af_attribution/work/scenario_manifest.json').read_text());lead=pd.read_csv(OUT/'af_alarm/work/dependence/report-001/lead.csv');lines=pd.read_csv(OUT/'line_shifts/outdoor24.csv')
 for key,q in recipes.items():
  op=q['operator'];v=np.asarray([float(metrics[k]['value'])for k in q['keys']]);source='; '.join(metrics[k]['source']for k in q['keys'])
  if q.get('absolute'):v=np.abs(v)
  if op=='scale':value=v[0]
  elif op=='min':value=v.min()
  elif op=='max':value=v.max()
  elif op=='abs':value=abs(v[0])
  elif op=='difference':value=v[0]-v[1]
  elif op=='ratio':value=v[0]/v[1]
  elif op=='add_seconds':value=q['constant']+q['scale']*v[0]
  elif op=='mean_counterfactual_seconds':value=(100-v.mean())/1000
  elif op=='outdoor_reference_count':value=lines.championship.nunique()-1;source='line_shifts/outdoor24.csv#other-outdoor-championships'
  elif op=='test_sd':value=config['base']['accuracy_sd_ms'];source='af_attribution/work/scenario_manifest.json#base/accuracy_sd_ms'
  elif op=='test_review_width':value=config['base']['accuracy_sd_ms']*config['test_review_band_SD'];source='af_attribution/work/scenario_manifest.json#accuracy-SD-times-review-band-SD'
  elif op=='alarm_schemes':value=lead.scheme.nunique();source='af_alarm/work/dependence/report-001/lead.csv#unique-schemes'
  elif op=='athlete_preserving_schemes':value=lead[lead.scheme.isin(['athlete_sign_flip','donor_athlete_blocks'])].scheme.nunique();source='af_alarm/work/dependence/report-001/lead.csv#athlete-preserving-schemes'
  elif op=='replay_count':value=lead.shape[0]and pd.read_csv(OUT/'af_alarm/work/dependence/dependence-001/averages.csv').replications_per_championship.unique().item();source='af_alarm/work/dependence/dependence-001/averages.csv#replications'
  else:raise ValueError(q)
  if op!='add_seconds':value*=q['scale']
  assert np.isfinite(value),(key,q)
  rows.append(dict(metric=key,value=float(value),source=source,scope='executed step-3 arithmetic'))
 # The wind method statement is documentary, but its resampling/refit code is checked.
 method=json.loads((OUT/'af_wind_held_out/work/part1-method-a.json').read_text());assert 'whole athlete' in method['bootstrap']and 'refit each training-fold'in method['bootstrap']
 checks=dict(passed=True,wind_interval_method_checked=True,source='af_wind_held_out/work/part1-method-a.json',fixed_limits_direct_checks=json.loads((OUT/'af_attribution/work/CHECK-fixed-limits.json').read_text())['passed'],dependent_alarm_checks=json.loads((OUT/'af_alarm/work/dependence/report-001/validation.json').read_text()))
 assert checks['fixed_limits_direct_checks']and checks['dependent_alarm_checks']['passed']
 (OUT/'paper_evidence/af3_validation.json').write_text(json.dumps(checks,indent=2)+'\n')
 return rows
