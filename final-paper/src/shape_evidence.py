"""Matched shifts, split-history thirds and centered shape evidence from local starts."""
from pathlib import Path
import os,runpy
import pandas as pd
from evidence_contract import validate
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])/'shape_evidence'
def main():
    for name in ['shape_profile','shape_centered','shape_subgroups','shape_histories']:
        runpy.run_path(str(ROOT/'src'/(name+'.py')),run_name='__main__');print(name+' complete',flush=True)
    metrics=[]
    def add(key,value,source):metrics.append(dict(metric='evidence.shape.'+key,value=float(value),source=source,scope='matched and centered shape evidence'))
    sub=pd.read_csv(OUT/'subgroups/subgroup-shifts.csv');sub=sub[sub.championship.eq('WCH2022')]
    labels={'All matched starts':'all','Heats':'heats','Semifinals':'semifinals','Finals':'finals','Men':'men','Women':'women'}
    for r in sub.itertuples():
        if r.subgroup not in labels:continue
        tag=labels[r.subgroup];add(tag+'.fast_ms',-r.mean_shift_ms,'shape_evidence/subgroups/subgroup-shifts.csv#'+r.subgroup)
        add(tag+'.starts',r.starts,'shape_evidence/subgroups/subgroup-shifts.csv#'+r.subgroup);add(tag+'.athletes',r.athletes,'shape_evidence/subgroups/subgroup-shifts.csv#'+r.subgroup)
    split=pd.read_csv(OUT/'split_histories/split-reference-speed-thirds.csv').set_index('championship').loc['WCH2022']
    for name in ['fastest','slowest']:add('split.'+name+'_fast_ms',-split[name+'_shift_ms'],'shape_evidence/split_histories/split-reference-speed-thirds.csv#WCH2022')
    add('split.athletes',split.matched_athletes,'shape_evidence/split_histories/split-reference-speed-thirds.csv#WCH2022');add('split.starts',split.matched_starts,'shape_evidence/split_histories/split-reference-speed-thirds.csv#WCH2022')
    p=pd.read_csv(OUT/'profile/percentile-shifts.csv')
    for r in p.itertuples():add('quantile.'+str(r.percentile)+'.shift_ms',r.shift,'shape_evidence/profile/percentile-shifts.csv#'+str(r.percentile))
    test=pd.read_csv(OUT/'centered/shape-tests.csv');r=test[test.version.eq('sex_event_median')&test.support.eq('common_support')&test.comparison.eq('Eugene vs Others')].iloc[0]
    for key in ['ks_p','ks_stat','starts_a','starts_b']:add('common_support.'+key,r[key],'shape_evidence/centered/shape-tests.csv#sex_event_median/common_support/Eugene-v-Others')
    centered=pd.read_csv(OUT/'centered/centred-readings.csv');add('common_support.other_championships',centered[centered.version.eq('sex_event_median')&centered.profile.eq('Others')].championship.nunique(),'shape_evidence/centered/centred-readings.csv#Others')
    metrics=pd.DataFrame(metrics);metrics.to_csv(OUT/'metrics.csv',index=False,lineterminator='\n');validate('shape',metrics.to_dict('records'),OUT)
if __name__=='__main__':main()
