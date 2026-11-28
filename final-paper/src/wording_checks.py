"""Executed source and definition checks for precise manuscript wording."""
from pathlib import Path
import ast,json,os
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])

def main():
    dest=OUT/'wording_checks';dest.mkdir(exist_ok=False);checks=[];metrics=[]
    def check(name,passed,detail):
        assert passed,(name,detail);checks.append(dict(check=name,passed=True,detail=detail))
    def add(key,value,source):metrics.append(dict(metric='wording.'+key,value=float(value),source=source,scope='executed wording/source check'))
    offsets=pd.read_csv(OUT/'model/offsets.csv').set_index('championship');low=float(offsets.loc['WCH2022','offset_ms']);high=float(offsets.loc['WCH2025','offset_ms'])
    others=offsets.drop(['WCH2022','WCH2025']).copy();others['eugene_offset_ms']=low;others['tokyo_offset_ms']=high;others['strictly_between']=others.offset_ms.gt(low)&others.offset_ms.lt(high)
    shape=pd.read_csv(OUT/'shape_evidence/centered/centred-readings.csv');group=set(shape[shape.version.eq('sex_event_median')&shape.profile.eq('Others')].championship)
    check('All sixteen comparison championships lie strictly between the two offsets',len(others)==16 and others.strictly_between.all() and set(others.index)==group,dict(eugene_ms=low,tokyo_ms=high,other_championships=len(others),same_shape_comparison_group=True,minimum_margin_from_eugene_ms=float((others.offset_ms-low).min()),minimum_margin_from_tokyo_ms=float((high-others.offset_ms).min())))
    others.reset_index().to_csv(dest/'between_offsets.csv',index=False,lineterminator='\n')
    add('between_offset_championships',len(others),'wording_checks/between_offsets.csv#all-strictly-between; shape_evidence/centered/centred-readings.csv#Others')
    add('all_offsets_strictly_between',int(others.strictly_between.all()),'wording_checks/between_offsets.csv#strictly_between')

    tree=ast.parse((ROOT/'src/championships.py').read_text(encoding='utf-8'))
    q=ast.literal_eval(next(n.args[2] for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='quantile' and len(n.args)==3))
    check('All but one in a thousand refers to Equation 2 quantile',q==.001 and abs(q*1000-1)<1e-12,dict(limit_quantile=q,one_per=q**-1,tail_count_per_thousand=q*1000,scope='Definition of the fitted underlying quantile, not an observed hard minimum.'))
    add('quantile_tail_count',q*1000,'src/championships.py#quantile-probability-times-1000')
    add('quantile_reciprocal',1/q,'src/championships.py#quantile-probability-reciprocal')

    summary=json.loads((OUT/'wind_extended/stakes/summary.json').read_text());stakes=pd.read_csv(OUT/'wind_extended/stakes/final-stakes.csv')
    pairs=pd.read_csv(OUT/'wind_all/changed_place_pairs.csv')
    finals=pairs[pairs['round'].eq('SF')]
    gap=float(np.median(stakes.still_air_gap_ms))
    check('Median gap is over thirteen changed final places',len(stakes)==summary['changed_final_places']==len(finals)==13 and abs(gap-summary['median_still_air_gap_ms'])<1e-10 and set(stakes.incoming_mark_id)==set(finals.incoming_mark_id),dict(changed_final_places=len(stakes),median_still_air_gap_ms=gap,source='wind_extended/stakes/summary.json',scope='Incoming sprinters left out of finals under recorded qualifying; one row per changed final place, semifinal-to-final transitions only.'))
    add('wind_changed_final_places',len(stakes),'wind_extended/stakes/summary.json#changed_final_places')
    add('wind_final_gap_s',gap/1000,'wind_extended/stakes/summary.json#median_still_air_gap_ms/1000')

    tree=ast.parse((ROOT/'src/figure_times.py').read_text(encoding='utf-8'))
    loop=next(n for n in ast.walk(tree) if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='ms' and isinstance(n.iter,ast.List) and ast.literal_eval(n.iter)==[-20,20])
    draw=next(n for n in ast.walk(loop) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='axvline')
    style=ast.literal_eval(next(k.value for k in draw.keywords if k.arg=='ls'))
    check('Figure 7 markers are dashed vertical lines at minus/plus 20 ms',isinstance(draw.args[0],ast.Name) and draw.args[0].id=='ms' and style==(0,(3,3)),dict(positions_ms=[-20,20],dash_offset=style[0],dash_on_off=list(style[1]),source='src/figure_times.py#ms-loop-and-axvline'))
    add('figure7.negative_marker_ms',-20,'src/figure_times.py#dashed-axvline')
    add('figure7.positive_marker_ms',20,'src/figure_times.py#dashed-axvline')
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False,lineterminator='\n')
    result=dict(passed=all(c['passed'] for c in checks),checks=checks,metrics=len(metrics))
    (dest/'validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=result['passed'],checks=len(checks),metrics=len(metrics))),flush=True)
if __name__=='__main__':main()
