import os
from pathlib import Path
"""Record the existing model evidence without rerunning its fits."""
from common_v01 import *

def main():
    models=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/tokyo_model_comparison.csv')
    models['source_csv_row']=np.arange(len(models))+2
    models['delta_bic']=models.bic-models.bic.min()
    save(models,'part2_existing_model_comparison-v01.csv')
    rules=read(UP/'data/lanes/official_rules.csv')
    save([dict(metric='official_rule_records',value=len(rules)),
          dict(metric='advancement_rule_text_present',value=int(rules.rule.notna().sum())),
          dict(metric='blank_final_rules',value=int(rules.rule.isna().sum())),
          dict(metric='lane_allocation_rule_texts',value=int(rules.rule.fillna('').str.contains('lane|random|seed|draw',case=False).sum()))],
         'part3_rule_record_check-v01.csv')
    text('The supplied official_rules.csv records advancement (automatic places and fastest-time places), not random or seeded lane allocation. Blank final rows carry no advancement text. No lane-allocation mechanism is independently verified from this file. Race fixed effects absorb sex, event, date and round at the race level; they do not establish random lane assignment.\n','lane-assignment-scope-v01.md')
    text('At the 100 m line, source positions equally far on either side along the straight give exactly the same distance profile. Predictions on other start lines therefore retain both signs. The 200 m calculations use an ideal 400 m oval with measurement radius 36.8 m, not surveyed Tokyo coordinates; this limitation is not included in source bootstrap intervals. Existing constrained source fits and their stored race bootstrap draws are reused.\n','geometry-scope-v01.md')
    js(READS,'inputs-saved-models-v01.json')
    print(models[['model','delta_aic','delta_bic']].to_string(index=False))

if __name__=='__main__':main()
