from pathlib import Path
import os,json
import numpy as np
import pandas as pd
from scipy.stats import exponnorm
import policy_integrals as B

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])

def main():
    dest=OUT/'calibration_check';dest.mkdir()
    off=pd.read_csv(OUT/'model/offsets.csv').set_index('championship')
    ref=json.loads((OUT/'model/reference.json').read_text())['M_exgauss']['params']
    errors=np.load(OUT/'impact/shared_errors_d.npz')['calibration_error']
    assert errors.shape==(5000,18)
    rows=[];summaries=[]
    for scale in [1,0]:
        risks=[]
        for j,c in enumerate(off.index):
            offset=float(off.loc[c,'offset'])
            value=B.probabilities('calibration',ref,offset,offset,offset+scale*errors[:,j],float(off.loc[c,'se']),offset,0)['wrong']
            risks.append(value)
            rows.append(dict(error_scale=scale,championship=c,mean_probability=float(value.mean()),minimum_probability=float(value.min()),maximum_probability=float(value.max())))
        p=np.column_stack(risks);odds=B.odds(p)
        gap=odds.max(axis=1)/np.median(odds,axis=1)
        chance_gap=p.max(axis=1)/np.median(p,axis=1)
        summaries.append(dict(error_scale=scale,median_odds_gap=float(np.median(gap)),minimum_odds_gap=float(gap.min()),maximum_odds_gap=float(gap.max()),median_chance_gap=float(np.median(chance_gap)),probability_min=float(p.min()),probability_max=float(p.max())))
    source=pd.read_csv(OUT/'impact/tables/paper_scoreboard_d.csv')
    expected=float(source[source.cohort.eq('all_18')&source.policy.eq('calibration')].iloc[0].worst_to_median_odds)
    assert abs(summaries[0]['median_odds_gap']-expected)<1e-12
    assert abs(summaries[1]['median_odds_gap']-1)<1e-12 and abs(summaries[1]['maximum_odds_gap']-1)<1e-12
    # Independent expression: the adjusted reference threshold is 100 ms
    # at every championship, giving a single shared probability and odds.
    probability=float(exponnorm.cdf(.1,ref['tau']/ref['sigma'],loc=ref['mu'],scale=ref['sigma']))
    assert abs(probability-summaries[1]['probability_min'])<1e-15 and abs(probability-summaries[1]['probability_max'])<1e-15
    pd.DataFrame(rows).to_csv(dest/'probabilities.csv',index=False,lineterminator='\n')
    pd.DataFrame(summaries).to_csv(dest/'gap_comparison.csv',index=False,lineterminator='\n')
    result=dict(passed=True,answer='yes',championships=18,draws=5000,zero_error_odds_gap=summaries[1]['median_odds_gap'],with_offset_uncertainty_odds_gap=summaries[0]['median_odds_gap'],zero_error_probability=probability,zero_error_odds=probability/(1-probability),scope='Standardized common-reference male/first-round/flat probability and odds, not field-dependent expected counts.',explanation='With cutoff 100 + offset and true shift offset, the reference threshold is exactly 100 ms. Setting all offset-estimation errors to zero equalizes every modeled probability and odds. Restoring the same fitted offset-error draws restores the reported 1.9-fold gap.')
    (dest/'validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result),flush=True)
if __name__=='__main__':main()
