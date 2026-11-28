"""Create-only dependence summaries, ICC, record check and final Dependence report."""
from pathlib import Path
import os,json,hashlib,importlib.util
HERE=Path(__file__).resolve().parent
os.environ['PYTHONDONTWRITEBYTECODE']='1'
for k in ('TEMP','TMP','TMPDIR','MPLCONFIGDIR','NUMBA_CACHE_DIR'):os.environ[k]=str(HERE)
import numpy as np
import pandas as pd
from scipy import stats
spec=importlib.util.spec_from_file_location('runner',HERE/'run_alarm_dep-c.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
OUT=HERE/'report-001';OUT.mkdir(exist_ok=False)
SOURCE=m.SOURCE;OLD=m.OLD
reads=[]
def read(path):
    reads.append(str(path))
    return pd.read_csv(path)
def save(name,rows):return m.csv(OUT,name,rows)
def savejs(name,obj):return m.js(OUT,name,obj)
def ranges(values):
    vals=sorted(set(int(x) for x in values))
    if not vals:return 'none'
    result=[];a=b=vals[0]
    for x in vals[1:]:
        if x==b+1:b=x
        else:result.append(str(a) if a==b else f'{a}-{b}');a=b=x
    result.append(str(a) if a==b else f'{a}-{b}')
    return ', '.join(result)
def table(head,rows):
    return '\n'.join(['| '+' | '.join(head)+' |','| '+' | '.join(['---']*len(head))+' |']+
                     ['| '+' | '.join(str(x) for x in r)+' |' for r in rows])
def pct(p):return f'{100*p:.4f}%'
def ci(p,lo,hi):return f'{pct(p)} [{pct(lo)}, {pct(hi)}]'

base=HERE/'baseline-003';dep=HERE/'dependence-001'
summary=pd.concat([read(base/'summary.csv'),read(dep/'summary.csv')],ignore_index=True)
summary['source']=['baseline-003/summary.csv']*4+['dependence-001/summary.csv']*4
summary['source_row_id']=summary.row_id
summary=summary.drop(columns='row_id')
lead=save('lead.csv',summary.to_dict('records'))
allchamps=pd.concat([read(base/'championship-results.csv').assign(source='baseline-003/championship-results.csv'),
                    read(dep/'championship-results.csv').assign(source='dependence-001/championship-results.csv')],ignore_index=True)
allmeans=pd.concat([read(base/'averages.csv').assign(source='baseline-003/averages.csv'),
                   read(dep/'averages.csv').assign(source='dependence-001/averages.csv')],ignore_index=True)

# ICC: one-way unbalanced random intercept, athlete x championship x line units.
cfg,lines,_=m.eng.read_design();m.eng.set_num_threads(8);_,groups=m.attach_groups(lines)
clusters=pd.DataFrame(groups)
allkeys=[]
for item in lines:
    keys=[]
    for race in item['races']:keys.extend(race['athletes'])
    unique=list(dict.fromkeys(keys))
    assert len(unique)==len(item['athlete_positions'])
    allkeys.extend(unique)
assert len(allkeys)==len(clusters)
unique_keys=list(dict.fromkeys(allkeys));lookup={key:i for i,key in enumerate(unique_keys)}
clusters['bootstrap_person_index']=[lookup[x] for x in allkeys]
clusters['component_sum_squared_over_n']=clusters.sum_ms**2/clusters.starts
clusters['n_squared']=clusters.starts**2
save('icc_cluster_sufficient_statistics.csv',clusters.to_dict('records'))

def icc_from_totals(N,G,S,Q,U,V):
    ssb=U-S*S/N;ssw=Q-U
    msb=ssb/(G-1);msw=ssw/(N-G)
    n0=(N-V/N)/(G-1)
    between=(msb-msw)/n0
    return between/(between+msw),between,msw,n0

cols=['starts','cluster_index','sum_ms','sum_squares_ms2','component_sum_squared_over_n','n_squared']
agg=clusters.groupby('bootstrap_person_index',sort=True).agg(
    N=('starts','sum'),G=('starts','size'),S=('sum_ms','sum'),Q=('sum_squares_ms2','sum'),
    U=('component_sum_squared_over_n','sum'),V=('n_squared','sum')).to_numpy(float)
tot=agg.sum(axis=0)
point,between,within,n0=icc_from_totals(*tot)
BOOT=10000;BOOT_SEED=20261128064
rng=np.random.Generator(np.random.PCG64DXSM(BOOT_SEED))
boot=[]
for first in range(0,BOOT,500):
    w=rng.multinomial(len(agg),np.full(len(agg),1/len(agg)),size=min(500,BOOT-first))
    totals=w@agg
    values=icc_from_totals(*totals.T)[0]
    boot.extend(values.tolist())
lo,hi=np.quantile(boot,[.025,.975])
# Sensitivity: remove residual line means in the between-cluster ANOVA too.
ssb=0.;weighted_n_adjust=0.
for _,z in clusters.groupby('line_id'):
    ssb+=float((z.sum_ms**2/z.starts).sum()-z.sum_ms.sum()**2/z.starts.sum())
    weighted_n_adjust+=float((z.starts**2).sum()/z.starts.sum())
N,G=tot[:2];L=len(lines)
msb=ssb/(G-L);msw=within
n0_line=(N-weighted_n_adjust)/(G-L)
tau_line=(msb-msw)/n0_line
line_fixed_icc=tau_line/(tau_line+msw)
counts=[dict(starts_category='one',athlete_line_clusters=int((clusters.starts==1).sum()),
             returning_starts=int(clusters.loc[clusters.starts==1,'starts'].sum())),
        dict(starts_category='two',athlete_line_clusters=int((clusters.starts==2).sum()),
             returning_starts=int(clusters.loc[clusters.starts==2,'starts'].sum())),
        dict(starts_category='three_or_more',athlete_line_clusters=int((clusters.starts>=3).sum()),
             returning_starts=int(clusters.loc[clusters.starts>=3,'starts'].sum()))]
counts=save('athlete_counts.csv',counts)
iccf=save('icc.csv',[dict(icc=point,ci95_low=lo,ci95_high=hi,between_variance_ms2=between,
    within_variance_ms2=within,effective_n=n0,athlete_line_clusters=int(G),returning_starts=int(N),
    unique_anonymous_people=len(unique_keys),bootstrap_replays=BOOT,bootstrap_seed=BOOT_SEED,
    line_fixed_effect_sensitivity_icc=line_fixed_icc)])
save('icc_bootstrap.csv',[dict(draw=i+1,icc=x) for i,x in enumerate(boot)])

# Recorded alarms: match all 23 analyzed lines to the retrospective line shifts.
shiftpath=Path(os.environ['AF_REPRO_OUTPUT'])/'line_shifts/all26.csv'
shift=read(shiftpath);shift['_source_row']=np.arange(1,len(shift)+1)
mapping={'bend200':'200m_line','straight100':'100m_line',
         'straight110H':'110mH_line','indoor60':'indoor60_line'}
record=read(OLD/'record-alarms.csv');record['_physical_data_row']=np.arange(1,len(record)+1)
record_settings=read(OLD/'record-settings.csv')
six=read(OLD/'record-six-shifted-lines.csv')
recordrows=[]
for item in lines:
    sh=shift[(shift.championship==item['championship'])&(shift.line==mapping[item['line']])].iloc[0]
    for _,setting in m.SETTINGS.iterrows():
        alarms=record[(record.setting==setting.setting)&(record.championship==item['championship'])&(record.line==item['line'])]
        assert len(alarms)<=1
        recordrows.append(dict(setting=setting.setting,championship=item['championship'],line=item['line'],
            line_id=item['line_id'],shift_ms=sh.shift_ms,under10=bool(abs(sh.shift_ms)<10),
            alarm_fired=bool(len(alarms)),shift_file=str(shiftpath),shift_data_row=int(sh._source_row),
            record_alarm_row_id='none' if not len(alarms) else alarms.row_id.iloc[0],
            record_alarm_data_row='none' if not len(alarms) else int(alarms._physical_data_row.iloc[0])))
recordf=save('record-line-check.csv',recordrows)
recsummary=[]
for _,s in m.SETTINGS.iterrows():
    z=recordf[recordf.setting==s.setting]
    calm=z[z.under10]
    fired=calm[calm.alarm_fired]
    recsummary.append(dict(setting=s.setting,all_lines=len(z),under10_lines=len(calm),
        under10_alarm_lines=len(fired),under10_record_check_rows=';'.join(calm.row_id),
        alarmed_record_check_rows=';'.join(fired.row_id),
        baseline_alarm_row_ids=';'.join(fired.record_alarm_row_id),
        baseline_alarm_data_rows=';'.join(map(str,fired.record_alarm_data_row))))
recsum=save('record-summary.csv',recsummary)
assert len(recordf)==46 and all(recsum.under10_lines==17)

# Validate the real-record alarm kernel against baseline for both settings, all lines.
checks=[]
for item in lines:
    lev=np.unique(item['values']);codes=np.searchsorted(lev,item['values'])[None,:].astype(np.int32)
    prefix=m.eng.prefix_statistics(codes,lev,item['cumulative'],m.eng.rank_table(item['cumulative']))
    first=m.eng.first_alarms(prefix,item['cumulative'],m.SETTINGS.N.to_numpy(np.int64),
        m.SETTINGS['T'].to_numpy(float),np.zeros(2,np.int64),np.array([0.]))
    for s,setting in m.SETTINGS.iterrows():
        source=recordf[(recordf.setting==setting.setting)&(recordf.line_id==item['line_id'])].iloc[0]
        assert bool(first[0,s,0]>=0)==source.alarm_fired
        if first[0,s,0]>=0:
            oldrow=record[record.row_id==source.record_alarm_row_id].iloc[0]
            assert item['races'][first[0,s,0]]['race_id']==oldrow.alarm_race
        checks.append(dict(line_id=item['line_id'],setting=setting.setting,
            matched=True,first_race_index=int(first[0,s,0]),baseline_alarm_row_id=source.record_alarm_row_id))
save('record-engine-validation.csv',checks)

# Independent aggregation of championship null counts from saved per-line arrays.
jointchecks=[]
for directory,schemes in [(base,['own_permutation','pooled_whole_race']),
                          (dep,['athlete_sign_flip','donor_athlete_blocks'])]:
    for scheme in schemes:
        for champ in cfg['championships']:
            union=np.zeros((20000,2),bool)
            for item in [x for x in lines if x['championship']==champ]:
                path=directory/(scheme+'-'+item['line_id']+'-first.npz');reads.append(str(path))
                with np.load(path) as z:union|=z['first'][:,:,0]>=0
            for s,setting in m.SETTINGS.iterrows():
                target=allchamps[(allchamps.scheme==scheme)&(allchamps.setting==setting.setting)&
                    (allchamps.championship==champ)&(allchamps.shift_ms==0)].iloc[0]
                assert int(union[:,s].sum())==target.any_alarm_count
                jointchecks.append(dict(scheme=scheme,setting=setting.setting,championship=champ,
                    count=int(union[:,s].sum()),matched=True))
save('joint-count-validation.csv',jointchecks)


savejs('validation.json',dict(passed=True,record_line_setting_checks=len(checks),joint_null_count_checks=len(jointchecks),ICC_bootstrap_replays=BOOT,schemes=4,baseline_reused=True))
savejs('provenance.json',dict(read_files=reads,scope='This run only; fresh timeline, line shifts and alarm simulations.'))
print('ICC',point,lo,hi,'record checks',len(checks),'joint checks',len(jointchecks))
