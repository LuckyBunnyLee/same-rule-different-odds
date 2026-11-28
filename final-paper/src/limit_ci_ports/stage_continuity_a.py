from limit_ci_core_a import *
source=BASE/'src/rtdist.py';body=source.read_bytes();INPUTS[str(source)]=hashlib.sha256(body).hexdigest()
with (ROOT/'rtdist_verified.py').open('xb') as f:f.write(body)
import rtdist_verified as R
sample,missing=get_sample();stored=read(MODEL/'mens_limits.csv');rows=[];starts=[];params=[];begin=time.perf_counter()
for championship,g in sample.groupby('championship',sort=True):
 x=g.rt_s.to_numpy();ts=time.perf_counter();f=fit(x);q=1000*R.quantile('exgauss',f.params,.001);old=stored[stored.championship.eq(championship)].iloc[0];same=round(q,3)==round(float(old.barrier_ms),3)
 rows.append(dict(row_id=f'C{len(rows)+1:03d}',championship=championship,point_ms=q,stored_ms=old.barrier_ms,difference_ms=q-old.barrier_ms,point_three_decimals=f'{q:.3f}',stored_three_decimals=f'{old.barrier_ms:.3f}',matches_three_decimals=same,converged=f.extra['converged'],men_starts=len(g),athletes=g.cluster.nunique(),fit_seconds=time.perf_counter()-ts))
 for j,theta in enumerate(R._starts('exgauss',x),1):starts.append(dict(championship=championship,start=j,mu_s=theta[0],log_sigma=theta[1],log_tau=theta[2]))
 params.append(dict(championship=championship,**f.params,loglik=f.loglik,converged=f.extra['converged']))
 log(f'Continuity {championship}: {q:.6f} ms; stored {old.barrier_ms:.6f}; pass={same}; {len(g)} starts / {g.cluster.nunique()} clusters')
save('CHECK-continuity.csv',rows);save('original_starting_values.csv',starts);save('point_fit_parameters.csv',params)
gate=all(r['matches_three_decimals'] and r['converged'] for r in rows) and len(rows)==18
js('continuity_manifest.json',dict(passed=gate,rows=len(rows),maximum_difference_ms=max(abs(r['difference_ms']) for r in rows),men_starts=len(sample),missing_athlete_rows=missing,source_rtdist_sha256=hashlib.sha256(body).hexdigest(),input_sha256=INPUTS,elapsed_seconds=time.perf_counter()-begin,sample_check='All 6408 legal rows match stored legal_starts.csv in original order, keys and exact reading; male rows selected afterward',bootstrap_starting_values='Freeze both original sample-derived ex-Gaussian start vectors per championship for every bootstrap fit; no warm starts',convergence='Use the original selected best optimizer result success flag'))
assert gate,'STOP: original point values did not reproduce to three decimals'
log('PASS continuity gate; bootstrap may proceed.')
