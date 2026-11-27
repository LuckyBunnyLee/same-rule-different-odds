"""Open held-out records only after the pre-Eugene setting has been locked."""
from pathlib import Path
import csv,json,hashlib,importlib.util,sys,time,math
sys.dont_write_bytecode=True
import os
BASE=Path(__file__).resolve().parents[1];HERE=BASE/'src';OUT=Path(os.environ['REPRO_OUTPUT_DIR'])/'start_selection';HELPER=HERE/'day_rule.py'
SOURCE=BASE/'data/starts.csv'

TEST=['WCH2023','WIC2024','OG2024','WIC2025','WCH2025']
spec=importlib.util.spec_from_file_location('day_rule_f',HELPER);rule=importlib.util.module_from_spec(spec);spec.loader.exec_module(rule)
def save(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as f:
        if rows:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        else:f.write('no_records\n')
def fmt_alarm(a):return a['alarm_race']

def main():
    lock_path=OUT/'selection-lock-f.json';lock_bytes=lock_path.read_bytes();lock=json.loads(lock_bytes)
    assert lock['selection_locked'] and hashlib.sha256(HELPER.read_bytes()).hexdigest()==lock['helper_sha256']
    assert hashlib.sha256((OUT/'selection-input-f.csv').read_bytes()).hexdigest()==lock['training_input_sha256']
    open_ns=time.time_ns();assert lock_path.stat().st_mtime_ns<open_ns
    # This is the first outcome-data load of the five later championships.
    rows=list(csv.DictReader(SOURCE.open(encoding='utf-8-sig')))
    by_champ,hist=rule.prepare(rows,TEST)
    # Reading the current paper is also delayed until after the lock.

    summaries=[];all_alarms=[];all_cases=[];all_timeline=[];selected_data=None
    for minimum in [15,25,40]:
        for threshold in [5,10,15]:
            timeline,alarms=rule.replay(by_champ,TEST,minimum,threshold)
            counts,legal,cleared,reviews,fs=rule.metrics(timeline)
            selected=minimum==lock['selected']['min_starts'] and threshold==lock['selected']['threshold_ms']
            summaries.append(dict(min_starts=minimum,threshold_ms=threshold,selected=selected,**counts,alarms=len(alarms),
                alarm_races=';'.join(a['alarm_race'] for a in alarms),
                legal_flag_readings=';'.join(f"{r['championship']}:{r['reading_ms']:g}ms:{r['race_id']}:L{r['lane']}" for r in legal),
                fs_changed_readings=';'.join(f"{r['championship']}:{r['reading_ms']:g}ms:{r['outcome']}" for r in fs),
                review_readings=';'.join(f"{r['championship']}:{r['reading_ms']:g}ms:{r['race_id']}:L{r['lane']}" for r in reviews)))
            all_alarms.extend(dict(min_starts=minimum,threshold_ms=threshold,selected=selected,**a) for a in alarms)
            changed_ids={r['start_id'] for r in legal+cleared+reviews+fs}
            all_cases.extend(dict(min_starts=minimum,threshold_ms=threshold,selected=selected,**r) for r in timeline if r['start_id'] in changed_ids)
            all_timeline.extend(dict(min_starts=minimum,threshold_ms=threshold,**r) for r in timeline)
            if selected:selected_data=dict(summary=summaries[-1],alarms=alarms,legal=legal,cleared=cleared,reviews=reviews,fs_changes=fs)
    assert selected_data is not None
    # Independently regenerated default must reproduce the previous candidate-function control.
    control_path=Path(os.environ['REPRO_OUTPUT_DIR'])/'prospective/timeline.csv'
    control={r['start_id']:r for r in csv.DictReader(control_path.open(encoding='utf-8-sig')) if r['championship'] in TEST and r['version']=='L'}
    default=[r for r in all_timeline if r['min_starts']==25 and r['threshold_ms']==10]
    assert len(default)==len(control)
    max_cut=0.;outcome_errors=[]
    for r in default:
        c=control[r['start_id']]
        max_cut=max(max_cut,abs(r['limit_ms']-float(c['limit_ms'])))
        if r['outcome']!=c['outcome']:outcome_errors.append(r['start_id'])
    assert not outcome_errors and max_cut<1e-9
    save('test-grid-f.csv',summaries);save('test-alarms-f.csv',all_alarms);save('test-affected-f.csv',all_cases)
    save('test-all-decisions-f.csv',all_timeline);save('test-history-f.csv',hist)
    save('selected-test-decisions-f.csv',[r for r in all_timeline if r['min_starts']==lock['selected']['min_starts'] and r['threshold_ms']==lock['selected']['threshold_ms']])
    result=dict(selection=lock,test_championships=TEST,selected_test=selected_data,all_settings=summaries,
        validation=dict(selection_locked_before_test_open=True,test_open_time_ns=open_ns,lock_mtime_ns=lock_path.stat().st_mtime_ns,
            default_control_decisions_matched=len(default),default_max_cut_difference_ms=max_cut,default_outcome_errors=outcome_errors,
            helper_unchanged_since_lock=True),
        source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        selection_lock_sha256=hashlib.sha256(lock_bytes).hexdigest(),
        interpretation='Retrospective chronological validation with selection computation isolated from later records; later data have been examined in earlier project work. Earlier completed test meets may enter later athletes\' rolling histories; alarm settings stay locked.')
    text=json.dumps(result,indent=2,allow_nan=True)
    with (OUT/'A-results-f.json').open('x',encoding='utf-8') as f:f.write(text+'\n')
    with (OUT/'test-a-f.out').open('x',encoding='utf-8') as f:f.write(text+'\n')
    print(json.dumps(dict(selected=lock['selected'],stage_survivors=lock['stage_survivors'],selected_test=selected_data,all_settings=summaries,validation=result['validation']),indent=2))

if __name__=='__main__':main()
