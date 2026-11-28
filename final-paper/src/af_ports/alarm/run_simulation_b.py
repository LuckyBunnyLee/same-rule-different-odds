import os
from pathlib import Path
from pathlib import Path
import os,sys,json,time
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['PYTHONDONTWRITEBYTECODE']='1';os.environ['NUMBA_NUM_THREADS']='8'
for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS']:os.environ[k]='1'
sys.dont_write_bytecode=True
out=ROOT/sys.argv[1];out.mkdir(parents=True,exist_ok=False);os.environ['ALARM_OUTPUT_DIR']=str(out)
import runtime_guard
from alarm_engine_b import *

# Small executed kernel check against direct numpy prefix sorting.
cfg,lines,_=read_design();item=next(x for x in lines if len(x['values'])>100);rng=np.random.default_rng(50261128);vals=item['values']-item['center'];levels=np.unique(vals);codes=np.searchsorted(levels,rng.permuted(np.broadcast_to(vals,(32,len(vals))),axis=1)).astype(np.int32)
prefix=prefix_statistics(codes,levels,item['cumulative'],rank_table(item['cumulative']));ranks=rank_table(item['cumulative']);maximum=0.
for b in range(32):
 for r,n in enumerate(item['cumulative']):
  if n:
   v=np.sort(levels[codes[b,:n]]);maximum=max(maximum,abs(prefix[b,r,0]-np.median(v)))
   for c in range(2):
    if ranks[c,r,0]>0:maximum=max(maximum,abs(prefix[b,r,1+2*c]-v[ranks[c,r,0]-1]),abs(prefix[b,r,2+2*c]-v[ranks[c,r,1]-1]))
assert maximum<1e-12
save_json(out/'kernel-check.json',dict(row_id='KERNEL001',passed=True,replications=32,maximum_error=maximum,seed=50261128))
start=time.monotonic();simulate(out)
save_json(out/'simulation-time.json',dict(row_id='TIME001',seconds=time.monotonic()-start))
with (ROOT/('PROGRESS-'+Path(__file__).stem+'.md')).open('x',encoding='utf-8') as f:f.write('\nThe full simulation completed. Prefix order statistics passed a direct-sort check. Joint championship probabilities, line outcomes, fixed seeds and generator centering diagnostics are saved. Grid calibration, recorded replay and consequences are next.\n')
