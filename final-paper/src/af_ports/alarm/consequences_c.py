import os
from pathlib import Path
from pathlib import Path
import os,sys,json
import numpy as np,pandas as pd
from scipy import stats
ROOT=Path(__file__).resolve().parent
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
OUT=ROOT/sys.argv[1];os.environ['ALARM_OUTPUT_DIR']=str(OUT)
import runtime_guard
from alarm_engine_b import *
cfg,lines,_=read_design();settings=pd.read_csv(ROOT/'settings.csv');B=cfg['replications'];S=len(settings)
source=Path(os.environ['AF_REPRO_OUTPUT']);reference=load_json(source/'model/reference.json')
timeline=pd.read_csv(source/'prospective/timeline.csv');timeline=timeline[timeline.version.eq('L')]
composition=pd.read_csv(source/'impact/tables/field_composition.csv').set_index('start_id')
timeline['sex']=timeline.start_id.map(composition.sex)
rows=[]

def wrong_cdf_sum(race,threshold):
    threshold=np.asarray(threshold,float);unique,inverse=np.unique(threshold,return_inverse=True);answer=np.zeros(len(unique))
    for sex in ['M','W']:
        ids=race[race.sex.eq(sex)].start_id
        if len(ids)==0:continue
        shift=composition.loc[ids,'composition_ms'].to_numpy(float);p=reference[sex+'_exgauss']['params']
        answer+=stats.exponnorm.cdf((unique[:,None]-shift[None,:])/1000,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma']).sum(axis=1)
    return answer[inverse]

for scheme in cfg['schemes']:
 for item in lines:
    saved=np.load(OUT/('prefixes-c' if scheme=='pooled_whole_race' else 'prefixes')/(scheme+'-'+item['line_id']+'.npz'));prefix=saved['prefix'];first=saved['first'][:,:,0];fired=(first>=0);p_alarm=fired.mean(axis=0)
    # Four consequence summaries: point threshold, oracle-resolved review,
    # current-rule fallback for unresolved review, and one signal test.
    wrong=np.zeros((S,3));early=np.zeros((S,3));extra=np.zeros((S,3));reviews=np.zeros((S,3));baseline=np.zeros(S);remaining=np.zeros(S)
    broad=int(settings.index[settings.N.eq(15)&settings['T'].eq(5)&settings.confidence.eq(.95)][0])
    for r,raceinfo in enumerate(item['races']):
        if r==0:continue
        possible=np.flatnonzero((first[:,broad]>=0)&(first[:,broad]<r))
        if len(possible)==0:continue
        race=timeline[timeline.race_id.eq(raceinfo['race_id'])];slots=len(race);base=float(wrong_cdf_sum(race,np.array([100.]))[0])
        m=prefix[possible,r-1,0];cut=np.floor(100+m+.5);point=wrong_cdf_sum(race,cut);point_early=1-np.clip((cut-80)/20,0,1)
        for c,conf in enumerate([.95,.99]):
            lo=cut+prefix[possible,r-1,1+2*c]-m;hi=cut+prefix[possible,r-1,2+2*c]-m
            flo=wrong_cdf_sum(race,lo);fhi=wrong_cdf_sum(race,hi);fallback=wrong_cdf_sum(race,np.minimum(100.,hi));wrong_fallback=flo+np.clip(fallback-flo,0,np.maximum(0,fhi-flo))
            early_oracle=1-np.clip((hi-80)/20,0,1);early_fallback=early_oracle+np.maximum(0,np.clip((hi-80)/20,0,1)-np.clip((np.maximum(100.,lo)-80)/20,0,1))
            for s in settings.index[settings.confidence.eq(conf)]:
                active=(first[possible,s]>=0)&(first[possible,s]<r)
                if not active.any():continue
                baseline[s]+=base*active.sum()/B;remaining[s]+=slots*active.sum()/B
                for mode,w,e,review in [(0,point,point_early,np.zeros(len(active))),(1,flo,early_oracle,np.maximum(0,fhi-flo)),(2,wrong_fallback,early_fallback,np.maximum(0,fhi-flo))]:
                    wrong[s,mode]+=w[active].sum()/B;early[s,mode]+=slots*e[active].sum()/B;extra[s,mode]+=np.maximum(w[active]-base,0).sum()/B;reviews[s,mode]+=review[active].sum()/B
    for s,setting in settings.iterrows():
        p=float(p_alarm[s])
        for mode,name in enumerate(['point_threshold_no_review','all_reviews_settled','unsettled_current_rule']):
            rows.append(dict(scheme=scheme,setting=setting.setting,line_id=item['line_id'],championship=item['championship'],line=item['line'],mode=name,alarm_p=p,expected_wrong_flags_remaining=wrong[s,mode],expected_baseline_wrong_flags_same_slots=baseline[s],net_wrong_flags_change=wrong[s,mode]-baseline[s],expected_introduced_wrong_flags=extra[s,mode],expected_early_starts_passing_remaining=early[s,mode],expected_remaining_start_slots=remaining[s],early_passing_pct_remaining_slots=100*early[s,mode]/remaining[s] if remaining[s] else np.nan,expected_legitimate_reviews_remaining=reviews[s,mode],wrong_flags_conditional_alarm=wrong[s,mode]/p if p else np.nan,introduced_wrong_flags_conditional_alarm=extra[s,mode]/p if p else np.nan,early_passes_conditional_alarm=early[s,mode]/p if p else np.nan,expected_tests_if_test_only=p,policy_change_cost_if_test_only=0))
    print('Cost',scheme,item['line_id'],flush=True)
linecost=save_csv(OUT/'cost-lines-c.csv',rows)
champ=linecost.groupby(['scheme','setting','mode','championship'],as_index=False)[['expected_wrong_flags_remaining','expected_baseline_wrong_flags_same_slots','net_wrong_flags_change','expected_introduced_wrong_flags','expected_early_starts_passing_remaining','expected_remaining_start_slots','expected_legitimate_reviews_remaining','expected_tests_if_test_only']].sum()
champ['early_passing_pct_remaining_slots']=100*champ.expected_early_starts_passing_remaining/champ.expected_remaining_start_slots.replace(0,np.nan)
save_csv(OUT/'cost-championships-c.csv',champ)
average=champ.groupby(['scheme','setting','mode'],as_index=False)[['expected_wrong_flags_remaining','expected_baseline_wrong_flags_same_slots','net_wrong_flags_change','expected_introduced_wrong_flags','expected_early_starts_passing_remaining','expected_remaining_start_slots','expected_legitimate_reviews_remaining','expected_tests_if_test_only']].mean()
average['early_passing_pct_remaining_slots']=100*average.expected_early_starts_passing_remaining/average.expected_remaining_start_slots.replace(0,np.nan)
save_csv(OUT/'cost-averages-c.csv',average)
save_json(OUT/'cost-method-c.json',dict(row_id='COSTMETHOD001',passed=True,true_shift_ms=0,reference_source='model/reference.json; sex-specific ex-Gaussian reference parameters',composition_source='impact/tables/field_composition.csv',early_start_distribution_ms=[80,100],rounding='floor(100 + running median + 0.5)',updating='After an alarm, the running estimate and interval continue to update after every completed race; the alarm is absorbing. Only later races contribute costs.',review_modes=['point threshold without review (diagnostic)','all reviews settled correctly (paper lower end)','unresolved reviews use current 100 ms rule (paper fallback)'],rates='Unconditional means over simulations; conditional means divide by probability of any alarm at that line. Early passing percent divides expected early passes by expected remaining slots after alarms. Counts use one legitimate/early counterfactual opportunity per recorded start slot, as in the paper model.',limits='Conditional empirical-generator calculation at true offset zero, without additional offset uncertainty. Future reaction draws are integrated analytically; their composition is fixed. No signal-test imperfection is modeled; test-only costs one test per alarmed line and no threshold change under this null.'))
with (ROOT/('PROGRESS-'+Path(__file__).stem+'.md')).open('x',encoding='utf-8') as f:f.write('\nNull-alarm consequences computed for every setting: point thresholds, fully settled reviews and current-rule fallback, with the paper\'s sex-specific model, composition terms and 80-100 ms early-start distribution. Test-only consequences are one test per alarmed line.\n')
print('Cost calculations complete.',flush=True)
