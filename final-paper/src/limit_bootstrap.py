"""Full athlete/start bootstrap of the legal-start tail limits, plus checks."""
from pathlib import Path
import os,sys,subprocess,json,csv,gzip,hashlib,time
from decimal import Decimal,localcontext,InvalidOperation
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR']);DEST=OUT/'limit_bootstrap'
def main():
 DEST.mkdir(exist_ok=False);(DEST/'tmp').mkdir();(DEST/'logs').mkdir();(DEST/'independent').mkdir()
 env=os.environ.copy();ports=ROOT/'src/limit_ci_ports';env.update(LIMIT_REPO_ROOT=str(ROOT),LIMIT_BOOTSTRAP_OUTPUT=str(DEST),PYTHONPATH=os.pathsep.join([str(ROOT/'src'),str(ports),str(DEST)]),PYTHONDONTWRITEBYTECODE='1',REPRO_DENY_NETWORK='1')
 for key in ['TEMP','TMP','TMPDIR','MPLCONFIGDIR']:env[key]=str(DEST/'tmp')
 for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:env[key]='1'
 timings=[];begin=time.monotonic()
 for name in ['stage_continuity_a.py','run_bootstrap_a.py','summarize_bootstrap_a.py','independent.py']:
  start=time.monotonic();p=subprocess.run([sys.executable,'-B','-X','utf8',str(ports/name)],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8')
  with(DEST/'logs'/(name+'.txt')).open('x',encoding='utf-8')as f:f.write(p.stdout+p.stderr)
  timings.append(dict(program=name,exit_code=p.returncode,seconds=time.monotonic()-start));print(name,p.returncode,round(timings[-1]['seconds'],3),flush=True)
  if p.returncode:raise RuntimeError((p.stdout+p.stderr)[-5000:])
 load=lambda p:json.loads(p.read_text(encoding='utf-8'))
 assert load(DEST/'CHECK-final.json')['passed'];manifest=load(DEST/'bootstrap_manifest.json');assert manifest['actual_draws_per_championship']==2000 and manifest['total_fits']==36000
 independent=load(DEST/'independent/check_limit_ci_independent_b.json');assert independent['replicates_per_championship']==2000 and independent['all_three_intervals_reproduced']
 with gzip.open(ROOT/'data/limit_ci_reference.json.gz','rt',encoding='utf-8')as f:refs=json.load(f)
 files={};comparisons=[];metrics=[];differences=[]
 for q in refs:
  if q['file']not in files:
   with(DEST/q['file']).open(encoding='utf-8-sig')as f:files[q['file']]=list(csv.DictReader(f))
  r=files[q['file']][q['index']];assert r['row_id']==q['row_id'];actual=r[q['column']];a=Decimal(actual);b=Decimal(q['value'])
  with localcontext()as c:c.prec=80;equal=a.quantize(Decimal(1).scaleb(b.as_tuple().exponent))==b
  if b==b.to_integral_value():equal=a==b
  delta=a-b;differences.append(abs(float(delta)));key=q['file'].removesuffix('.csv')+'.'+q['row_id']+'.'+q['column']
  comparisons.append(dict(quantity=key,seat_value=q['value'],stage_value=actual,difference=str(delta),**{'pass':equal}))
  metrics.append(dict(metric='limit_ci.'+key,value=actual,source='limit_bootstrap/'+q['file']+'#'+q['row_id']+'/'+q['column'],scope='recomputed bootstrap statistic'))
 for file,rows in [('comparison.csv',comparisons),('metrics.csv',metrics),('timings.csv',timings)]:
  with(DEST/file).open('x',encoding='utf-8',newline='')as f:w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
 assert max(differences)<1e-9,comparisons
 result=dict(passed=True,seed=20261128,resamples_per_championship=2000,championships=18,attempted_fits=36000,failed_fits=manifest['failed_fits'],independent_resamples=4000,independent_check_passed=independent['all_three_intervals_reproduced'],compared=len(comparisons),exact_pass=sum(r['pass']for r in comparisons),stored_precision_fail=sum(not r['pass']for r in comparisons),maximum_difference=max(differences),seconds=time.monotonic()-begin,scope='Percentile limits conditional on the truncated-likelihood tail model; athletes where identified, singleton starts otherwise. Paired contrast retains same-index converged draws; selected span is separate. References are comparison targets only.')
 with(DEST/'validation.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2);f.write('\n')
 print(json.dumps(result),flush=True)
if __name__=='__main__':main()
