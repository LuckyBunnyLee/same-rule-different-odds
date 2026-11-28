import csv
from pathlib import Path
"""Chronological implementation of the paper's race-atomic recorded replay.

No data are read at import. The caller explicitly supplies permitted records.
"""
from collections import defaultdict
from functools import lru_cache
import math
import numpy as np
from scipy import stats

ROUNDS={'PR':0,'R1':1,'RP':2,'SF':3,'F':4}
LINES={'100m':'straight100','100mH':'straight100','110mH':'straight110H','200m':'bend200','60m':'indoor60','60mH':'indoor60'}

def read_schedule():
    rows=list(csv.DictReader((Path(__file__).resolve().parents[1]/'data/derived/races.csv').open(encoding='utf-8',newline='')))
    result={}
    for r in rows:
        pieces=[int(x)for x in r['sched_start_local'].split(':')];pieces+=[0]*(3-len(pieces));hour,minute,second=pieces;assert 0<=hour<24 and 0<=minute<60 and 0<=second<60
        assert r['race_id']not in result;result[r['race_id']]=(r['date'],3600*hour+60*minute+second,int(r['heat']),r['race_id'])
    return result


def number(s):
    try:return float(s)
    except (ValueError,TypeError):return math.nan

def prepare(rows,targets):
    """Prior means use earlier completed meets only, fixed within each target."""
    rows=[dict(r) for r in rows]
    by_champ=defaultdict(list);spans={}
    for r in rows:
        r['rt_ms']=number(r['rt'])*1000;r['line']=LINES[r['event']]
        r['valid_cal']=r['ruling']=='valid' and 100<=r['rt_ms']<=300 and bool(r['athlete']) and bool(r['date'])
        r['difference_ms']=None;by_champ[r['championship']].append(r)
    for c,rs in by_champ.items():
        dates=[r['date'] for r in rs if r['date']]
        if dates:spans[c]=(min(dates),max(dates))
    audit=[]
    for c in targets:
        prior=[p for p in spans if spans[p][1]<spans[c][0]]
        values=defaultdict(list)
        for p in prior:
            for r in by_champ[p]:
                if r['valid_cal']:values[(r['athlete'],r['event_type'])].append(r['rt_ms'])
        # A stable compensated mean differs from pandas only in insignificant bits;
        # this implementation is independently checked against the recorded replay.
        means={key:math.fsum(v)/len(v) for key,v in values.items()}
        n=0
        for r in by_champ[c]:
            key=(r['athlete'],r['event_type'])
            if r['valid_cal'] and key in means:r['difference_ms']=r['rt_ms']-means[key];n+=1
        audit.append(dict(championship=c,first_date=spans[c][0],last_date=spans[c][1],
            prior_championships=';'.join(sorted(prior)),returning_starts=n))
    return by_champ,audit

@lru_cache(None)
def interval_ranks(n):
    if n<6:return None
    k=int(stats.binom.ppf(.025,n,.5));return k-1,n-k

def summary(values):
    n=len(values)
    if not n:return dict(n=0,median=math.nan,lower=-math.inf,upper=math.inf)
    v=sorted(values);ranks=interval_ranks(n)
    median=v[n//2] if n%2 else (v[n//2-1]+v[n//2])/2
    return dict(n=n,median=median,lower=v[ranks[0]] if ranks else -math.inf,upper=v[ranks[1]] if ranks else math.inf)

def replay(by_champ,targets,min_starts,threshold):
    timeline=[];alarms=[];clock=read_schedule()
    counts={};ordinals={};clock_times={rid:'%02d:%02d'%(v[1]//3600,(v[1]%3600)//60)for rid,v in clock.items()}
    for rid in sorted(clock,key=lambda rid:(rid.split('-')[0],clock[rid])):
        c=rid.split('-')[0];counts[c]=counts.get(c,0)+1;ordinals[rid]=counts[c]
    for champ in targets:
        races=defaultdict(list)
        for r in by_champ[champ]:races[r['race_id']].append(r)
        ordered=sorted(races.values(),key=lambda rs:clock[rs[0]['race_id']])
        states={line:dict(values=[],active=False,stats=summary([])) for line in set(r['line'] for r in by_champ[champ])}
        for race_index,rs in enumerate(ordered,1):
            first=rs[0];state=states[first['line']];snap=state['stats']
            cut=float(math.floor(100+snap['median']+.5)) if state['active'] else 100.
            low=cut+snap['lower']-snap['median'] if state['active'] else 100.
            high=cut+snap['upper']-snap['median'] if state['active'] else 100.
            for r in rs:
                rt=r['rt_ms'];review=state['active'] and math.isfinite(rt) and low<=rt<=high
                outcome='review' if review else ('timing flag' if rt<cut else 'no timing flag') if math.isfinite(rt) else 'no published reading'
                if r['ruling']=='FS' and math.isfinite(rt) and rt>=100 and not review:outcome='label-only FS retained'
                baseline='timing flag' if rt<100 else 'label-only FS retained' if r['ruling']=='FS' and math.isfinite(rt) else 'no timing flag' if math.isfinite(rt) else 'no published reading'
                timeline.append(dict(championship=champ,start_id=r['start_id'],race_id=r['race_id'],date=r['date'],line=r['line'],
                    event=r['event'],sex=r['sex'],round=r['round'],heat=r['heat'],lane=r['lane'],reading_ms=rt,ruling=r['ruling'],
                    prior_n=snap['n'],estimate_ms=snap['median'],active=state['active'],limit_ms=cut,
                    review_low_ms=low,review_high_ms=high,outcome=outcome,baseline_outcome=baseline))
            state['values'].extend(r['difference_ms'] for r in rs if r['difference_ms'] is not None)
            state['stats']=summary(state['values']);s=state['stats']
            if not state['active'] and s['n']>=min_starts and abs(s['median'])>threshold and (s['lower']>0 or s['upper']<0):
                state['active']=True
                alarms.append(dict(championship=champ,line=first['line'],alarm_date=first['date'],alarm_race=first['race_id'],
                    race_order=race_index,alarm_timetable_no=ordinals[first['race_id']],alarm_local_time=clock_times[first['race_id']],returning_starts=s['n'],median_ms=s['median'],ci_low_ms=s['lower'],ci_high_ms=s['upper']))
    return timeline,alarms

def metrics(timeline):
    legal=[r for r in timeline if r['ruling']=='valid' and 100<=r['reading_ms']<=300 and r['outcome']=='timing flag']
    cleared=[r for r in timeline if r['ruling']=='FS' and r['reading_ms']<100 and r['outcome']=='no timing flag']
    reviews=[r for r in timeline if r['outcome']=='review']
    fs_changes=[r for r in timeline if r['ruling']=='FS' and r['outcome']!=r['baseline_outcome']]
    return dict(new_legal_flags=len(legal),cleared_fs=len(cleared),reviews=len(reviews),fs_outcome_changes=len(fs_changes)),legal,cleared,reviews,fs_changes
