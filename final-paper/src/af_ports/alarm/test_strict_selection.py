import os
from pathlib import Path
from pathlib import Path
import os,sys,csv,json,hashlib,importlib.util,time
import pandas as pd
from scipy import stats
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
OUT=ROOT/sys.argv[1];os.environ['ALARM_OUTPUT_DIR']=str(OUT)
import runtime_guard
from alarm_engine_b import *
cfg=load_json(ROOT/'CONFIG-c.json');protocol=load_json(OUT/'strict-training-protocol.json');path=OUT/'strict-training-selection-lock.csv';assert hashlib.sha256(path.read_bytes()).hexdigest()==protocol['lock_sha256'];opened=time.time_ns();assert path.stat().st_mtime_ns<opened
locks=pd.read_csv(path);repo=Path(os.environ['AF_REPO_ROOT']);spec=importlib.util.spec_from_file_location('strict_test_rule',repo/'src/day_rule.py');D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)
raw=list(csv.DictReader((repo/'data/starts.csv').open(encoding='utf-8-sig')));prepared,hist=D.prepare(raw,cfg['test']);rows=[];alarms=[]
for lock in locks.to_dict('records'):
    alpha=.025 if lock['confidence']==.95 else .005
    def ranks(n,a=alpha):
        if n<6:return None
        k=int(stats.binom.ppf(a,n,.5));return (k-1,n-k) if k>0 else None
    D.interval_ranks=ranks;timeline,aa=D.replay(prepared,cfg['test'],int(lock['N']),int(lock['T']));m=D.metrics(timeline)[0];rows.append(dict(lock,**{'test_'+k:v for k,v in m.items()},test_alarms=len(aa)));alarms.extend(dict(family=lock['family'],setting=lock['setting'],**a) for a in aa)
save_csv(OUT/'strict-frozen-test.csv',rows);save_csv(OUT/'strict-frozen-test-alarms.csv',alarms);save_json(OUT/'strict-test-validation.json',dict(row_id='STRICTTEST001',passed=True,lock_sha256=protocol['lock_sha256'],lock_precedes_test_outcome_read=True,test_championships=cfg['test'],source='Repository day_rule replay; earlier completed test meets may enter later rolling histories. This is retrospective computational separation, not a claim that the study team had never examined later data.'))
print('Strict frozen-selection test complete.')
