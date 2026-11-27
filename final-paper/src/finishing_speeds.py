"""Recalculate speeds/distances from externally supplied anonymous split rows."""
from pathlib import Path
from decimal import Decimal as D
import csv,json,os
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    dest=OUT/'finishing_speeds';dest.mkdir()
    def read(p):
        with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
    rows=read(ROOT/'data/external/finish_splits_2017.csv');marks={r['mark_id']:r for r in read(ROOT/'data/wind/marks.csv')};summary={};metrics=[]
    def add(k,v,source):metrics.append(dict(metric='speed.'+k,value=float(v),source=source,scope='arithmetic on supplied published splits'))
    for r in rows:
        total=sum(D(r[f'{i}_{i+10}_s'])for i in range(0,100,10));assert total==D(r['report_finish_s'])==D(marks[r['mark_id']]['result'])
    for sex in ['M','W']:
        z=[r for r in rows if r['sex']==sex];assert len(z)==8
        mean=sum(D(r['90_100_s'])for r in z)/len(z);v=D(10)/mean;individual=sum(D(10)/D(r['90_100_s'])for r in z)/len(z)
        summary[sex]=dict(finalists=len(z),mean_last10_s=float(mean),speed_mps=float(v),mean_individual_speed_mps=float(individual))
        for k,x in summary[sex].items():add(sex+'.'+k,x,'finishing_speeds/summary.json#'+sex+'/'+k)
        for ms in [10,11.4,20,30,40,51]:add(sex+'.cm_'+str(ms)+'ms',v*D(str(ms))/10,'data/external/finish_splits_2017.csv#'+sex+'/90_100_s; 10 m / mean split times delay')
    add('external_rows',len(rows),'data/external/finish_splits_2017.csv')
    (dest/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    with(dest/'metrics.csv').open('x',encoding='utf-8',newline='')as f:w=csv.DictWriter(f,list(metrics[0]),lineterminator='\n');w.writeheader();w.writerows(metrics)
    print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
