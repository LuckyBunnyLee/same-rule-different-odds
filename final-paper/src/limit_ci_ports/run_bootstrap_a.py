from limit_ci_core_a import *
from concurrent.futures import ProcessPoolExecutor,as_completed
import csv

WORK={}
def initialize(payload):
 global WORK
 WORK=payload

def work(job):
 import rtdist_verified as R
 champ,first,picks=job;cfg=WORK[champ];vectors=np.array(cfg['starts'])
 # Original fit code and optimizer options; freeze its two original starts.
 R._starts=lambda family,x:[v.copy() for v in vectors]
 rows=[]
 for j,selection in enumerate(picks):
  started=time.perf_counter();x=np.concatenate([cfg['clusters'][k] for k in selection]);err='';q=np.nan;params={};ll=np.nan;converged=False
  try:
   f=fit(x);params=f.params;ll=f.loglik;q=1000*R.quantile('exgauss',params,.001);converged=bool(f.extra['converged']) and np.isfinite(q)
  except Exception as exc:err=type(exc).__name__
  rows.append(dict(championship=champ,draw=first+j+1,converged=converged,limit_ms=q if converged else np.nan,candidate_limit_ms=q,bootstrap_starts=len(x),clusters_sampled=len(selection),distinct_original_clusters=len(np.unique(selection)),mu_s=params.get('mu',np.nan),sigma_s=params.get('sigma',np.nan),tau_s=params.get('tau',np.nan),loglik=ll,fit_seconds=time.perf_counter()-started,error_type=err,selection_sha256=hashlib.sha256(np.asarray(selection,dtype='<i8').tobytes()).hexdigest()))
 return rows

def main():
 gate=json.loads((ROOT/'continuity_manifest.json').read_text(encoding='utf-8'));assert gate['passed']
 for name in ['bootstrap_draws.csv','run-bootstrap-a.log','bootstrap_manifest.json']:assert not (ROOT/name).exists()
 sample,missing=get_sample();starting=read(ROOT/'original_starting_values.csv');champs=sorted(sample.championship.unique());seeds=np.random.SeedSequence(20261128).spawn(len(champs));payload={};selections={};requested=2000;workers=8
 for champ,seed in zip(champs,seeds):
  g=sample[sample.championship.eq(champ)];groups=[z.rt_s.to_numpy() for _,z in g.groupby('cluster',sort=True)];p=starting[starting.championship.eq(champ)].sort_values('start');payload[champ]=dict(clusters=groups,starts=p[['mu_s','log_sigma','log_tau']].to_numpy());selections[champ]=np.random.default_rng(seed).integers(0,len(groups),size=(requested,len(groups)))
 fields=['championship','draw','converged','limit_ms','candidate_limit_ms','bootstrap_starts','clusters_sampled','distinct_original_clusters','mu_s','sigma_s','tau_s','loglik','fit_seconds','error_type','selection_sha256'];started=time.perf_counter();completed=failed=0;target=2000;pilot=25
 with (ROOT/'run-bootstrap-a.log').open('x',encoding='utf-8',buffering=1) as logfile,(ROOT/'bootstrap_draws.csv').open('x',encoding='utf-8',newline='',buffering=1) as drawfile:
  def emit(message):
   line=datetime.datetime.now(datetime.timezone.utc).isoformat()+' '+message;logfile.write(line+'\n');print(line,flush=True)
  writer=csv.DictWriter(drawfile,fieldnames=fields);writer.writeheader();emit(f'Start: 18 championships; requested {requested} athlete-cluster resamples each; seed 20261128; {workers} processes; no warm starts; strict original convergence flag.')
  with ProcessPoolExecutor(max_workers=workers,initializer=initialize,initargs=(payload,)) as pool:
   pilot_jobs=[(c,0,selections[c][:pilot]) for c in champs];futures=[pool.submit(work,j) for j in pilot_jobs]
   for fu in as_completed(futures):
    batch=fu.result();writer.writerows(batch);completed+=len(batch);failed+=sum(not r['converged'] for r in batch)
   pilot_seconds=time.perf_counter()-started;projection=pilot_seconds*requested/pilot
   # Keep all requested 2,000 attempts regardless of the timing projection.
   emit(f'Pilot {completed} fits in {pilot_seconds:.3f} s; conservative full-run projection {projection/60:.3f} min; selected {target} resamples per championship.')
   jobs=[(c,i,selections[c][i:min(i+25,target)]) for i in range(pilot,target,25) for c in champs];futures=[pool.submit(work,j) for j in jobs];next_report=1800
   for fu in as_completed(futures):
    batch=fu.result();writer.writerows(batch);completed+=len(batch);failed+=sum(not r['converged'] for r in batch)
    if completed>=next_report:
     elapsed=time.perf_counter()-started;emit(f'Progress {completed}/{target*len(champs)} fits; {failed} not converged; elapsed {elapsed/60:.3f} min; projected remaining {(elapsed/completed*(target*len(champs)-completed))/60:.3f} min.');next_report+=1800
  elapsed=time.perf_counter()-started;emit(f'Completed {completed} fits in {elapsed/60:.3f} min; {failed} not converged; no failed fit is included in inference.')
 js('bootstrap_manifest.json',dict(completed=True,requested_draws_per_championship=requested,actual_draws_per_championship=target,seed=20261128,random_generator='NumPy default_rng(SeedSequence(20261128).spawn(18)[championship sorted index]); independent championship streams; paired by original draw index',workers=workers,pilot_draws_per_championship=pilot,pilot_seconds=pilot_seconds,full_projection_seconds=projection,elapsed_seconds=elapsed,failed_fits=failed,total_fits=completed,bootstrap_unit='athlete within championship; sample K athlete clusters with replacement and concatenate all observed male legal starts of each selected cluster, keeping multiplicity',starting_values='Two frozen original sample-derived parameter vectors in original_starting_values.csv; original rtdist.fit_family(start=None) with only _starts supplied as those fixed vectors; original optimizer options, likelihood and convergence flag',fit_cuts_seconds=[.1,.3],quantile=.001,interval='Converged finite draws only, linear percentile 2.5 and 97.5; bootstrap SD uses ddof=1',source_rtdist_sha256=gate['source_rtdist_sha256'],input_sha256=INPUTS,compute_time_box_seconds=2400))

if __name__=='__main__':main()
