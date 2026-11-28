"""Choose the setting using only the extracted pre-Eugene records; then lock it."""
from pathlib import Path
import csv,json,hashlib,importlib.util,sys
sys.dont_write_bytecode=True
import os
BASE=Path(__file__).resolve().parents[1];HERE=BASE/'src';OUT=Path(os.environ['REPRO_OUTPUT_DIR'])/'start_selection'
HELPER=HERE/'day_rule.py'
spec=importlib.util.spec_from_file_location('day_rule_f',HELPER);rule=importlib.util.module_from_spec(spec);spec.loader.exec_module(rule)
def save(name,rs):
    with (OUT/name).open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)

def main():
    protocol=json.loads((OUT/'selection-protocol-f.json').read_text())
    data=OUT/'selection-input-f.csv';assert hashlib.sha256(data.read_bytes()).hexdigest()==protocol['input_sha256']
    rows=list(csv.DictReader(data.open(encoding='utf-8-sig')))
    assert {r['championship'] for r in rows}<=set(protocol['allowed_input_championships'])
    target=protocol['selection_championships'];prepared,hist=rule.prepare(rows,target)
    summaries=[];near_rows=[]
    for minimum in protocol['grid_min_starts']:
        for threshold in protocol['grid_threshold_ms']:
            timeline,alarms=rule.replay(prepared,target,minimum,threshold);counts,*_=rule.metrics(timeline)
            near=[r for r in timeline if r['championship']=='WCH2022' and r['ruling']=='FS' and 90<=r['reading_ms']<100]
            assert len(near)==4 and {round(r['reading_ms']) for r in near}=={93,95,96,99}
            row=dict(min_starts=minimum,threshold_ms=threshold,**counts,eugene_cleared=sum(r['outcome']=='no timing flag' for r in near),alarms=len(alarms))
            for r in near:row['eugene_'+str(round(r['reading_ms']))]=r['outcome'];near_rows.append(dict(min_starts=minimum,threshold_ms=threshold,**r))
            summaries.append(row)
    a=[r for r in summaries if r['new_legal_flags']==0];assert a
    most=max(r['eugene_cleared'] for r in a);b=[r for r in a if r['eugene_cleared']==most]
    largest=max(r['threshold_ms'] for r in b);c=[r for r in b if r['threshold_ms']==largest]
    maximum=max(r['min_starts'] for r in c);d=[r for r in c if r['min_starts']==maximum];assert len(d)==1
    selected=d[0]
    save('selection-grid-f.csv',summaries);save('selection-eugene-f.csv',near_rows);save('selection-history-f.csv',hist)
    lock=dict(selection_locked=True,selected=selected,stage_survivors=dict(initial=9,no_legal_flags=len(a),max_Eugene_clearance=len(b),largest_threshold=len(c),largest_minimum=len(d)),
        best_Eugene_cleared=most,selection_championships=target,history=hist,training_input_sha256=protocol['input_sha256'],
        helper_sha256=hashlib.sha256(HELPER.read_bytes()).hexdigest(),protocol_sha256=hashlib.sha256((OUT/'selection-protocol-f.json').read_bytes()).hexdigest(),
        later_data_read_by_selector=False,selector_data_files=['selection-input-f.csv','selection-protocol-f.json','data/derived/races.csv (schedule metadata)'])
    text=json.dumps(lock,indent=2)
    with (OUT/'selection-lock-f.json').open('x',encoding='utf-8') as f:f.write(text+'\n')
    with (OUT/'select-a-f.out').open('x',encoding='utf-8') as f:f.write(text+'\n')
    print(text)

if __name__=='__main__':main()
