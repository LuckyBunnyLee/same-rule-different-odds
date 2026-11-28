"""Six offline review analyses, their original seeds, and separate seat checks."""
from pathlib import Path
import os,sys,json,shutil,subprocess,time,csv,gzip,hashlib
from decimal import Decimal,InvalidOperation,localcontext
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
STAGES={
'attribution':['stage_base_a.py','stage_record_a.py','stage_times_a.py','prepare_alternate.py','stage_templates_b.py','stage_components_a.py','stage_refined_components_b.py','stage_comparisons_b.py','stage_thresholds_b.py','stage_purpose_test_a.py','stage_summaries_a.py','stage_robust_choice_a.py','stage_validation_b.py','stage_purpose_test_b.py','summary_tables.py','definition_checks.py','fixed_limits_a.py'],
'independent_attribution':['run_attrib_check-b.py','crosscheck.py'],
'alarm':['run_simulation_b.py','record_replay.py','analyze_grid_b.py','supplement.py','consequences_b.py','literal_pool.py','analyze_grid_c.py','supplement_c.py','consequences_c.py','training_only_selection.py','test_strict_selection.py','validate_analysis_b.py','report_tables.py','dep_baseline.py','dep_new.py','dep_finish.py'],
'statistics':['check_a.py','check_a-b.py','check_b.py','check_c.py','check_c-b.py','check_d.py','check_d2.py','check_e.py','check_f.py','check_g.py'],
'wind_held_out':['setup-b.py','part1-a.py','part2-a.py','part3-a.py','verify-c.py','report-c.py'],
'lane_validation':['scan_schemas.py','geometry_v01.py','part4_reference_v02.py','part4_evidence_v01.py','part2_saved_v01.py','part1_prediction_v01.py','part2_shape_v01.py','part3_controls_v02.py','prediction_checks_v01.py','contrast_studentized_v01.py','finish_checks_v02.py','validate_methods_v02.py']}
FOLDERS={'attribution':'af_attribution','independent_attribution':'checks/af_attribution','alarm':'af_alarm','statistics':'af_statistics','wind_held_out':'af_wind_held_out','lane_validation':'af_lane_validation'}

def decimal(s):
    try:
        if s in ['True','False']:return Decimal(int(s=='True'))
        if '_' in s:return None
        float(s) # numeric values only; labels are not measurements
        d=Decimal(s);return d if d.is_finite() else None
    except (InvalidOperation,ValueError):return None

def export(name,work,target):
    base=work/'results' if name=='alarm' else work/'results' if name=='independent_attribution' else work
    with gzip.open(ROOT/'data/af_references'/(name+'.json.gz'),'rt',encoding='utf-8') as f:refs=json.load(f)
    files={};metrics=[];comparisons=[];max_error=0.;failures=0
    for ref in refs:
        file=ref['file']
        if file not in files:
            with (base/file).open(encoding='utf-8-sig',newline='') as f:files[file]=list(csv.DictReader(f))
        value=files[file][ref['index']][ref['column']];sv=ref['seat_value'];a=decimal(value);b=decimal(sv)
        with localcontext() as c:
            c.prec=80;equal=a is not None and a.quantize(Decimal(1).scaleb(b.as_tuple().exponent))==b
        if b==b.to_integral_value():equal=a==b
        difference=str(a-b) if a is not None else ''
        failures+=not equal
        if a is not None:max_error=max(max_error,abs(float(a-b)))
        comparisons.append(dict(quantity=ref['quantity'],seat_value=sv,stage_value=value,difference=difference,**{'pass':equal}))
        metrics.append(dict(metric='af.'+name+'.'+ref['quantity'],value=str(a),source=(base/file).relative_to(OUT).as_posix()+'#row='+str(ref['index']+1)+'/'+ref['column'],scope='recalculated'))
    # The four requested definition answers are additional, executed evidence.
    if name=='attribution':
        for f in (work/'definitions').glob('*.csv'):
            with f.open(encoding='utf-8-sig',newline='') as h:rows=list(csv.DictReader(h))
            for i,r in enumerate(rows,1):
                for k,v in r.items():
                    if decimal(v) is not None:metrics.append(dict(metric='af.definitions.'+f.stem+'.'+str(i)+'.'+k,value=v,source=f.relative_to(OUT).as_posix()+'#row='+str(i)+'/'+k,scope='recalculated'))
    for file,rows in [('comparison.csv',comparisons),('metrics.csv',metrics)]:
        with (target/file).open('x',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return dict(compared=len(comparisons),exact_pass=len(comparisons)-failures,stored_precision_fail=failures,largest_absolute_difference=max_error,stored_precision_passed=failures==0,policy='Every failed stored-precision cell remains FAIL; execution success is separate from reference agreement.')

def run(name):
    target=OUT/FOLDERS[name];target.mkdir(parents=True,exist_ok=False)
    port=ROOT/('checks/af_attribution' if name=='independent_attribution' else 'src/af_ports/'+name)
    work=target/'work';shutil.copytree(port,work);(work/'tmp').mkdir();(target/'logs').mkdir()
    if name=='lane_validation':
        with (work/'authorization-v01.json').open('x',encoding='utf-8') as f:json.dump({'read_paths':[str(ROOT/'data/derived'/n)for n in ['rt_athletes.csv','races.csv']]},f)
    if name=='alarm':
        pins=[]
        for rel in ['data/starts.csv','data/derived/races.csv','src/day_rule.py','src/prospective.py']:
            p=ROOT/rel;pins.append(dict(row_id='PIN'+str(len(pins)+1),path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
        for rel in ['prospective/timeline.csv','start_selection/selection-input-f.csv','model/reference.json','impact/tables/field_composition.csv']:
            p=OUT/rel;pins.append(dict(row_id='PIN'+str(len(pins)+1),path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
        with (work/'INPUTS.json').open('x',encoding='utf-8') as f:json.dump(pins,f,indent=2)
    env=os.environ.copy();env.update(AF_REPO_ROOT=str(ROOT),AF_REPRO_OUTPUT=str(OUT),AF_STAGE_ROOT=str(target),NUMBA_NUM_THREADS='8',PYTHONDONTWRITEBYTECODE='1',REPRO_DENY_NETWORK='1')
    for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:env[k]='1'
    for k in ['TEMP','TMP','TMPDIR','MPLCONFIGDIR']:env[k]=str(work/'tmp')
    start=time.monotonic();stages=[]
    for program in STAGES[name]:
        args=['results'] if name=='alarm' else [str(work)] if name=='wind_held_out' and program=='setup-b.py' else []
        now=time.monotonic();p=subprocess.run([sys.executable,'-B','-X','utf8',str(work/program),*args],cwd=work,env=env,capture_output=True,text=True,encoding='utf-8')
        with (target/'logs'/(program+'.txt')).open('x',encoding='utf-8') as f:f.write((p.stdout+p.stderr).replace(str(ROOT)+'\\','').replace(ROOT.as_posix()+'/',''))
        stages.append(dict(program=program,exit_code=p.returncode,seconds=time.monotonic()-now))
        print(name,program,'PASS' if p.returncode==0 else 'FAIL',round(stages[-1]['seconds'],3),flush=True)
        if p.returncode:raise RuntimeError((p.stdout+p.stderr)[-4000:])
    comparison=export(name,work,target)
    extra=None
    if name in ['attribution','alarm']:
        from af3_support import compare_extra
        extra=compare_extra(name,work,target)
    validation=dict(passed=True,execution_completed=True,analysis=name,seconds=time.monotonic()-start,stages=stages,seat_comparison=comparison,reference_role='Validation targets only; numerical programs read original data and freshly generated repository fitted objects.',figures_changed=False,step3_extra=extra)
    with (target/'validation.json').open('x',encoding='utf-8') as f:json.dump(validation,f,indent=2)
    print(json.dumps(validation['seat_comparison']),flush=True)
