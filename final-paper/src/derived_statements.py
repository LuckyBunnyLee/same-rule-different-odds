"""Executed arithmetic and scope checks for derived manuscript statements."""
from pathlib import Path
import os,json,ast,re
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])

def main():
    dest=OUT/'derived_statements';dest.mkdir(exist_ok=False);checks=[];metrics=[]
    def check(name,passed,detail):
        assert passed,(name,detail);checks.append(dict(check=name,passed=True,detail=detail))
    def add(name,value,source):metrics.append(dict(metric='derived.'+name,value=float(value),source=source,scope='executed derived-statement check'))
    summary=pd.read_csv(OUT/'wind_all/summary.csv').set_index('event')
    first=int(summary.loc['100m','changed_final_places']);second=int(summary.loc['110mH','changed_final_places']);total=int(summary.loc['ALL','changed_final_places'])
    check('Two events contribute eight of thirteen final changes',first+second==8 and total==13,dict(event_100m=first,event_110m_hurdles=second,combined=first+second,total=total))
    for key,value in [('finals.100m',first),('finals.110mH',second),('finals.combined',first+second),('finals.total',total)]:add(key,value,'wind_all/summary.csv#changed_final_places')
    plain=pd.read_csv(OUT/'wind_extended/pairs/plain-count.csv').set_index('event').loc['ALL'];numerator=int(plain.faster_in_favourable_wind);denominator=int(plain.pairs);percentage=100*numerator/denominator
    check('Two pairs out of three is the descriptive rounded share',round(percentage)==round(100*2/3),dict(numerator=numerator,denominator=denominator,percent=percentage,two_thirds_percent=100*2/3,absolute_percentage_point_error=abs(percentage-100*2/3),comparison='Both round to 67 percent; the exact fraction is 273/410, not exactly 2/3.'))
    for key,value in [('favourable.numerator',numerator),('favourable.denominator',denominator),('favourable.percent',percentage)]:add(key,value,'wind_extended/pairs/plain-count.csv#ALL')
    rules=['R0_current','R1_adjusted','R2_margin_10ms','R2_margin_20ms'];roll=pd.read_csv(OUT/'wind_extended/rules/uncertainty-rollup.csv');group=roll[roll.scope.eq('ALL')&roll.model.eq('own_estimate_normal')&roll.rule.isin(rules)].set_index('rule').loc[rules]
    record=pd.read_csv(OUT/'wind_extended/rules/record-rollup.csv');selected=record[record.scope.eq('ALL')&record.rule.isin(rules)];assert len(selected)==4 and selected.changed_automatic_places.eq(0).all()
    winner='R2_margin_10ms';mean=float(group.loc[winner,'expected_unfair']);others=group.drop(winner).expected_unfair.astype(float)
    check('One-hundredth margin minimizes mean loss among four automatic-preserving table rows',len(group)==4 and mean<others.min(),dict(compared_rules=rules,unrounded_means=group.expected_unfair.to_dict(),best_rule=winner,best_mean=mean,gap_to_second=float(others.min()-mean),ceiling_excluded='R4_ceiling can remove automatic qualifiers; comparison is the first four Table 4 rows.'))
    for key,value in [('own_margin.mean',mean),('own_margin.best',1),('own_margin.compared_rows',len(group)),('own_margin.gap',others.min()-mean)]:add(key,value,'wind_extended/rules/uncertainty-rollup.csv#own_estimate_normal/ALL/first-four')
    scope=json.loads((ROOT/'data/methods_scope.json').read_text());sentence=scope['section_2_8_sentence'];match=re.fullmatch(r'The tests of (.+) were written down before they were run\.',sentence);assert match
    labels=[re.sub(r'^the ','',x.strip())for x in re.split(',| and ',match[1])];mapping={'hold effect':('championships','model/hold.json'),'limits':('championships','model/limits.csv'),'guard band':('impact','impact/tables/paper_scoreboard_d.csv'),'literature audit':('literature','literature/audit_summary.json')}
    tree=ast.parse((ROOT/'run_all.py').read_text());tasks=next(n.value for n in ast.walk(tree)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='tasks'for t in n.targets));stages={ast.literal_eval(row.elts[0])for row in tasks.elts}
    available={label:dict(stage=mapping[label][0],output=mapping[label][1],executed_output_exists=(OUT/mapping[label][1]).is_file())for label in labels}
    check('Four declared analyses match Section 2.8 and executed output groups',len(labels)==len(set(labels))==4 and set(labels)==set(mapping)and all(mapping[label][0]in stages and available[label]['executed_output_exists']for label in labels),dict(labels=labels,outputs=available,scope='Checks enumeration and executed output correspondence; does not independently establish when the analysis plans were written.'))
    add('plan.count',len(labels),'data/methods_scope.json#section_2_8_sentence')
    grid=pd.read_csv(OUT/'comparison/alarm_grid.csv');minimums=sorted(grid.min_starts.unique().astype(int).tolist());shifts=sorted(grid.min_shift_ms.unique().astype(int).tolist())
    fn=next(n for n in ast.walk(ast.parse((ROOT/'src/prospective.py').read_text()))if isinstance(n,ast.FunctionDef)and n.name=='alarms');clauses=fn.body[0].value.values
    default_n=ast.literal_eval(clauses[0].comparators[0]);default_shift=ast.literal_eval(clauses[1].comparators[0])
    check('Default alarm coordinates are the middle of each three-value grid',len(minimums)==len(shifts)==3 and len(grid)==9 and len(set(zip(grid.min_starts,grid.min_shift_ms)))==9 and default_n==minimums[1] and default_shift==shifts[1],dict(start_counts=minimums,shift_thresholds_ms=shifts,executed_default_starts=default_n,executed_default_shift_ms=default_shift,grid_settings=len(grid)))
    check('No legal flags under any of the nine settings',grid.new_legal_flags.eq(0).all(),dict(settings=len(grid),maximum_new_legal_flags=int(grid.new_legal_flags.max())))
    for key,value in [('grid.middle_starts',default_n),('grid.middle_shift_ms',default_shift),('grid.settings',len(grid)),('grid.max_legal_flags',grid.new_legal_flags.max())]:add(key,value,'comparison/alarm_grid.csv; src/prospective.py#alarms')
    rounds=pd.read_csv(OUT/'wind_all/rounds.csv');excluded=rounds[~rounds.verified_replay];ties=excluded.raw_boundary_tie|excluded.adjusted_boundary_tie;non_tie=excluded[~ties]
    check('Non-reproducing round after cutoff-tie exclusions',len(excluded)==19 and int(ties.sum())==18 and len(non_tie)==1 and not non_tie.raw_reconstructs_q.any(),dict(excluded_rounds=len(excluded),cutoff_tie_rounds=int(ties.sum()),remaining_non_reproducing_rounds=len(non_tie),note='Raw-list mismatches overlap cutoff ties; the one remaining round is a disjoint count.'))
    add('wind.excluded_non_tie',len(non_tie),'wind_all/rounds.csv#excluded-without-raw-or-adjusted-cutoff-tie')
    pin=scope['table_a1_larger'];cells=[cell.strip()for cell in pin['row_text'].split('|')[1:-1]];reference=float(pin['printed_reference']);assert cells[0]=='Gap between worst and typical championship, current rule'and cells[1]==str(int(reference))+'-fold'and cells[3]==pin['cell_text']=='larger'
    shapes=pd.read_csv(OUT/'model/shape_summary.csv').set_index('family');ratios={family:float(shapes.loc[family,'probability_ratio'])for family in pin['families']}
    check('Both other distribution-shape gaps exceed the printed 48-fold reference',len(ratios)==2 and set(ratios)=={'slognorm','swald'}and all(value>reference for value in ratios.values()),dict(printed_reference=reference,regenerated_gaps=ratios,comparison='Strictly greater than the printed reference; unrounded fitted ratios, not rounded table values.'))
    add('shape_gap.printed_reference',reference,'data/methods_scope.json#table_a1_larger/printed_reference')
    for family,value in ratios.items():add('shape_gap.'+family,value,'model/shape_summary.csv#'+family+'/probability_ratio')
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False,lineterminator='\n');(dest/'validation.json').write_text(json.dumps(dict(passed=True,checks=checks,metrics=len(metrics)),indent=2)+'\n',encoding='utf-8');print(len(checks),'derived statement checks passed;',len(metrics),'metrics')
if __name__=='__main__':main()
