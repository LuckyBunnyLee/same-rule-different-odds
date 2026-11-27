"""Conditional rounding replay, written from the stated model and local finals."""
from pathlib import Path
import os,json,hashlib
import numpy as np
import pandas as pd
from scipy.stats import qmc

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
EXCLUDED='WCH2019-110mH-M-F-H1'
SLOPES=(2.5,3.8,5.2)
POWER=18

def simple_probability(time,place,lane,g,kind):
    """Exact support bounds and the one independent-pair special case."""
    pairs=[]
    for i in range(len(place)):
        for j in range(len(place)):
            relevant=(place[i]==1 and place[j]>1) if kind=='winner' else (place[i]<=3 and place[j]>3) if kind=='set' else (place[i]<=3 and place[j]>place[i])
            if not relevant:continue
            delay=g*(lane[i]-lane[j]);margin=time[j]-time[i]
            if delay>margin+10+1e-10:return 1.,'rounding bound'
            if delay>max(0.,margin-10)+1e-10:pairs.append((i,j,delay,margin))
    if not pairs:return 0.,'rounding bound'
    if len(pairs)==1:
        i,j,delay,margin=pairs[0]
        if time[i]!=time[j] and sum(time==time[i])==sum(time==time[j])==1:
            x=(delay-margin)/10
            value=0. if x<=-1 else .5*(x+1)**2 if x<0 else 1-.5*(1-x)**2 if x<1 else 1.
            return float(value),'exact two-uniform integral'
        if time[i]==time[j] and sum(time==time[i])==2 and place[i]!=place[j]:
            value=1-(1-np.clip(delay/10,0,1))**2
            return float(value),'exact conditional two-order-statistic integral'
    return None,'Sobol conditional integration'

def events(values,place):
    order=np.argsort(values,axis=1,kind='stable');m=int((place<=3).sum())
    return dict(winner=order[:,0]!=int(np.flatnonzero(place==1)[0]),
                order=np.any(place[order[:,:m]]!=np.sort(place[place<=3])[None,:],axis=1),
                set=np.any(place[order[:,:m]]>3,axis=1))

def draws(time,place,key):
    n=len(time);seed=int.from_bytes(hashlib.sha256(('conditional-medals|'+key).encode()).digest()[:4],'little')
    u=qmc.Sobol(2*n,scramble=True,seed=seed).random_base2(POWER)
    result=np.empty((len(u),n))
    for t in np.unique(time):
        ix=np.flatnonzero(time==t);ix=ix[np.argsort(place[ix],kind='stable')]
        ordered=np.sort(t-10*u[:,ix],axis=1)
        for p in np.unique(place[ix]):
            positions=np.flatnonzero(place[ix]==p);target=ix[positions]
            block=ordered[:,positions]
            if len(target)>1:
                permutation=np.argsort(u[:,n+target],axis=1)
                block=np.take_along_axis(block,permutation,axis=1)
            result[:,target]=block
    assert not any(v.any() for v in events(result,place).values())
    return result

def main():
    dest=OUT/'medals';dest.mkdir()
    needed=['race_id','comp','year','event','sex','round','lane','result','place','status']
    allmarks=pd.read_csv(ROOT/'data/wind/marks.csv',usecols=needed,keep_default_na=False)
    d=allmarks[allmarks.comp.isin(['WCH','OG'])&allmarks['round'].eq('F')&allmarks.status.eq('OK')].copy()
    d['time_cs']=np.rint(pd.to_numeric(d.result)*100).astype(int);d['place']=pd.to_numeric(d.place).astype(int);d['lane']=pd.to_numeric(d.lane).astype(int)
    assert d.race_id.nunique()==48 and d.groupby(['comp','year']).ngroups==8 and d[['place','lane','time_cs']].notna().all().all()
    d=d.sort_values(['race_id','place','lane']).reset_index(drop=True)
    sanity=[]
    for race,z in d.groupby('race_id',sort=True):
        bronze=z[z.place.eq(3)].time_cs.max();nexttime=z[z.place.gt(3)].iloc[0].time_cs
        sanity.append(dict(race_id=race,gap_ms=int((nexttime-bronze)*10),excluded_appeal=race==EXCLUDED))
    gaps=pd.DataFrame(sanity);valid=gaps[~gaps.excluded_appeal]
    assert gaps.gap_ms.median()==40 and valid.gap_ms.median()==40 and ((valid.gap_ms>=0)&(valid.gap_ms<28)).sum()==12
    gaps.to_csv(dest/'sanity_gaps.csv',index=False,lineterminator='\n')
    sorted_gaps=[int((np.sort(z.time_cs.to_numpy())[3]-np.sort(z.time_cs.to_numpy())[2])*10) for _,z in d.groupby('race_id')]
    assert sum(x<28 for x in sorted_gaps)==12
    sanity_result=dict(all_finals=48,championships=8,median_all_ms=float(gaps.gap_ms.median()),time_sorted_gaps_under_28_all=sum(x<28 for x in sorted_gaps),signed_gaps_under_28_all=int(gaps.gap_ms.lt(28).sum()),non_appeal_finals=len(valid),non_appeal_gaps_under_28=int(valid.gap_ms.lt(28).sum()),excluded=EXCLUDED,appeal_gap_ms=int(gaps[gaps.excluded_appeal].iloc[0].gap_ms))
    (dest/'sanity.json').write_text(json.dumps(sanity_result,indent=2)+'\n',encoding='utf-8')
    straight=d[d.event.isin(['100m','100mH','110mH'])&d.race_id.ne(EXCLUDED)].copy()
    assert straight.race_id.nunique()==31
    straight[['race_id','comp','year','event','sex','place','lane','time_cs']].to_csv(dest/'finals.csv',index=False,lineterminator='\n')
    probabilities=[]
    for race,z in straight.groupby('race_id',sort=True):
        time=z.time_cs.to_numpy()*10;place=z.place.to_numpy();lane=z.lane.to_numpy()
        assert np.all(np.diff(time)>=0) and np.sum(place==1)==1
        values=draws(time,place,race)
        for g in SLOPES:
            simulated=events(values+g*lane[None,:],place)
            deterministic=events((time+g*lane)[None,:],place)
            row=dict(race_id=race,comp=z.iloc[0].comp,year=int(z.iloc[0].year),event=z.iloc[0].event,sex=z.iloc[0].sex,g_ms=g,draws=len(values),medal_recipients=int((place<=3).sum()))
            for kind,event in simulated.items():
                value,method=simple_probability(time,place,lane,g,kind)
                row['p_'+kind]=float(event.mean()) if value is None else value
                row['method_'+kind]=method
                row['det_'+kind]=int(deterministic[kind][0])
            probabilities.append(row)
        print('Replayed '+race,flush=True)
    probabilities=pd.DataFrame(probabilities);probabilities.to_csv(dest/'per_final.csv',index=False,lineterminator='\n')
    summary=[]
    for g,z in probabilities.groupby('g_ms'):
        row=dict(g_ms=g,finals=len(z))
        for kind in ['winner','order','set']:
            row.update({f'expected_{kind}':float(z['p_'+kind].sum()),f'p50_{kind}':int(z['p_'+kind].ge(.5-1e-12).sum()),f'p95_{kind}':int(z['p_'+kind].ge(.95-1e-12).sum()),f'det_{kind}':int(z['det_'+kind].sum())})
        summary.append(row)
    summary=pd.DataFrame(summary);summary.to_csv(dest/'summary.csv',index=False,lineterminator='\n')
    probabilities[probabilities.g_ms.eq(3.8)&(probabilities.p_winner.ge(.5-1e-12)|probabilities.p_order.ge(.5-1e-12))].to_csv(dest/'cases.csv',index=False,lineterminator='\n')
    olympic=d[d.comp.eq('OG')&d.year.eq(2024)&d.event.eq('100m')&d.sex.eq('M')].sort_values('place').iloc[:2]
    winning=d[d.comp.eq('WCH')&d.year.eq(2022)&d.event.eq('200m')&d.sex.eq('M')&d.place.eq(1)].iloc[0]
    lines=pd.read_csv(OUT/'lanes/start_line_comparison.csv');line=lines[lines.championship.eq('WCH2022')&lines.line.eq('200m_stagger')].iloc[0]
    facts=dict(straight_finals=31,outdoor_championships=8,excluded_finals=1,rounding_seconds=.01,olympic_first_lane=int(olympic.iloc[0].lane),olympic_second_lane=int(olympic.iloc[1].lane),lane_difference=int(olympic.iloc[0].lane-olympic.iloc[1].lane),delay_ms=float((olympic.iloc[0].lane-olympic.iloc[1].lane)*3.8),winning_200m_seconds=float(winning.time_cs/100),start_line_fast_ms=float(-line.difference_ms),conditional_winner_change_certain=bool(probabilities[probabilities.race_id.eq('OG2024-100m-M-F-H1')&probabilities.g_ms.eq(3.8)].iloc[0].p_winner==1))
    (dest/'facts.json').write_text(json.dumps(facts,indent=2)+'\n',encoding='utf-8')
    metrics=[]
    def add(key,value,source):metrics.append(dict(metric='medals_'+key,value=float(value),source=source,scope='conditional rounded-time medal replay'))
    for key,value in facts.items():add(key,value,'medals/facts.json#'+key)
    central=summary[summary.g_ms.eq(3.8)].iloc[0]
    add('expected_winner_floor',np.floor(central.expected_winner),'medals/summary.csv#3.8/floor-expected-winner')
    add('expected_winner_ceiling',np.ceil(central.expected_winner),'medals/summary.csv#3.8/ceiling-expected-winner')
    add('certain_winner_changes',int(probabilities[probabilities.g_ms.eq(3.8)].p_winner.eq(1).sum()),'medals/per_final.csv#3.8/probability-one')
    for label,g in [('low',2.5),('central',3.8),('high',5.2)]:add('slope_'+label,g,'src/medals.py#SLOPES')
    add('probability_threshold',.5,'medals/summary.csv#p50-definition')
    for r in summary.to_dict('records'):
        for kind in ['winner','order','set']:
            for prefix in ['expected','p50','p95','det']:add(str(r['g_ms']).replace('.','_')+'_'+prefix+'_'+kind,r[prefix+'_'+kind],'medals/summary.csv#'+str(r['g_ms']))
    for kind in ['winner','order']:
        add('range_p50_'+kind+'_min',summary['p50_'+kind].min(),'medals/summary.csv#scenario-min')
        add('range_p50_'+kind+'_max',summary['p50_'+kind].max(),'medals/summary.csv#scenario-max')
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False,lineterminator='\n')
    print(summary.to_json(orient='records'),flush=True)
if __name__=='__main__':main()
