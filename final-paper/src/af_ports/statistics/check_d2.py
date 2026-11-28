import os
from pathlib import Path
"""Intermediate missing-reading cases, using precisely check D's probability definitions.
Deterministic enumeration. Creates only check_d2.csv and RESULT-stats-d2.md.
Never overwrites a file. Existing helper code is read-only.
"""
from _inputs import *
from itertools import product
from math import comb
import csv
for target in ['check_d2.csv','RESULT-stats-d2.md']:
    assert not (OUT/target).exists(),target
old=pd.read_csv(OUT/'check_d.csv',low_memory=False)
exposure=old[old.kind.eq('championship')].set_index('championship')
champs=sorted(exposure.index);N=exposure.loc[champs,'starts'].to_numpy(int)
caps_champs=['WCH2015','WCH2017','WCH2023']
caps=exposure.loc[caps_champs,'missing_false_start_readings'].to_numpy(int)
recorded=exposure.loc[champs,'recorded_near'].to_numpy(int)
assert caps.tolist()==[4,1,3] and recorded.sum()==4 and caps.sum()==8
assert len(champs)==12 and N.sum()==5251
fp=output('split_evidence/field_probabilities.csv')
assert fp.groupby('championship').size().reindex(champs).tolist()==N.tolist()
probs={model:{c:fp.loc[fp.championship.eq(c),model].to_numpy(float)for c in champs}
       for model in ['fitted_offsets','no_championship_offsets']}
means={model:{c:p.sum()for c,p in pools.items()}for model,pools in probs.items()}
# Exact mass prefixes suffice for every possible count in the missing-reading scenarios.
mass={model:{c:poisson_binom_prefix(q,4)for c,q in pools.items()}for model,pools in probs.items()}
rows=[dict(row_id='D2_settings',kind='settings',method='deterministic enumeration; no random seed needed',
           championships=len(champs),start_slots=int(N.sum()),recorded_near=int(recorded.sum()),
           missing_readings=int(caps.sum()),event_threshold=4,scan_j_min=0,scan_j_max=int(caps.sum()))]
for c in champs:
    z=exposure.loc[c]
    rows.append(dict(row_id='D2_champ_'+c,kind='exposure',championship=c,starts=int(z.starts),
                     recorded_near=int(z.recorded_near),missing_readings=int(z.missing_false_start_readings),
                     fitted_expectation=float(z.fitted_expectation),null_expectation=float(z.null_expectation),
                     source_file='check_d.csv',source_row='D_champ_'+c))
prob_rows={}
for j in range(int(caps.sum())+1):
    n=int(recorded.sum())+j
    a=max_occupancy_tail(N/N.sum(),n,4)
    b=max_occupancy_tail(None,n,4,N)
    z=dict(row_id='D2_probability_j'+str(j),kind='equal_risk_probability',j=j,near_calls=n,
           any_multinomial=a,reciprocal_multinomial=1/a,
           any_without_replacement=b,reciprocal_without_replacement=1/b)
    rows.append(z);prob_rows[j]=z
allocations=[]
for allocation in product(*(range(int(c)+1)for c in caps)):
    j=sum(allocation)
    k=recorded.copy()
    for c,a in zip(caps_champs,allocation):k[champs.index(c)]+=a
    assert k.max()==4
    lp={};lb={}
    for model in probs:
        lp[model]=sum(stats.poisson.logpmf(int(kk),means[model][c])for c,kk in zip(champs,k))
        lb[model]=sum(np.log(mass[model][c][int(kk)])for c,kk in zip(champs,k))
    quota=j*caps/caps.sum()
    floor=np.floor(quota+1e-12).astype(int);seats=j-int(floor.sum())
    feasible=[]
    for candidate in product([0,1],repeat=len(caps)):
        if sum(candidate)!=seats:continue
        a=floor+candidate
        if np.any(a>caps):continue
        score=float(np.dot(candidate,quota-floor))
        feasible.append((score,tuple(a)))
    best=max(t[0]for t in feasible)
    rounded={t[1]for t in feasible if abs(t[0]-best)<1e-12}
    weight=np.prod([comb(int(cap),int(a))for cap,a in zip(caps,allocation)])/comb(int(caps.sum()),j)
    z=dict(row_id='D2_allocation_j'+str(j)+'_'+'_'.join(map(str,allocation)),kind='allocation',
           j=j,near_calls=int(k.sum()),added_WCH2015=allocation[0],added_WCH2017=allocation[1],
           added_WCH2023=allocation[2],quota_WCH2015=quota[0],quota_WCH2017=quota[1],
           quota_WCH2023=quota[2],proportional_largest_remainder=(allocation in rounded),
           proportional_sampling_weight=float(weight),
           count_vector=';'.join(c+':'+str(int(kk))for c,kk in zip(champs,k)),
           poisson_fitted_joint=float(np.exp(lp['fitted_offsets'])),
           poisson_no_offset_joint=float(np.exp(lp['no_championship_offsets'])),
           poisson_likelihood_ratio=float(np.exp(lp['fitted_offsets']-lp['no_championship_offsets'])),
           poisson_binomial_fitted_joint=float(np.exp(lb['fitted_offsets'])),
           poisson_binomial_no_offset_joint=float(np.exp(lb['no_championship_offsets'])),
           poisson_binomial_likelihood_ratio=float(np.exp(lb['fitted_offsets']-lb['no_championship_offsets'])),
           any_multinomial=prob_rows[j]['any_multinomial'],
           reciprocal_multinomial=prob_rows[j]['reciprocal_multinomial'],
           any_without_replacement=prob_rows[j]['any_without_replacement'],
           reciprocal_without_replacement=prob_rows[j]['reciprocal_without_replacement'])
    allocations.append(z);rows.append(z)
for j in range(int(caps.sum())+1):
    group=[z for z in allocations if z['j']==j]
    least=min(group,key=lambda z:z['poisson_likelihood_ratio'])
    least_pb=min(group,key=lambda z:z['poisson_binomial_likelihood_ratio'])
    rows.append(dict(row_id='D2_least_favorable_j'+str(j),kind='least_favorable',
                     j=j,allocation_row=least['row_id'],
                     poisson_likelihood_ratio=least['poisson_likelihood_ratio'],
                     poisson_binomial_allocation_row=least_pb['row_id'],
                     poisson_binomial_likelihood_ratio=least_pb['poisson_binomial_likelihood_ratio'],
                     feasible_placements=len(group),
                     multinomial_probability_spread=max(z['any_multinomial']for z in group)-min(z['any_multinomial']for z in group)))
    assert np.isclose(sum(z['proportional_sampling_weight']for z in group),1)
for threshold in [.01,.05]:
    jm=min(j for j,z in prob_rows.items()if z['any_multinomial']>threshold)
    jf=min(j for j,z in prob_rows.items()if z['any_without_replacement']>threshold)
    rows.append(dict(row_id='D2_crossing_'+str(threshold).replace('.','_'),kind='threshold_crossing',
                     threshold=threshold,comparison='strictly greater',
                     smallest_j_multinomial=jm,probability_multinomial=prob_rows[jm]['any_multinomial'],
                     previous_j_multinomial=jm-1,previous_probability_multinomial=prob_rows[jm-1]['any_multinomial'],
                     smallest_j_without_replacement=jf,probability_without_replacement=prob_rows[jf]['any_without_replacement'],
                     previous_j_without_replacement=jf-1,previous_probability_without_replacement=prob_rows[jf-1]['any_without_replacement']))
# Validation against D, exact multinomial concentration identity, and exhaustive minimization.
assert np.isclose(prob_rows[0]['any_multinomial'],np.sum((N/N.sum())**4),rtol=1e-10)
for j,key in [(0,'D_recorded'),(8,'D_all_missing_near')]:
    prior=old[old.row_id.eq(key)].iloc[0]
    this=[z for z in allocations if z['j']==j][0]
    assert np.isclose(this['any_multinomial'],prior.any_championship_at_least4_multinomial)
    assert np.isclose(this['any_without_replacement'],prior.any_championship_at_least4_without_replacement)
    assert np.isclose(this['poisson_likelihood_ratio'],prior.poisson_joint_ratio,rtol=1e-11)
    assert np.isclose(this['poisson_binomial_likelihood_ratio'],prior.poisson_binomial_joint_ratio,rtol=1e-11)
for j in range(1,5):
    least=min((z for z in allocations if z['j']==j),key=lambda z:z['poisson_likelihood_ratio'])
    least_pb=min((z for z in allocations if z['j']==j),key=lambda z:z['poisson_binomial_likelihood_ratio'])
    assert [least['added_'+c]for c in caps_champs]==[j,0,0]
    assert least['row_id']==least_pb['row_id']
assert len({z['row_id']for z in rows})==len(rows)
rows.append(dict(row_id='D2_validation',kind='validation',passed=True,
                 checks='D endpoints reproduced; multinomial identity; exhaustive minima; proportional weights normalize; all row IDs unique'))
with (OUT/'check_d2.csv').open('x',encoding='utf-8',newline='')as f:
    pd.DataFrame(rows).to_csv(f,index=False,float_format='%.15g',lineterminator='\n')
# Read the saved result table, so the prose's numbers and row citations come from that file.
with (OUT/'check_d2.csv').open(encoding='utf-8',newline='')as f:saved=list(csv.DictReader(f))
R={z['row_id']:z for z in saved};line={z['row_id']:i+2 for i,z in enumerate(saved)}
def number(key,col):return float(R[key][col])
def fmt(key,col,d=6):return format(number(key,col),'.'+str(d)+'f')
def integer(key,col):return str(round(number(key,col)))
def source(key):return 'check_d2.csv, row '+key+' (CSV line '+str(line[key])+')'
def triple(z):return '('+', '.join(str(int(z['added_'+c]))for c in caps_champs)+')'
def quota(z):return '('+', '.join(format(z['quota_'+c],'.3f')for c in caps_champs)+')'
out=[]
def add(*text):out.extend(text)
add('# Intermediate missing-reading sensitivity','',
'The probability definitions, start-slot exposures and legal-only fitted models are unchanged from check D. All numbers below are saved in check_d2.csv; cited rows include physical CSV lines. This is deterministic enumeration, with no random draws or sampling confidence intervals.','',
'Placements below are ordered (WCH2015, WCH2017, WCH2023). Their missing-reading capacities are ('+', '.join(integer('D2_champ_'+c,'missing_readings')for c in caps_champs)+') ('+'; '.join(source('D2_champ_'+c)for c in caps_champs)+'). The '+integer('D2_settings','recorded_near')+' documented near-limit calls remain at Eugene; there are '+integer('D2_settings','start_slots')+' start slots across '+integer('D2_settings','championships')+' championships ('+source('D2_settings')+').','',
'## Equal-risk concentration probabilities','',
'For fixed j, these probabilities depend only on the total number of calls, not their observed placement. Every feasible placement ties on this requested concentration statistic. Its event is that the maximum championship count reaches the threshold in D2_settings.','',
'| Added near-limit readings j | Total calls | Any championship, multinomial | Reciprocal | Any championship, distinct slots | Reciprocal | Source |',
'|---|---|---|---|---|---|---|')
for j in range(1,5):
    key='D2_probability_j'+str(j)
    add('| '+integer(key,'j')+' | '+integer(key,'near_calls')+' | '+fmt(key,'any_multinomial',9)+' | '+fmt(key,'reciprocal_multinomial',4)+' | '+fmt(key,'any_without_replacement',9)+' | '+fmt(key,'reciprocal_without_replacement',4)+' | '+source(key)+' |')
add('',
'The multinomial version conditions on the total calls and places each independently in proportion to championship starts. The distinct-slot version places them without replacement among recorded start slots.','',
'## Least favorable and proportional placements','',
'Because placement cannot change the preceding probabilities, “least favorable” below means the feasible count vector with the smallest fitted-to-no-offset likelihood ratio. Exhaustive enumeration puts every added call at WCH2015 for the requested intermediate cases. It minimizes both likelihood-ratio definitions.','',
'Proportional quotas use the missing-reading capacities. A fractional quota is not a count vector, so proportional placements use largest-remainder integer apportionment. Both tied allocations are shown where rounding ties; none is silently preferred.','',
'| j | Placement type | Proportional quota, where applicable | Added calls | Poisson fitted/no-offset LR | Poisson-binomial LR | Source |',
'|---|---|---|---|---|---|---|')
for j in range(1,5):
    group=[z for z in allocations if z['j']==j]
    least=min(group,key=lambda z:z['poisson_likelihood_ratio'])
    proportional=[z for z in group if z['proportional_largest_remainder']]
    chosen=[(least,'Least favorable')]
    chosen.extend((z,'Proportional'+(' (rounding tie)'if len(proportional)>1 else''))for z in proportional)
    for z,label in chosen:
        key=z['row_id']
        add('| '+integer(key,'j')+' | '+label+' | '+(quota(z)if label.startswith('Proportional')else '—')+' | '+triple(z)+' | '+fmt(key,'poisson_likelihood_ratio',4)+' | '+fmt(key,'poisson_binomial_likelihood_ratio',4)+' | '+source(key)+' |')
add('',
'The LR is the unconditional probability of the complete count vector under fitted offsets divided by its probability with offsets zeroed, not a p-value or a ratio conditional on the total calls. The remaining unpublished readings are treated as not near-limit in each scenario. Model and offset uncertainty are held fixed, as in D.','',
'The CSV includes every feasible count vector, both model probabilities, the minimizer for each j, and each vector’s weight if j records are sampled uniformly without replacement from the unpublished records. Thus the alternative interpretation of proportional placement as random allocation is also recoverable without using fractional counts.','',
'## First threshold crossings','',
'The scan covers the full range from no added calls to all unpublished readings, not only the requested intermediate cases ('+source('D2_settings')+'). “Passes” means strictly exceeds.','',
'| Threshold | Smallest j, multinomial | Previous probability | Crossing probability | Smallest j, distinct slots | Previous probability | Crossing probability | Source |',
'|---|---|---|---|---|---|---|---|')
for key in ['D2_crossing_0_01','D2_crossing_0_05']:
    add('| '+fmt(key,'threshold',2)+' | '+integer(key,'smallest_j_multinomial')+' | '+fmt(key,'previous_probability_multinomial',9)+' | '+fmt(key,'probability_multinomial',9)+' | '+integer(key,'smallest_j_without_replacement')+' | '+fmt(key,'previous_probability_without_replacement',9)+' | '+fmt(key,'probability_without_replacement',9)+' | '+source(key)+' |')
add('',
'Both allocation definitions first exceed '+fmt('D2_crossing_0_01','threshold',2)+' at j = '+integer('D2_crossing_0_01','smallest_j_multinomial')+' and '+fmt('D2_crossing_0_05','threshold',2)+' at j = '+integer('D2_crossing_0_05','smallest_j_multinomial')+'. The claimed rarity therefore weakens well before every unpublished reading is classified near-limit.','',
'Validation: the original D endpoints were reproduced, proportional allocation weights normalize, and the least-favorable placements were checked against all feasible vectors ('+source('D2_validation')+').','',
'DONE')
text='\n'.join(out)
assert text.endswith('\nDONE')and not text.endswith('\nDONE\n')
with (OUT/'RESULT-stats-d2.md').open('x',encoding='utf-8',newline='')as f:f.write(text)
print('Created check_d2.csv and RESULT-stats-d2.md; endpoints and exhaustive placements validated.')
