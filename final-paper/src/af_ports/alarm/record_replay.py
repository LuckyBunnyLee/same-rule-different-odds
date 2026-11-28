import os
from pathlib import Path
from pathlib import Path
import os,sys,importlib.util,csv,json,hashlib
import numpy as np
import pandas as pd
from scipy import stats
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
OUT=ROOT/sys.argv[1];os.environ['ALARM_OUTPUT_DIR']=str(OUT)
import runtime_guard
from alarm_engine_b import load_json,save_csv,save_json

cfg=load_json(ROOT/'CONFIG.json');source=Path(os.environ['AF_REPO_ROOT']);base=Path(os.environ['AF_REPRO_OUTPUT'])
spec=importlib.util.spec_from_file_location('record_day_rule',source/'src/day_rule.py');D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)
records=list(csv.DictReader((source/'data/starts.csv').open(encoding='utf-8-sig')))
prepared,history=D.prepare(records,cfg['championships']);settings=pd.read_csv(ROOT/'settings.csv')
line_data=pd.read_csv(base/'timetable/line_detection.csv');shifted=line_data[line_data.setting.eq('reported')&line_data.beyond10].copy();assert len(shifted)==6
summaries=[];alarm_rows=[];case_rows=[];shift_rows=[];timeline_rows=[];default=None;train_default=None
for s in settings.to_dict('records'):
    alpha=.025 if s['confidence']==.95 else .005
    def rank(n,a=alpha):
        if n<6:return None
        k=int(stats.binom.ppf(a,n,.5));return (k-1,n-k) if k>0 else None
    D.interval_ranks=rank
    timeline,alarms=D.replay(prepared,cfg['championships'],int(s['N']),int(s['T']))
    full=D.metrics(timeline)[0];training=[r for r in timeline if r['championship'] in cfg['training']];test=[r for r in timeline if r['championship'] in cfg['test']]
    a_train=D.metrics(training)[0];a_test=D.metrics(test)[0];near=[r for r in timeline if r['championship']=='WCH2022' and r['ruling']=='FS' and 90<=r['reading_ms']<100];assert len(near)==4
    lookup={(r['championship'],r['line']):r for r in alarms};detected=0;firstday=0
    for z in shifted.to_dict('records'):
        alarm=lookup.get((z['championship'],z['line']));yes=alarm is not None;detected+=yes;day=bool(yes and alarm['alarm_date']==z['first_use_date']);firstday+=day
        shift_rows.append(dict(setting=s['setting'],confidence=s['confidence'],N=s['N'],T=s['T'],championship=z['championship'],line=z['line'],retrospective_shift_ms=z['shift_ms'],first_use_date=z['first_use_date'],alarm_fired=yes,alarm_date=alarm['alarm_date'] if yes else '',alarm_on_first_day=day))
    summaries.append(dict(setting=s['setting'],confidence=s['confidence'],N=s['N'],T=s['T'],**full,eugene_cleared=sum(r['outcome']=='no timing flag' for r in near),six_shifted_detected=detected,six_shifted_first_day=firstday,alarms=len(alarms),**{'training_'+k:v for k,v in a_train.items()},**{'test_'+k:v for k,v in a_test.items()},training_alarms=sum(r['championship'] in cfg['training'] for r in alarms),test_alarms=sum(r['championship'] in cfg['test'] for r in alarms)))
    alarm_rows.extend(dict(setting=s['setting'],confidence=s['confidence'],**a) for a in alarms)
    case_rows.extend(dict(setting=s['setting'],confidence=s['confidence'],**r) for r in near)
    timeline_rows.extend(dict(setting=s['setting'],confidence=s['confidence'],**r) for r in timeline)
    if s['printed']:default=timeline;train_default=training
frame=pd.DataFrame(summaries);save_csv(OUT/'record-settings.csv',frame);save_csv(OUT/'record-alarms.csv',alarm_rows);save_csv(OUT/'record-eugene-four.csv',case_rows);save_csv(OUT/'record-six-shifted-lines.csv',shift_rows);save_csv(OUT/'record-all-decisions.csv',timeline_rows);save_csv(OUT/'record-history.csv',history)

control=pd.read_csv(base/'prospective/timeline.csv');control=control[control.version.eq('L')].set_index('start_id');assert len(control)==len(default)
maxerror=0.
for r in default:
    c=control.loc[r['start_id']];assert c.outcome==r['outcome'],r['start_id'];maxerror=max(maxerror,abs(c.limit_ms-r['limit_ms']))
assert maxerror<1e-9
# Strict training input replay is a separate call to the unmodified repository function.
trainrows=list(csv.DictReader((base/'start_selection/selection-input-f.csv').open(encoding='utf-8-sig')));trainprepared,_=D.prepare(trainrows,cfg['training'])
def ranks95(n):
    if n<6:return None
    k=int(stats.binom.ppf(.025,n,.5));return k-1,n-k
D.interval_ranks=ranks95;tt,aa=D.replay(trainprepared,cfg['training'],25,10)
check={r['start_id']:r for r in train_default};assert len(check)==len(tt)
assert all(r['outcome']==check[r['start_id']]['outcome'] and abs(r['limit_ms']-check[r['start_id']]['limit_ms'])<1e-9 for r in tt)
oldtrain=pd.read_csv(base/'start_selection/selection-grid-f.csv');oldtest=pd.read_csv(base/'start_selection/test-grid-f.csv');compared=0
for row in settings[settings.paper_grid].to_dict('records'):
    new=frame[frame.setting.eq(row['setting'])].iloc[0];old=oldtrain[oldtrain.min_starts.eq(row['N'])&oldtrain.threshold_ms.eq(row['T'])].iloc[0];future=oldtest[oldtest.min_starts.eq(row['N'])&oldtest.threshold_ms.eq(row['T'])].iloc[0]
    assert new.eugene_cleared==old.eugene_cleared
    for key in ['new_legal_flags','cleared_fs','reviews','fs_outcome_changes']:
        assert new['training_'+key]==old[key] and new['test_'+key]==future[key]
    compared+=1
save_json(OUT/'record-validation.json',dict(row_id='RECORDCHECK001',passed=True,repository_function='day_rule.replay',helper_sha256=hashlib.sha256((source/'src/day_rule.py').read_bytes()).hexdigest(),default_decisions_matched=len(default),maximum_limit_error_ms=maxerror,paper_grid_settings_matched=compared,strict_training_decisions_matched=len(tt),extended_confidence='95% uses the original exact ranks; 99% changes only the binomial alpha to 0.005 in memory, with infinite intervals when no finite rank interval exists. Source helper is unchanged.',scope='Recorded outcomes use the repository race-atomic timetable replay, half-up rounded moved limits, continuous review bands, and current-rule fallback convention.'))
with (ROOT/('PROGRESS-'+Path(__file__).stem+'.md')).open('x',encoding='utf-8') as f:f.write('\nRecorded replay complete for all grid settings using the repository function. Default decisions and both training/test grids match their pinned controls. Six shifted lines, dates, four Eugene outcomes, legal flags and review counts are saved for every setting.\n')
print('Record replay PASS:',len(default),'default decisions;',compared,'paper settings matched.',flush=True)
