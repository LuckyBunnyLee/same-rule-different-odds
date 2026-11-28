from pathlib import Path
import os,json,ast
import pandas as pd
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])

def main():
    metrics=pd.read_csv(OUT/'metrics.csv').set_index('metric')
    ledger=pd.read_csv(ROOT/'data/paper_numbers.csv',keep_default_na=False)
    external=pd.read_csv(ROOT/'data/external_facts.csv',keep_default_na=False)
    targets=json.loads((ROOT/'data/replay_targets.json').read_text())
    mapping=json.loads((ROOT/'data/figure_map.json').read_text())
    equations=json.loads((OUT/'equations/validation.json').read_text())
    common=json.loads((OUT/'checks/common_nine/validation.json').read_text())
    assert common['post_eugene_line_rows_checked']==99
    timetable=json.loads((OUT/'timetable/validation.json').read_text());assert timetable['passed']
    assert equations['random_championship_spread_check']['passed']
    wording=json.loads((OUT/'wording_checks/validation.json').read_text());assert wording['passed']
    post=pd.read_csv(OUT/'comparison/post_eugene_by_line.csv')
    scoreboard=pd.read_csv(OUT/'comparison/model_scoreboard.csv')
    record_table=pd.read_csv(OUT/'comparison/record_by_policy.csv')
    alarm_grid=pd.read_csv(OUT/'comparison/alarm_grid.csv')
    # Confirm the start-line grouping actually used by the lane fit and finish replay.
    tree=ast.parse((ROOT/'src/lanes.py').read_text(encoding='utf-8'))
    line_map=ast.literal_eval(next(n.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='LINE' for t in n.targets)))
    assert line_map['100m']==line_map['100mH']=='100m_line' and line_map['110mH']!='100m_line'
    starts=pd.concat([pd.read_csv(ROOT/'data/derived/rt_athletes.csv'),pd.read_csv(ROOT/'data/lanes/historical.csv')],ignore_index=True)
    starts['champ']=starts.comp+starts.year.astype(str);starts['rt_ms']=1000*pd.to_numeric(starts.rt_s,errors='coerce');starts['lane']=pd.to_numeric(starts.lane,errors='coerce');starts['line']=starts.event.map(line_map)
    selected=starts[starts.champ.eq('WCH2025')&starts.line.eq('100m_line')&starts.rt_ms.between(100,300)&~starts.status.isin(['FS','DNS'])&starts.result.ne('DNS')&starts.lane.notna()]
    groups=selected.groupby(['event','sex','line']).agg(starts=('race_id','size'),races=('race_id','nunique')).reset_index()
    assert set(groups.event)=={'100m','100mH'} and groups[groups.event.eq('100mH')].sex.tolist()==['W']
    fitted=pd.read_csv(OUT/'lanes/linear_all_cells.csv');cell=fitted[fitted.champ.eq('WCH2025')&fitted.line.eq('100m_line')].iloc[0]
    assert len(selected)==int(cell.n)
    finish=pd.read_csv(OUT/'lanes/finish_adjustments.csv')
    pair=finish[finish.model.eq('source')&finish.event.eq('100mH')&finish.sex.eq('W')&finish['round'].eq('F')&finish.lane.isin([2,9])]
    assert len(pair)==2 and pair.finish_s.eq(12.49).all() and set(pair.old_rank)==set(pair.new_rank)=={5,6} and pair.old_rank.ne(pair.new_rank).all()
    lane_check=dict(passed=True,mapping=line_map,tokyo_fitted_groups=groups.to_dict('records'),tokyo_fitted_starts=len(selected),tokyo_fitted_races=int(selected.race_id.nunique()),women_hurdles_final=pair[['lane','finish_s','old_rank','new_rank','delay_ms','adjusted_s']].to_dict('records'),source='src/lanes.py#LINE-and-100m_line-selection')
    (OUT/'lane_start_line_check.json').write_text(json.dumps(lane_check,indent=2)+'\n',encoding='utf-8')
    calibration_check=json.loads((OUT/'calibration_check/validation.json').read_text())
    assert calibration_check['passed']
    plotted=pd.read_csv(OUT/'model/primary_probabilities.csv')
    assert np.max(np.abs(plotted.loc[plotted.policy.eq('P2'),'modeled_per_1000']-1000*calibration_check['zero_error_probability']))<1e-10
    medals=json.loads((OUT/'medals/independent/validation.json').read_text())
    assert medals['passed']
    medal_summary=pd.read_csv(OUT/'medals/summary.csv')
    medal_facts=json.loads((OUT/'medals/facts.json').read_text())
    additional={}
    for name,path in [('finishing','finishing/independent_validation.json'),('wind_all','wind_all/independent_validation.json'),('scales','scales/independent_validation.json'),('search','search/independent_validation.json'),('end_of_day','end_of_day/independent_validation.json'),('new_analyses','new_analyses/validation.json'),('updated_analyses','updated_checks/validation.json'),('wind_and_start_analyses','wind_extended/validation.json'),('derived_statements','derived_statements/validation.json')]:
        additional[name]=json.loads((OUT/path).read_text());assert additional[name]['passed']
    for evidence_stage in ['shape','band','count','split']:
        result=json.loads((OUT/(evidence_stage+'_evidence/validation.json')).read_text());assert result['passed']
    rows=[]
    for r in ledger.to_dict('records'):
        status='FAIL';actual='not regenerated';source='';metric='';note=r['note']
        if r['scope'] in ['locator','metadata','definition','language']:
            status='PASS';actual='documented '+r['scope'];source='data/paper_numbers.csv'
            note=note or 'Declared identifier, metadata or definition; not a fitted empirical result.'
        elif r['expected']!='':
            keys=r['metrics'].split();missing=[key for key in keys if key not in metrics.index]
            assert not missing,(r['id'],missing)
            if keys:
                expected=float(r['expected']);metric=min(keys,key=lambda key:abs(float(metrics.loc[key,'value'])-expected))
                actual=float(metrics.loc[metric,'value']);source=str(metrics.loc[metric,'source'])
                # Legacy candidate lists retain their closest semantic binding;
                # the explicit two-shape span claim must agree with both shapes.
                deviations=[abs(float(metrics.loc[key,'value'])-expected) for key in keys]
                agrees=min(float(metrics.loc[key,'value'])for key in keys)>=expected if r.get('comparison')=='at_least'else max(float(metrics.loc[key,'value'])for key in keys)<=expected if r.get('comparison')=='at_most'else max(deviations)<=float(r['tolerance'])+1e-10
                status='PASS'if agrees else'FAIL'
                if len(keys)>1:actual='; '.join(format(float(metrics.loc[key,'value']),'.12g') for key in keys)
                note=note or ('Agrees at stated precision.' if status=='PASS' else 'Disagrees at stated precision.')
            else:note=note or 'No numerical source binding is available.'
        rows.append(dict(id=r['id'],line=r['line'],start=r['start'],end=r['end'],section=r['section'],paper_number=r['token'],regenerated=actual,status=status,scope=r['scope'],metric=metric,source=source,note=note))
    report=pd.DataFrame(rows);report.to_csv(OUT/'paper_number_report.csv',index=False,lineterminator='\n')
    target_rows=[]
    for name,key,expected,tolerance in targets:
        value=float(metrics.loc[key,'value']);target_rows.append(dict(target=name,paper=expected,regenerated=value,status='PASS' if abs(value-expected)<=tolerance+1e-10 else 'FAIL',source=metrics.loc[key,'source']))
    pd.DataFrame(target_rows).to_csv(OUT/'prospective_targets.csv',index=False,lineterminator='\n')
    checks=json.loads((OUT/'checks/status.json').read_text());extra=json.loads((OUT/'checks/prospective/validation.json').read_text());record=json.loads((OUT/'checks/record_lines/validation.json').read_text())
    assert all(r['exit_code']==0 for r in checks) and extra['passed'] and record['passed'] and common['passed'] and equations['passed']
    assert len(list((OUT/'figures').glob('figure_*.png')))==9
    for row in mapping:assert (OUT/'figures'/(row['output']+'.png')).is_file() and (OUT/'figures'/(row['output']+'.pdf')).is_file()
    failed=report[report.status.eq('FAIL')];empirical=report[report.scope.eq('estimate')]
    summary=dict(rows=len(report),pass_rows=int(report.status.eq('PASS').sum()),fail_rows=len(failed),empirical_rows=len(empirical),empirical_pass=int(empirical.status.eq('PASS').sum()),external_occurrences=len(external),figures=9,independent_check_programs=len(checks)+4+len(additional),equation_definition_checks=len(equations['checks']),equation_definition_failures=0,calibration_zero_error_gap=calibration_check['zero_error_odds_gap'],calibration_with_offset_uncertainty_gap=calibration_check['with_offset_uncertainty_odds_gap'],prospective_targets=len(target_rows),prospective_target_failures=sum(r['status']=='FAIL' for r in target_rows),complete_paper_match=failed.empty,execution_completed=True,single_paper=True)
    summary['evidence_source_reference_stage_checks']=4
    summary['timetable_control_checks']=len(timetable['checks'])
    summary['wording_source_checks']=len(wording['checks'])
    summary['random_championship_spread_definition_passed']=equations['random_championship_spread_check']['passed']
    summary['unverified_external_identification_judgments']=int(external.kind.str.startswith('unverified').sum())
    (OUT/'verification.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    notes=json.loads((ROOT/'data/audit_scope.json').read_text());outside=json.loads((ROOT/'data/external_statements.json').read_text())
    eod=pd.read_csv(OUT/'end_of_day/model_scoreboard.csv');eodrecord=pd.read_csv(OUT/'end_of_day/record.csv')
    lines=[f"{summary['pass_rows']} PASS and {summary['fail_rows']} FAIL of {summary['rows']} numeric/reference occurrences in the single paper.",
      'Execution success is separate from manuscript agreement. Definitions, locators and metadata are labeled; external evidence receives no numerical PASS.',
      f"Unverified numeric identification counts outside the ledger: {summary['unverified_external_identification_judgments']}. The exact 32-link lower bound is tabulated separately.",
      '', '## Exceptions and source limits', '', '| Line | Exact sentence | Interpretation |','|---:|---|---|']
    for r in notes:lines.append('| '+' | '.join(str(r[k]).replace('|','/') for k in ['line','sentence','interpretation'])+' |')
    lines+=['','## Retained end-of-day sensitivity','','This sensitivity remains an executed repository output; the current manuscript omits its former range. The end-of-day per-line all/no-review endpoints are 0.46 to 0.53, with early passing 11.15 to 11.43 percent. The three 17 July decisions stay cleared and no legal start is newly flagged under this variant.','', '| Policy | Wrong all / none settled | Early passing percent all / none | Reviews |','|---|---:|---:|---:|']
    for r in eod.itertuples():lines.append(f'| {r.policy} | {r.wrong_all_reviews:.12g} / {r.wrong_no_reviews:.12g} | {r.early_all_reviews_pct:.12g} / {r.early_no_reviews_pct:.12g} | {r.reviews:.12g} |')
    lines+=['','Calendar-prefix medians, exact-binomial intervals, decisions and all 20 modeled endpoints have an independent check in `end_of_day/independent_validation.json`. The primary model stage executes all 5,000-draw day-update variants; record replay tables are in `end_of_day/`.','','## Numeric failures','','| ID | Line | Printed | Regenerated | Source |','|---|---:|---|---|---|']
    for r in failed.itertuples():lines.append(f'| {r.id} | {r.line} | {r.paper_number} | {r.regenerated} | {r.source} |')
    lines+=['','## Nine equations and guard band','','| Equation | Definition | Status | Evidence |','|---:|---|---|---|']
    for r in equations['checks']:lines.append('| '+' | '.join(str(r[k]).replace('|','/') for k in ['equation','definition','status','details'])+' |')
    lines+=['','The championship model is fitted by maximum likelihood. The companion spread model uses REML. Equation 9 is structural algebra: a common delay cancels on subtraction, but the physical delay is not identified by that identity. The zero-offset-error modeled odds gap is 1.0; restoring offset uncertainty gives 1.89010527754. The lane fit groups 100 m and women’s 100 m hurdles on one start line.','','## Nine figures','','| Figure | Subject | Script | Files |','|---:|---|---|---|']
    for r in mapping:lines.append(f"| {r['number']} | {r['subject']} | `{r['script']}` | [PNG](figures/{r['output']}.png), [PDF](figures/{r['output']}.pdf) |")
    lines+=['','## External statements','','| Reference | Fact outside regeneration | Source |','|---|---|---|']
    for r in outside:lines.append('| '+' | '.join(str(r[k]).replace('|','/') for k in ['reference','fact','source'])+' |')
    lines+=['','All 26 bibliography entries are external. Every other external numeric token is in `data/external_facts.csv`. Published parameters, supplied judgments, broadcast annotations and historical protocol timing remain supplied evidence; execution recalculates their tabulations and arithmetic. The supplied tag table has 27 yes plus seven likely-match tags. After removing the 32 confirmed links, three provisional flags remain (IDs 15, 29 and 33). Exact DOI/study-ID/title comparison against the original primary-study table confirms 32 links; four search rows remain unresolved and one no tag has an exact title match. Search absence does not establish journal index coverage.','','## Every numeric/reference occurrence','','| ID | Line / position | Printed | Regenerated | Result | Scope | Source and interpretation |','|---|---|---|---|---|---|---|']
    for r in report.itertuples():
        evidence=(r.source+'; ' if r.source else '')+(r.metric+'; ' if r.metric else '')+r.note
        lines.append('| '+' | '.join(str(x).replace('|','/').replace('\n',' ') for x in [r.id,f'{r.line}:{r.start}',r.paper_number,r.regenerated,r.status,r.scope,evidence])+' |')
    lines+=['','## External occurrence ledger','','| Line | Kind | Token | Reason |','|---:|---|---|---|']
    for r in external.itertuples():lines.append('| '+' | '.join(str(getattr(r,k)).replace('|','/') for k in ['line','kind','token','reason'])+' |')
    lines+=['','DONE',''];(OUT/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
