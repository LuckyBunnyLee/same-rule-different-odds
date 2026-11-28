from pathlib import Path
import os,sys,subprocess,csv,re,json

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    dest=OUT/'checks/record_lines';dest.mkdir(parents=True)
    p=subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'checks/record_lines.py'),str(ROOT/'data/starts.csv')],capture_output=True,text=True,encoding='utf-8',check=True)
    (dest/'stdout.txt').write_text(p.stdout,encoding='utf-8')
    total=re.search(r'flagged readings no longer flagged (\d+); legal readings newly flagged (\d+); readings sent to review (\d+)',p.stdout)
    assert total
    independent=dict(zip(['cleared','new_legal_flags','reviews'],map(int,total.groups())))
    with (OUT/'prospective/timeline.csv').open(encoding='utf-8') as f:timeline=[r for r in csv.DictReader(f) if r['version']=='L']
    primary=dict(cleared=sum(r['ruling']=='FS' and r['rt_ms']!='' and float(r['rt_ms'])<100 and r['outcome']=='no timing flag' for r in timeline),new_legal_flags=sum(r['ruling']=='valid' and r['rt_ms']!='' and float(r['rt_ms'])>=100 and r['outcome']=='timing flag' for r in timeline),reviews=sum(r['review']=='True' for r in timeline))
    assert independent==primary==dict(cleared=3,new_legal_flags=0,reviews=1)
    decisions=[]
    for line in p.stdout.splitlines():
        match=re.search(r'\s*(WCH\d+|OG\d+|WIC\d+) (\d{4}-\d{2}-\d{2}) (\S+) (\S+) reading (\d+).*?limit (\d+).*?-> (.*)',line)
        if match:
            c,date,event,round_,reading,limit,outcome=match.groups()
            record=dict(championship=c,date=date,event=event,round=round_,reading_ms=int(reading),limit_ms=int(limit),outcome=outcome)
            choices=[r for r in timeline if r['championship']==c and r['date']==date and r['event']==event and r['round']==round_ and r['rt_ms'] and round(float(r['rt_ms']))==int(reading)]
            assert choices and all(float(r['limit_ms'])==int(limit) for r in choices)
            decisions.append(record)
    with (dest/'affected_readings.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,decisions[0].keys(),lineterminator='\n');w.writeheader();w.writerows(decisions)
    line_map={'100 m line':'straight100','110 mH line':'straight110H','200 m start':'bend200','60 m line':'indoor60'}
    with (OUT/'prospective/alarms.csv').open(encoding='utf-8') as f:alarms=list(csv.DictReader(f))
    count=0
    for line in p.stdout.splitlines():
        match=re.match(r'(WCH\d+|OG\d+|WIC\d+)\s+(100 m line|110 mH line|200 m start|60 m line)\s+alarm on (\S+) after (\d+)',line)
        if match:
            c,scope,date,n=match.groups();row=next(r for r in alarms if r['championship']==c and r['version']=='L' and r['scope']==line_map[scope])
            assert row['alarm_fired']=='True' and row['alarm_date']==date and int(float(row['alarm_n']))==int(n);count+=1
    assert count==sum(r['version']=='L' and r['alarm_fired']=='True' for r in alarms)
    (dest/'validation.json').write_text(json.dumps(dict(passed=True,independent=independent,primary=primary,affected_readings=len(decisions),alarm_dates_and_counts_checked=count,rounding_scope='The independent reader uses its own schedule reader, exact floating readings and the continuous review intervals around the rounded limit; the requested affected readings and alarm dates/counts agree.'),indent=2)+'\n',encoding='utf-8')
    print('Independent line-record recount agrees: 3 cleared, 0 new legal flags, 1 review.',flush=True)
if __name__=='__main__':main()
