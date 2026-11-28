"""Dependence: create-only simulations using the baseline alarm kernels.
Run baseline first; new schemes require successful baseline reproduction.
"""
from pathlib import Path
import os, sys, json, hashlib, importlib.util, time
HERE=Path(__file__).resolve().parent
os.environ['PYTHONDONTWRITEBYTECODE']='1'
for key in ('TEMP','TMP','TMPDIR','MPLCONFIGDIR','NUMBA_CACHE_DIR'):
    os.environ[key]=str(HERE)
import numpy as np
import pandas as pd
from scipy import stats
spec=importlib.util.spec_from_file_location('alarm_engine_dep',HERE/'alarm_engine_dep.py')
eng=importlib.util.module_from_spec(spec);spec.loader.exec_module(eng)
SOURCE=HERE.parent
OLD=SOURCE/'results'
B=20000
SETTINGS=pd.DataFrame([dict(setting='C95_N025_T10',N=25,T=10,confidence=.95),
                       dict(setting='C95_N015_T15',N=15,T=15,confidence=.95)])
SHIFTS=np.array([0.,-15.,15.,-20.,20.])

def cp(k,n):
    return (0. if k==0 else float(stats.beta.ppf(.025,k,n-k+1)),
            1. if k==n else float(stats.beta.ppf(.975,k+1,n-k)))

def add_ids(rows):
    frame=pd.DataFrame(rows)
    frame.insert(0,'row_id',[f'R{i:06d}' for i in range(1,len(frame)+1)])
    return frame

def csv(out,name,rows):
    frame=add_ids(rows) if not isinstance(rows,pd.DataFrame) else rows
    with (out/name).open('x',encoding='utf-8',newline='') as h:frame.to_csv(h,index=False)
    return frame

def js(out,name,obj):
    with (out/name).open('x',encoding='utf-8') as h:json.dump(obj,h,indent=2,allow_nan=False)

def attach_groups(lines):
    pool={};audit=[];source_rows=[]
    for item in lines:
        keys=[];rows=[]
        for race in item['races']:
            keys.extend(race['athletes']);rows.extend(race['returning_source_rows'])
        assert len(keys)==len(item['values']) and len(rows)==len(keys)
        groups={}
        for j,key in enumerate(keys):groups.setdefault(key,[]).append(j)
        item['athlete_positions']=[np.array(x,dtype=np.int64) for x in groups.values()]
        item['timeline_rows']=rows
        item['centered']=item['values']-item['center']
        for g,pos in enumerate(item['athlete_positions']):
            block=item['centered'][pos]
            pool.setdefault(len(pos),[]).append(block)
            audit.append(dict(line_id=item['line_id'],championship=item['championship'],
                line=item['line'],cluster_index=g+1,starts=len(pos),
                sum_ms=float(block.sum()),sum_squares_ms2=float((block**2).sum()),
                mean_ms=float(block.mean()),timeline_data_rows=';'.join(str(rows[j]) for j in pos)))
        source_rows.extend(rows)
    return {n:np.asarray(x) for n,x in pool.items()},audit

def get_codes(item,scheme_index,rng,pool_levels,race_blocks,athlete_pool):
    n=len(item['values'])
    if scheme_index==0:
        vals=item['centered'];levels=np.unique(vals)
        lookup=np.searchsorted(levels,vals).astype(np.int32)
        perms=rng.permuted(np.broadcast_to(np.arange(n,dtype=np.int32),(B,n)),axis=1)
        return lookup[perms],levels
    if scheme_index==1:
        codes=np.empty((B,n),np.int32);pos=0
        for k in item['counts']:
            if k:
                source=race_blocks[int(k)]
                selected=rng.integers(0,len(source),size=B)
                codes[:,pos:pos+k]=source[selected];pos+=k
        return codes,pool_levels  # literal primary baseline scheme, no target recentering
    if scheme_index==2:
        vals=item['centered'];levels=np.unique(np.r_[vals,-vals])
        positive=np.searchsorted(levels,vals).astype(np.int32)
        negative=np.searchsorted(levels,-vals).astype(np.int32)
        codes=np.empty((B,n),np.int32)
        for pos in item['athlete_positions']:
            sign=rng.integers(0,2,size=B,dtype=np.int8)
            codes[:,pos]=np.where(sign[:,None]==1,positive[pos],negative[pos])
        return codes,levels
    levels=np.unique(np.concatenate([x.ravel() for x in athlete_pool.values()]))
    codes=np.empty((B,n),np.int32)
    for pos in item['athlete_positions']:
        source=athlete_pool[len(pos)]
        selected=rng.integers(0,len(source),size=B)
        codes[:,pos]=np.searchsorted(levels,source[selected]).astype(np.int32)
    return codes,levels

def check_kernel(item,codes,levels,prefix,first,correction=0.):
    tested=0
    for b in (0,1,17,19999):
        direct=np.full((2,len(SHIFTS)),-1,dtype=int)
        for r,n in enumerate(item['cumulative']):
            a=np.sort(levels[codes[b,:n]])
            if n:
                assert abs(float(np.median(a))+correction-prefix[b,r,0])<1e-10
            for s,setting in SETTINGS.iterrows():
                if n<setting.N:continue
                k=int(stats.binom.ppf(.025,int(n),.5))
                if k<=0:continue
                for d,shift in enumerate(SHIFTS):
                    active=(abs(float(np.median(a))+correction+shift)>setting['T'] and
                            (a[k-1]+correction+shift>0 or a[n-k]+correction+shift<0))
                    if active and direct[s,d]<0:direct[s,d]=r
                    tested+=1
        assert np.array_equal(direct,first[b])
    return tested

def run(mode):
    out=HERE/('baseline-003' if mode=='baseline' else 'dependence-001')
    if mode!='baseline':
        assert json.loads((HERE/'baseline-003/reproduction.json').read_text())['pass']
    out.mkdir(exist_ok=False)
    cfg,lines,race_rows=eng.read_design()
    assert cfg['replications']==B and len(lines)==23
    athlete_pool,cluster_audit=attach_groups(lines)
    eng.set_num_threads(cfg['numba_threads'])
    pool_levels,race_blocks=eng.pooled_blocks(lines)
    serialized_centers=pd.read_csv(OLD/'line-design.csv')
    serialized_centers=serialized_centers[serialized_centers.scheme.eq('pooled_whole_race')].set_index('line_id').pooled_target_recenter_ms.to_dict()
    csv(out,'cluster-design.csv',cluster_audit)
    csv(out,'race-design.csv',race_rows)
    csv(out,'donor-strata.csv',[dict(starts=n,donor_athlete_line_blocks=len(x),
        donor_readings=x.size,median_ms=float(np.median(x)),mean_ms=float(x.mean()),
        handling='exact count; with replacement; no fallback',fewer_than_ten=len(x)<10)
        for n,x in sorted(athlete_pool.items())])
    # Source rows and RNG components saved for every line, without athlete names.
    csv(out,'line-design.csv',[dict(line_id=x['line_id'],index=x['index'],
        championship=x['championship'],line=x['line'],returning_starts=len(x['values']),
        athlete_line_clusters=len(x['athlete_positions']),races=len(x['races']),
        first_day=x['first_day'],first_day_last_race=x['first_day_last'],
        first_day_returning_starts=int(x['cumulative'][x['first_day_last']]),
        source_center_ms=x['center'],timeline_data_rows=';'.join(map(str,x['timeline_rows']))) for x in lines])
    names=['own_permutation','pooled_whole_race','athlete_sign_flip','donor_athlete_blocks']
    scheme_indices=[0,1] if mode=='baseline' else [2,3]
    line_rows=[];champ_rows=[];average_rows=[];summary_rows=[];times=[]
    tested=0
    for scheme_index in scheme_indices:
        scheme=names[scheme_index];all_any=[];all_detection=[]
        for champ in cfg['championships']:
            union=np.zeros((B,2,len(SHIFTS)),bool)
            detection=np.zeros((B,2,len(SHIFTS)),float)
            meet_lines=[x for x in lines if x['championship']==champ]
            for item in meet_lines:
                start=time.monotonic()
                rng=np.random.Generator(np.random.PCG64DXSM(np.random.SeedSequence([cfg['seed'],scheme_index,item['index']])))
                codes,levels=get_codes(item,scheme_index,rng,pool_levels,race_blocks,athlete_pool)
                correction=eng.target_pool_center(item,pool_levels,race_blocks) if scheme_index==1 else 0.
                # Preserve baseline's exact subtract-then-add arithmetic at strict boundaries.
                levels=levels-correction
                correction=float(serialized_centers[item['line_id']]) if scheme_index==1 else 0.
                if mode=='baseline':
                    folder='prefixes-c' if scheme_index==1 else 'prefixes'
                    with np.load(OLD/folder/(scheme+'-'+item['line_id']+'.npz')) as cached:prefix=cached['prefix']
                else:
                    prefix=eng.prefix_statistics(codes,levels,item['cumulative'],eng.rank_table(item['cumulative']))
                    prefix+=correction
                first=eng.first_alarms(prefix,item['cumulative'],SETTINGS.N.to_numpy(np.int64),
                    SETTINGS['T'].to_numpy(float),np.zeros(2,np.int64),SHIFTS)
                tested+=check_kernel(item,codes,levels,prefix,first,correction)
                if scheme_index==2:
                    for pos in item['athlete_positions']:
                        z=levels[codes[:3,pos]];base=item['centered'][pos]
                        assert all(np.allclose(row,base) or np.allclose(row,-base) for row in z)
                if scheme_index==3:
                    for pos in item['athlete_positions']:
                        for row in levels[codes[:3,pos]]:
                            assert np.any(np.all(np.isclose(athlete_pool[len(pos)],row),axis=1))
                union|=first>=0
                onday=(first>=0)&(first<=item['first_day_last'])
                detection+=onday/len(meet_lines)
                for s,setting in SETTINGS.iterrows():
                    for d,shift in enumerate(SHIFTS):
                        k=int((first[:,s,d]>=0).sum());day=int(onday[:,s,d].sum())
                        lo,hi=cp(k,B);dl,dh=cp(day,B)
                        line_rows.append(dict(scheme=scheme,setting=setting.setting,
                            line_id=item['line_id'],championship=champ,line=item['line'],
                            shift_ms=shift,replications=B,alarm_count=k,alarm_p=k/B,
                            alarm_lo=lo,alarm_hi=hi,day1_count=day,day1_p=day/B,
                            day1_lo=dl,day1_hi=dh,seed=cfg['seed'],scheme_index=scheme_index,
                            line_index=item['index']))
                with (out/(scheme+'-'+item['line_id']+'-first.npz')).open('xb') as h:
                    np.savez_compressed(h,first=first,shifts=SHIFTS)
                elapsed=time.monotonic()-start
                times.append(dict(scheme=scheme,line_id=item['line_id'],seconds=elapsed))
                print(mode,scheme,item['line_id'],champ,item['line'],f'{elapsed:.2f}s',flush=True)
            all_any.append(union);all_detection.append(detection)
            for s,setting in SETTINGS.iterrows():
                for d,shift in enumerate(SHIFTS):
                    k=int(union[:,s,d].sum());lo,hi=cp(k,B)
                    day=detection[:,s,d];se=float(day.std(ddof=1)/np.sqrt(B));mean=float(day.mean())
                    champ_rows.append(dict(scheme=scheme,setting=setting.setting,championship=champ,
                        shift_ms=shift,replications=B,any_alarm_count=k,any_alarm_p=k/B,
                        any_alarm_lo=lo,any_alarm_hi=hi,day1_equal_line_mean=mean,
                        day1_mc_lo=max(0,mean-1.96*se),day1_mc_hi=min(1,mean+1.96*se)))
        for s,setting in SETTINGS.iterrows():
            for d,shift in enumerate(SHIFTS):
                per=np.array([x[:,s,d].mean() for x in all_any])
                mean=float(per.mean());se=float(np.sqrt(np.sum(per*(1-per)/B))/9)
                # Each championship simulated independently; keep unequal line counts out of weights.
                dm=float(np.mean([x[:,s,d].mean() for x in all_detection]))
                ds=float(np.sqrt(sum(x[:,s,d].var(ddof=1)/B for x in all_detection))/9)
                average_rows.append(dict(scheme=scheme,setting=setting.setting,shift_ms=shift,
                    championships=9,replications_per_championship=B,mean_any_alarm_p=mean,
                    mean_any_alarm_mc_lo=max(0,mean-1.96*se),mean_any_alarm_mc_hi=min(1,mean+1.96*se),
                    day1_equal_champ_equal_line_mean=dm,day1_mc_lo=max(0,dm-1.96*ds),day1_mc_hi=min(1,dm+1.96*ds)))
                if shift==0:
                    worst=int(np.argmax(per));lo,hi=cp(int(all_any[worst][:,s,d].sum()),B)
                    summary_rows.append(dict(scheme=scheme,setting=setting.setting,N=int(setting.N),
                        T_ms=int(setting['T']),confidence=.95,mean_probability=mean,
                        mean_mc_lo=max(0,mean-1.96*se),mean_mc_hi=min(1,mean+1.96*se),
                        worst_championship=cfg['championships'][worst],worst_probability=float(per[worst]),
                        worst_mc_lo=lo,worst_mc_hi=hi))
    csv(out,'line-results.csv',line_rows)
    csv(out,'championship-results.csv',champ_rows)
    csv(out,'averages.csv',average_rows)
    csv(out,'summary.csv',summary_rows)
    csv(out,'timing.csv',times)
    js(out,'validation.json',dict(passed=True,kernel_decisions_checked=tested,
        athlete_block_checks='passed' if mode!='baseline' else 'not applicable',
        draws_per_line=B,lines=len(lines),race_count=len(race_rows),
        returning_starts=sum(len(x['values']) for x in lines)))
    if mode=='baseline':
        old=pd.read_csv(OLD/'championship-results-c.csv')
        new=pd.DataFrame(champ_rows)
        old=old[(old.shift_ms==0)&old.setting.isin(SETTINGS.setting)]
        own=new[new.shift_ms==0].merge(old,on=['scheme','setting','championship','shift_ms'])
        assert len(own)==36
        assert np.all(own.any_alarm_count==own.alarm_count)
        printed=[x for x in summary_rows if x['setting']=='C95_N025_T10']
        js(out,'reproduction.json',{'pass':True,'matched_null_cells':len(own),
            'printed_means_percent':{x['scheme']:100*x['mean_probability'] for x in printed},
            'seed':cfg['seed'],'replications':B,'exact_match_to_stored_counts':True})
        print('BASELINE REPRODUCTION PASS',flush=True)
    return out

if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1] in ('baseline','new')
    run(sys.argv[1])
