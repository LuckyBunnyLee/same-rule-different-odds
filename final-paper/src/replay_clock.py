"""Official scheduled race times and full-championship timetable numbers."""
from pathlib import Path
from functools import lru_cache
import csv,datetime
ROOT=Path(__file__).resolve().parents[1]
@lru_cache(None)
def schedule():
    rows=list(csv.DictReader((ROOT/'data/derived/races.csv').open(encoding='utf-8',newline='')));by={}
    for r in rows:
        assert r['race_id']not in by;datetime.date.fromisoformat(r['date']);time=datetime.time.fromisoformat(r['sched_start_local']);r=dict(r);r['seconds']=3600*time.hour+60*time.minute+time.second;r['championship']=r['comp']+r['year'];by[r['race_id']]=r
    counts={}
    for r in sorted(by.values(),key=lambda x:(x['championship'],x['date'],x['seconds'],int(x['heat']),x['race_id'])):
        c=r['championship'];counts[c]=counts.get(c,0)+1;r['timetable_no']=counts[c]
    return by
def key(race_id):
    r=schedule()[race_id];return(r['date'],r['seconds'],int(r['heat']),race_id)
