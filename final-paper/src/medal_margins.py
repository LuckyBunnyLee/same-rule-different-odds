"""Exact printed-time medal boundaries, with joint bronze retained."""
from pathlib import Path
from decimal import Decimal
import os,csv,json,statistics
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
EXCLUDED='WCH2019-110mH-M-F-H1'

def main():
    dest=OUT/'medal_margins';dest.mkdir();races={}
    with(ROOT/'data/wind/marks.csv').open(encoding='utf-8-sig',newline='')as f:
        for r in csv.DictReader(f):
            if r['comp']not in ['WCH','OG']or r['event']not in ['100m','100mH','110mH']or r['round']!='F'or r['status']!='OK':continue
            t=Decimal(r['result'])*1000;assert t==int(t)
            row={k:r[k]for k in ['race_id','comp','year','event','sex']};row.update(lane=int(r['lane']),place=int(r['place']),time_ms=int(t));races.setdefault(r['race_id'],[]).append(row)
    assert len(races)==32 and EXCLUDED in races
    finals=[];boundaries=[];finishers=[]
    for rid,field in sorted(races.items()):
        if rid==EXCLUDED:continue
        field.sort(key=lambda r:(r['place'],r['lane']));assert all(a['time_ms']<=b['time_ms']for a,b in zip(field,field[1:]))
        gold=next(r for r in field if r['place']==1);silver=next(r for r in field if r['place']==2);bronze=[r for r in field if r['place']==3];outside=next(r for r in field if r['place']>3)
        gaps=[silver['time_ms']-gold['time_ms'],min(r['time_ms']for r in bronze)-silver['time_ms'],outside['time_ms']-max(r['time_ms']for r in bronze)]
        context={k:field[0][k]for k in ['race_id','comp','year','event','sex']}
        finals.append(dict(**context,medallists=2+len(bronze),winner_margin_ms=gaps[0],silver_bronze_margin_ms=gaps[1],last_medal_margin_ms=gaps[2],minimum_medal_margin_ms=min(gaps)))
        for kind,gap in zip(['winner','silver_bronze','last_medal'],gaps):boundaries.append(dict(**context,boundary=kind,gap_ms=gap))
        finishers+=field
    assert len(finals)==31 and len(boundaries)==93
    def write(name,rows):
        with(dest/name).open('x',encoding='utf-8',newline='')as f:w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    write('finals.csv',finals);write('boundaries.csv',boundaries);write('finishers.csv',finishers)
    counts={}
    for label,col in [('winner','winner_margin_ms'),('last_medal','last_medal_margin_ms'),('any_medal','minimum_medal_margin_ms')]:
        values=[r[col]for r in finals];counts[label]={str(t):sum(v<=t for v in values)for t in [10,20,30,50]};counts[label]['median_ms']=statistics.median(values)
    counts['boundaries']={str(t):sum(r['gap_ms']<=t for r in boundaries)for t in [10,20,30,50]}
    summary=dict(finals=len(finals),boundaries=len(boundaries),maximum_smallest_margin_ms=max(r['minimum_medal_margin_ms']for r in finals),counts=counts,excluded=EXCLUDED,rounding='Exact differences of published hundredths; inclusive thresholds; joint bronze recipients retained.')
    (dest/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    metrics=[]
    def add(key,value,source,scope='exact printed-time margin recount'):metrics.append(dict(metric=key,value=float(value),source=source,scope=scope))
    add('margins.finals',len(finals),'medal_margins/finals.csv');add('margins.boundaries',len(boundaries),'medal_margins/boundaries.csv');add('margins.maximum_smallest_ms',summary['maximum_smallest_margin_ms'],'medal_margins/finals.csv#minimum-medal-margin')
    for kind,values in counts.items():
        for threshold,value in values.items():add('margins.'+kind+'.'+threshold,value,'medal_margins/summary.json#'+kind+'/'+threshold)
    for ms in [10,20,30,51]:
        add('distance.cm_'+str(ms)+'ms',10*ms/1000*100,'10 m/s times delay; medal_margins/summary.json#declared-distance-scenario','declared speed conversion')
        add('distance.m_'+str(ms)+'ms',10*ms/1000,'10 m/s times delay','declared speed conversion')
    for seconds in [.04,.02]:add('distance.cm_'+str(seconds)+'s',10*seconds*100,'10 m/s times finishing-time difference','declared speed conversion')
    add('distance.reference_speed_mps',10,'declared 10 m/s conversion','declared speed conversion')
    write('metrics.csv',metrics);print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
