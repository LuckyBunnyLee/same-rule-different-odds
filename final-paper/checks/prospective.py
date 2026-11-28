from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import csv,math,statistics,json,os
import numpy as np
from scipy.special import ndtr

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
TARGET=['WCH2017','WCH2019','OG2020','WCH2022','WCH2023','WIC2024','OG2024','WIC2025','WCH2025']
LINE={'100m':'straight100','100mH':'straight100','110mH':'straight110H','200m':'bend200','60m':'indoor60','60mH':'indoor60'}
ORDER={'PR':0,'R1':1,'RP':2,'SF':3,'F':4}

def read_schedule():
    rows=list(csv.DictReader((ROOT/'data/derived/races.csv').open(encoding='utf-8',newline='')))
    result={}
    for r in rows:
        pieces=[int(x)for x in r['sched_start_local'].split(':')];pieces+=[0]*(3-len(pieces));hour,minute,second=pieces;assert 0<=hour<24 and 0<=minute<60 and 0<=second<60
        assert r['race_id']not in result;result[r['race_id']]=(r['date'],3600*hour+60*minute+second,int(r['heat']),r['race_id'])
    return result


def read(path):
    with path.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))

@lru_cache(None)
def interval_ranks(n):
    cumulative=0
    for k in range(n+1):
        cumulative+=math.comb(n,k)
        if cumulative*40>=2**n:return k-1,n-k

def snapshot(values):
    if not values:return 0,math.nan,-math.inf,math.inf
    x=sorted(values);n=len(x);m=statistics.median(x)
    if n<6:return n,m,-math.inf,math.inf
    a,b=interval_ranks(n)
    return n,m,x[a],x[b]

def replay(rows,per_line=False,end_of_day=False,min_starts=25,min_shift=10):
    clock=read_schedule();spans={}
    for r in rows:
        if r['date']:
            c=r['championship'];lo,hi=spans.get(c,(r['date'],r['date']));spans[c]=min(lo,r['date']),max(hi,r['date'])
    valid=lambda r:r['ruling']=='valid' and r['athlete'] and r['date'] and r['rt'] and .1<=float(r['rt'])<=.3
    answer=[];alarm_rows=[];history_differences={}
    for c in TARGET:
        earlier={x for x,(a,b) in spans.items() if b<spans[c][0]}
        history=defaultdict(list)
        for r in rows:
            if r['championship'] in earlier and valid(r):history[r['athlete'],r['event_type']].append(float(r['rt'])*1000)
        means={k:math.fsum(v)/len(v) for k,v in history.items()}
        races=defaultdict(list)
        for r in rows:
            if r['championship']==c:races[r['race_id']].append(r)
        races=sorted(races.values(),key=lambda a:clock[a[0]['race_id']])
        state={};counter=0
        for j,race in enumerate(races):
            first=race[0];scope=LINE[first['event']] if per_line else 'whole'
            st=state.setdefault(scope,{'values':[],'active':False,'snapshot':snapshot([])})
            n,m,lo,hi=st['snapshot'];cut=math.floor(100+m+.5) if st['active'] else 100
            lower=cut+lo-m if st['active'] else 100;upper=cut+hi-m if st['active'] else 100
            for r in race:
                value=float(r['rt'])*1000 if r['rt'] else math.nan
                review=st['active'] and math.isfinite(value) and lower<=value<=upper
                result='review' if review else ('timing flag' if value<cut else 'no timing flag') if math.isfinite(value) else 'no published reading'
                if r['ruling']=='FS' and math.isfinite(value) and value>=100 and not review:result='label-only FS retained'
                answer.append(dict(version='L' if per_line else 'W',championship=c,start_id=r['start_id'],scope=scope,prior_n=n,estimate_ms=m,limit_ms=cut,active=st['active'],outcome=result,review=review,review_low_ms=lower,review_high_ms=upper))
                counter+=1
            for r in race:
                key=r['athlete'],r['event_type']
                if valid(r) and key in means:
                    difference=float(r['rt'])*1000-means[key]
                    st['values'].append(difference);history_differences[r['start_id']]=difference
            day_end=j==len(races)-1 or races[j+1][0]['date']!=first['date']
            update=list(state) if end_of_day and day_end else [scope] if not end_of_day else []
            for scope2 in update:
                st2=state[scope2];st2['snapshot']=snapshot(st2['values']);n,m,lo,hi=st2['snapshot']
                if not st2['active'] and n>=min_starts and abs(m)>min_shift and (lo>0 or hi<0):
                    st2['active']=True;alarm_rows.append(dict(championship=c,scope=scope2,date=first['date'],race_id=first['race_id'],n=n,estimate_ms=m,limit_ms=math.floor(100+m+.5)))
    return answer,alarm_rows,history_differences

def distribution(p,x_ms):
    x=np.asarray(x_ms)/1000;z=(x-p['mu'])/p['sigma'];ratio=p['sigma']/p['tau']
    return ndtr(z)-np.exp(-(x-p['mu'])/p['tau']+ratio*ratio/2)*ndtr(z-ratio)

def main():
    dest=OUT/'checks/prospective';dest.mkdir(parents=True)
    rows=read(ROOT/'data/starts.csv');primary=read(OUT/'prospective/timeline.csv')
    lookup={(r['version'],r['start_id']):r for r in primary}
    differences=[];rounding=[];alarms_all=[];derived=[]
    for line in [False,True]:
        mine,alarms,history=replay(rows,line);alarms_all+=alarms;derived+=mine
        for r in mine:
            p=lookup[r['version'],r['start_id']]
            assert r['prior_n']==int(p['prior_n']) and r['active']==(p['active']=='True')
            if math.isfinite(r['estimate_ms']):assert abs(r['estimate_ms']-float(p['estimate_ms']))<1e-9
            if r['limit_ms']!=float(p['limit_ms']):
                # Exact half-millisecond ties can lie on opposite sides after floating summation.
                assert abs((100+r['estimate_ms'])%1-.5)<1e-9
                rounding.append(dict(version=r['version'],start_id=r['start_id'],independent_limit=r['limit_ms'],primary_limit=float(p['limit_ms'])))
            if r['outcome']!=p['outcome']:differences.append(dict(version=r['version'],start_id=r['start_id'],independent=r['outcome'],primary=p['outcome']))
    # The four named readings and the Tokyo comparison must agree as decisions, not just medians.
    eids={r['start_id'] for r in rows if r['championship']=='WCH2022' and r['ruling']=='FS' and r['rt'] and .09<=float(r['rt'])<.1}
    tids={r['start_id'] for r in rows if r['championship']=='WCH2025'}
    assert not [r for r in differences if r['start_id'] in eids|tids],differences
    day,_,_=replay(rows,end_of_day=True);day_primary={r['start_id']:r for r in read(OUT/'prospective/end_of_day_timeline.csv')}
    assert all(r['outcome']==day_primary[r['start_id']]['outcome'] for r in day if r['start_id'] in eids)
    # Prefix decisions do not change when later starts at the same championship are perturbed.
    perturbed=[dict(r) for r in rows]
    for r in perturbed:
        if r['championship']=='WCH2022' and r['date']>'2022-07-17' and r['ruling']=='valid' and r['rt']:r['rt']='0.250'
    changed,_,_=replay(perturbed)
    before={r['start_id']:r for r in derived if r['version']=='W'}
    early_ids={r['start_id'] for r in rows if r['championship']=='WCH2022' and r['date']<='2022-07-17'}
    assert all(r['outcome']==before[r['start_id']]['outcome'] and r['limit_ms']==before[r['start_id']]['limit_ms'] for r in changed if r['start_id'] in early_ids)
    # Re-integrate current and known-offset expectations using an independent closed-form CDF.
    ref=json.loads((OUT/'model/reference.json').read_text());offset={r['championship']:float(r['offset_ms']) for r in read(OUT/'model/offsets.csv')}
    composition={r['start_id']:float(r['composition_ms']) for r in read(OUT/'impact/tables/field_composition.csv')}
    errors=np.load(OUT/'impact/shared_errors_d.npz')['calibration_error'];order=list(offset)
    detail=read(OUT/'prospective/model_by_championship.csv');integrals=[]
    for c in TARGET:
        current=0.;known=0.;o=offset[c];error=errors[:,order.index(c)]
        for r in rows:
            if r['championship']!=c:continue
            p=ref[r['sex']+'_exgauss']['params'];shift=o+composition[r['start_id']]
            current+=float(distribution(p,100-shift));known+=float(distribution(p,100+o+error-shift).mean())
        for policy,value in [('current',current),('known_offset',known)]:
            source=float(next(r['wrong'] for r in detail if r['championship']==c and r['policy']==policy))
            assert abs(value-source)<1e-8
            integrals.append(dict(championship=c,policy=policy,independent_wrong=value,primary_wrong=source,error=value-source))
    # An unresolved review retaining the original rule has an effective cut
    # equal to 100 ms clipped to the review interval. Check that alternative
    # expression using this reader's independent distribution implementation.
    fallback_checks=[]
    for version in ['W','L']:
        for c in TARGET:
            value=0.
            for r in primary:
                if r['version']!=version or r['championship']!=c:continue
                source=next(x for x in rows if x['start_id']==r['start_id'])
                cut=100.
                if r['active']=='True':cut=max(float(r['review_low_ms']),min(100.,float(r['review_high_ms'])))
                params=ref[source['sex']+'_exgauss']['params']
                value+=float(distribution(params,cut-offset[c]-composition[r['start_id']]))
            benchmark=float(next(r['wrong_current_fallback'] for r in detail if r['championship']==c and r['policy']==version+'_point'))
            assert abs(value-benchmark)<1e-8
            fallback_checks.append(dict(championship=c,version=version,independent_wrong=value,primary_wrong=benchmark,error=value-benchmark))
    with (dest/'independent_current_fallback.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fallback_checks[0].keys(),lineterminator='\n');w.writeheader();w.writerows(fallback_checks)
    summary=read(OUT/'prospective/table_C.csv')
    for r in summary:
        if r['cohort']!='history_9':continue
        fields=[x for x in detail if x['championship'] in TARGET and x['policy']==r['policy']]
        for source,target,scale in [('wrong','wrong_flags_per_championship',1),('early','early_starts_passing_pct',100),('review','reviews_per_championship',1)]:
            value=math.fsum(float(x[source]) for x in fields)/9*scale
            assert abs(value-float(r[target]))<1e-10
    for name,data in [('independent_timeline.csv',derived),('independent_alarms.csv',alarms_all),('independent_integrals.csv',integrals),('floating_tie_differences.csv',rounding),('decision_differences.csv',differences)]:
        with (dest/name).open('x',encoding='utf-8',newline='') as f:
            if data:w=csv.DictWriter(f,data[0].keys(),lineterminator='\n');w.writeheader();w.writerows(data)
            else:f.write('none\n')
    report=dict(passed=True,independent_prefix_decisions=len(derived),four_readings_and_Tokyo_agree=True,end_of_day_Eugene_agrees=True,future_perturbation_start_by_start_passed=True,current_and_known_offset_integrals_checked=18,nine_championship_aggregation_checked=True,current_rule_fallback_integrals_checked=len(fallback_checks),floating_half_ties=len(rounding),other_decision_differences=len(differences),scope='Independent histories, exact binomial intervals, race-atomic point decisions and current/known-offset integrals; online Poisson-bootstrap implementation is not independently duplicated.')
    (dest/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
