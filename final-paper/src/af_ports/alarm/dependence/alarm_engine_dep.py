from pathlib import Path
import os,json,csv,math,hashlib,time
import numpy as np
import pandas as pd
from scipy import stats,special
from numba import njit,prange,set_num_threads

ROOT=Path(__file__).resolve().parent.parent
def load_json(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def save_json(path,obj):
    with Path(path).open('x',encoding='utf-8') as f:json.dump(obj,f,indent=2,allow_nan=False);f.write('\n')
def save_csv(path,rows,columns=None):
    frame=rows if isinstance(rows,pd.DataFrame) else pd.DataFrame(rows,columns=columns)
    if 'row_id' not in frame:frame.insert(0,'row_id',[f'R{i:06}' for i in range(1,len(frame)+1)])
    with Path(path).open('x',encoding='utf-8',newline='') as f:frame.to_csv(f,index=False,lineterminator='\n')
    return frame
def save_npz(path,**arrays):
    with Path(path).open('xb') as f:np.savez_compressed(f,**arrays)
def intervals(frame,count,denominator=20000,prefix='alarm'):
    k=frame[count].to_numpy(dtype=int);n=denominator
    lo=np.where(k==0,0,special.betaincinv(np.maximum(k,1),n-k+1,.025));hi=np.where(k==n,1,special.betaincinv(k+1,np.maximum(n-k,1),.975))
    frame[prefix+'_p']=k/n;frame[prefix+'_lo']=lo;frame[prefix+'_hi']=hi
    frame[prefix+'_lo_4dp']=[f'{x:.4f}' for x in lo];frame[prefix+'_hi_4dp']=[f'{x:.4f}' for x in hi]
    return frame

@njit
def bit_value(tree,rank):
    size=len(tree)-1;idx=0;step=1
    while step*2<=size:step*=2
    while step:
        nxt=idx+step
        if nxt<=size and tree[nxt]<rank:rank-=tree[nxt];idx=nxt
        step//=2
    return idx

@njit(parallel=True)
def prefix_statistics(codes,levels,cumulative,ranks):
    B=codes.shape[0];R=len(cumulative);result=np.empty((B,R,5),np.float64)
    for b in prange(B):
        tree=np.zeros(len(levels)+1,np.int32);used=0
        for r in range(R):
            n=cumulative[r]
            while used<n:
                idx=codes[b,used]+1
                while idx<len(tree):tree[idx]+=1;idx+=idx&-idx
                used+=1
            if n:
                k=(n+1)//2;other=n//2+1
                result[b,r,0]=(levels[bit_value(tree,k)]+levels[bit_value(tree,other)])/2
            else:result[b,r,0]=np.nan
            for c in range(2):
                a=ranks[c,r,0];z=ranks[c,r,1]
                if a<1:result[b,r,1+2*c]=-np.inf;result[b,r,2+2*c]=np.inf
                else:result[b,r,1+2*c]=levels[bit_value(tree,a)];result[b,r,2+2*c]=levels[bit_value(tree,z)]
    return result

@njit(parallel=True)
def first_alarms(prefix,cumulative,minimum,threshold,confidence,shifts):
    B,R,_=prefix.shape;S=len(minimum);D=len(shifts);out=np.full((B,S,D),-1,np.int16)
    for b in prange(B):
        for s in range(S):
            c=confidence[s]
            for d in range(D):
                shift=shifts[d]
                for r in range(R):
                    if cumulative[r]<minimum[s]:continue
                    m=prefix[b,r,0]+shift;lo=prefix[b,r,1+2*c]+shift;hi=prefix[b,r,2+2*c]+shift
                    if abs(m)>threshold[s] and (lo>0 or hi<0):out[b,s,d]=r;break
    return out

def read_design():
    cfg=load_json(ROOT/'CONFIG.json');src=Path(os.environ['AF_REPRO_OUTPUT'])
    timeline=pd.read_csv(src/'prospective/timeline.csv');timeline['_source_row']=np.arange(1,len(timeline)+1);timeline=timeline[timeline.version.eq('L')].copy()
    lines=[];race_rows=[]
    for champ in cfg['championships']:
        for line,z in timeline[timeline.championship.eq(champ)].groupby('line',sort=True):
            races=[]
            for rid,g in z.sort_values('start_order').groupby('race_id',sort=False):
                races.append(dict(race_id=rid,date=g.date.iloc[0],timetable_no=int(g.timetable_no.iloc[0]),all_starts=len(g),diffs=g.difference_ms.dropna().to_numpy(float),athletes=g.loc[g.difference_ms.notna(),'athlete'].astype(str).tolist(),returning_source_rows=g.loc[g.difference_ms.notna(),'_source_row'].astype(int).tolist(),start_ids=g.start_id.tolist()))
            races.sort(key=lambda r:r['timetable_no']);values=np.concatenate([r['diffs'] for r in races]);center=float(np.median(values)) if len(values) else 0.
            idx=len(lines);name=f'L{idx+1:02}';first=races[0]['date'];counts=np.array([len(r['diffs']) for r in races],np.int64)
            item=dict(line_id=name,index=idx,championship=champ,line=line,races=races,values=values,center=center,cumulative=counts.cumsum(),counts=counts,first_day=first,first_day_last=max(i for i,r in enumerate(races) if r['date']==first))
            lines.append(item)
            for r in races:race_rows.append(dict(line_id=name,championship=champ,line=line,race_id=r['race_id'],date=r['date'],timetable_no=r['timetable_no'],all_starts=r['all_starts'],returning_starts=len(r['diffs'])))
    return cfg,lines,race_rows

def rank_table(cumulative):
    ranks=np.full((2,len(cumulative),2),-1,np.int64)
    for c,alpha in enumerate([.05,.01]):
        for r,n in enumerate(cumulative):
            if n<6:continue
            k=int(stats.binom.ppf(alpha/2,n,.5))
            if k>0:ranks[c,r]=[k,n-k+1]
    return ranks

def pooled_blocks(lines):
    by_count={};values=[]
    for item in lines:
        for r in item['races']:
            if len(r['diffs']):by_count.setdefault(len(r['diffs']),[]).append(r['diffs']-item['center']);values.extend(r['diffs']-item['center'])
    levels=np.unique(values);blocks={k:np.searchsorted(levels,np.array(v)).astype(np.int32) for k,v in by_count.items()}
    return levels,blocks

def target_pool_center(item,levels,blocks):
    weights=np.zeros(len(levels))
    for k,count in zip(*np.unique(item['counts'],return_counts=True)):
        if not k:continue
        ix=blocks[int(k)];weights+=np.bincount(ix.ravel(),minlength=len(levels))*count/len(ix)
    total=weights.sum()
    if total==0:return 0.
    cs=weights.cumsum();left=int(np.searchsorted(cs,total/2,side='left'));right=int(np.searchsorted(cs,total/2,side='right'))
    return float((levels[left]+levels[min(right,len(levels)-1)])/2)

def summarize_case(item,prefix,first,settings,shifts,scheme):
    B=first.shape[0];rows=[];cumulative=item['cumulative'];all_cumulative=np.cumsum([r['all_starts'] for r in item['races']]);rep=np.arange(B)
    for s,setting in settings.iterrows():
        for d,shift in enumerate(shifts):
            ix=first[:,s,d];fired=ix>=0;mask=ix[fired];est=prefix[rep[fired],mask,0]+shift
            rows.append(dict(scheme=scheme,setting=setting.setting,N=int(setting.N),T=int(setting['T']),confidence=float(setting.confidence),shift_ms=float(shift),line_id=item['line_id'],championship=item['championship'],line=item['line'],replications=B,alarm_count=int(fired.sum()),day1_count=int(((ix>=0)&(ix<=item['first_day_last'])).sum()),median_abs_at_alarm_ms=float(np.median(abs(est))) if fired.any() else np.nan,median_returning_starts_at_alarm=float(np.median(cumulative[mask])) if fired.any() else np.nan,median_all_starts_at_alarm=float(np.median(all_cumulative[mask])) if fired.any() else np.nan,median_line_races_at_alarm=float(np.median(mask+1)) if fired.any() else np.nan,median_meet_race_ordinal_at_alarm=float(np.median([item['races'][i]['timetable_no'] for i in mask])) if fired.any() else np.nan))
    return rows

def simulate(output):
    output=Path(output);cfg,lines,race_rows=read_design();B=cfg['replications'];settings=pd.read_csv(ROOT/'settings.csv');S=len(settings);shifts=np.array(cfg['shifts_ms'],float)
    set_num_threads(cfg['numba_threads']);cache=output/'prefixes';cache.mkdir();allrows=[];champ_rows=[];design=[];timing=[];pool_levels,blocks=pooled_blocks(lines)
    save_csv(output/'race-design.csv',race_rows)
    save_csv(output/'donor-blocks.csv',[dict(returning_starts=k,donor_races=len(v),donor_starts=v.size,unique_values=len(np.unique(v)),median_residual_ms=float(np.median(pool_levels[v]))) for k,v in sorted(blocks.items())])
    for scheme_index,scheme in enumerate(cfg['schemes']):
        for champ in cfg['championships']:
            union=np.zeros((B,S,len(shifts)),bool);alarm_counts=np.zeros_like(union,dtype=np.int16)
            for item in [x for x in lines if x['championship']==champ]:
                start=time.monotonic();rng=np.random.Generator(np.random.PCG64DXSM(np.random.SeedSequence([cfg['seed'],scheme_index,item['index']])));n=len(item['values'])
                if scheme_index==0:
                    vals=item['values']-item['center'];levels=np.unique(vals);lookup=np.searchsorted(levels,vals).astype(np.int32)
                    permutations=rng.permuted(np.broadcast_to(np.arange(n,dtype=np.int32),(B,n)),axis=1);codes=lookup[permutations];recenter=0.
                else:
                    recenter=target_pool_center(item,pool_levels,blocks);levels=pool_levels-recenter;codes=np.empty((B,n),np.int32);pos=0
                    for k in item['counts']:
                        if k:
                            source=blocks[int(k)];selected=rng.integers(0,len(source),size=B);codes[:,pos:pos+k]=source[selected];pos+=k
                prefix=prefix_statistics(codes,levels,item['cumulative'],rank_table(item['cumulative']))
                first=first_alarms(prefix,item['cumulative'],settings.N.to_numpy(np.int64),settings['T'].to_numpy(float),(settings.confidence.to_numpy()>.97).astype(np.int64),shifts)
                union|=first>=0;alarm_counts+=(first>=0)
                rows=summarize_case(item,prefix,first,settings,shifts,scheme);allrows.extend(rows)
                save_npz(cache/(scheme+'-'+item['line_id']+'.npz'),prefix=prefix,first=first,cumulative=item['cumulative'],shifts=shifts)
                design.append(dict(scheme=scheme,line_id=item['line_id'],championship=champ,line=item['line'],returning_starts=n,races=len(item['races']),all_starts=sum(r['all_starts'] for r in item['races']),first_day=item['first_day'],first_day_returning_starts=int(item['cumulative'][item['first_day_last']]),own_final_median_ms=item['center'],pooled_target_recenter_ms=recenter,seed_components=f"{cfg['seed']};{scheme_index};{item['index']}"))
                timing.append(dict(scheme=scheme,line_id=item['line_id'],seconds=time.monotonic()-start))
                print(scheme,item['line_id'],champ,item['line'],n,'starts',f"{timing[-1]['seconds']:.2f}s",flush=True)
            for s,setting in settings.iterrows():
                for d,shift in enumerate(shifts):champ_rows.append(dict(scheme=scheme,setting=setting.setting,N=int(setting.N),T=int(setting['T']),confidence=float(setting.confidence),shift_ms=float(shift),championship=champ,replications=B,alarm_count=int(union[:,s,d].sum()),expected_alarm_lines=float(alarm_counts[:,s,d].mean())))
    line_frame=pd.DataFrame(allrows);intervals(line_frame,'alarm_count',B,'alarm');intervals(line_frame,'day1_count',B,'day1')
    champ_frame=pd.DataFrame(champ_rows);intervals(champ_frame,'alarm_count',B,'any_alarm')
    save_csv(output/'line-results.csv',line_frame);save_csv(output/'championship-results.csv',champ_frame);save_csv(output/'line-design.csv',design);save_csv(output/'timing.csv',timing)
    save_json(output/'simulation-status.json',dict(passed=True,replications=B,lines=len(lines),schemes=len(cfg['schemes']),settings=S,shifts=len(shifts),seed=cfg['seed']))
    return cfg,lines
