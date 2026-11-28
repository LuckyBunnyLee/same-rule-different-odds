from pathlib import Path
import os,sys,json,subprocess,time,argparse,hashlib
ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(ROOT/'tmp')
os.environ['PYTHONDONTWRITEBYTECODE']='1'
os.environ['MPLCONFIGDIR']=str(ROOT/'tmp/matplotlib')
os.environ['PYTHONPATH']=str(ROOT/'src')
os.environ['SOURCE_DATE_EPOCH']='0'
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
(ROOT/'tmp').mkdir(exist_ok=True)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out');ap.add_argument('--no-download',action='store_true',help='Stop with instructions if the pinned input is absent.');a=ap.parse_args()
    if a.out:out=(ROOT/a.out).resolve()
    else:
        i=1
        while (ROOT/f'outputs/reproduction-{i:03}').exists():i+=1
        out=ROOT/f'outputs/reproduction-{i:03}'
    assert ROOT in out.parents
    out.mkdir(parents=True,exist_ok=False);os.environ['REPRO_OUTPUT_DIR']=str(out)
    runtime={r['path']for r in json.loads((ROOT/'data/runtime_manifest.json').read_text())}
    for r in json.loads((ROOT/'data/manifest.json').read_text()):
        if r['path']not in runtime:assert hashlib.sha256((ROOT/r['path']).read_bytes()).hexdigest()==r['sha256'],r['path']
    (out/'logs').mkdir();t=time.monotonic();stages=[]
    tasks=[('rebuild_inputs',['--no-download']if a.no_download else []),('championships', []),('limit_bootstrap', []),('scales', []),('scales_check', []),('force', []),('athletes_pairs', []),('athletes_distributions', []),('athletes_margins', []),('literature', []),('search_audit', []),('search_audit_check', []),('capture_recapture', []),('research_randomization', []),('finishing_speeds', []),('impact', []),('robustness', []),('prospective', []),('end_of_day', []),('end_of_day_check', []),('common_nine', []),('lanes', []),('lanes_uncertainty', []),('live', []),('wind',['--out',str(out/'wind')]),('wind_all', []),('wind_all_check', []),('wind_rounding', []),('wind_pairs', []),('wind_variants', []),('wind_repetition', []),('wind_stakes', []),('wind_rules', []),('wind_starts', []),('near_limit', []),('start_split', []),('start_select', []),('start_test', []),('wind_start_checks', []),('checks', []),('figure_data', []),('medals', []),('medals_check', []),('finishing', []),('finishing_check', []),('medal_margins', []),('line_shifts', []),('replay_evidence', []),('new_checks', []),('figures', []),('prospective_check', []),('record_check', []),('common_nine_check', []),('updated_checks', []),('equations', []),('calibration_check', []),('extension_metrics', []),('derived_statements', []),('shape_evidence', []),('band_evidence', []),('count_evidence', []),('split_evidence', []),('wording_checks', []),('attribution', []),('attribution_check', []),('operating_range', []),('alarm_validation', []),('statistical_checks', []),('wind_held_out', []),('lane_validation', []),('figure_values_af', []),('figure_attribution', []),('figure_07', []),('evidence', []),('paper_evidence', []),('verify', [])]
    for stage,args in tasks:
        print('Running '+stage,flush=True);start=time.monotonic()
        if stage=='wind':(out/'wind').mkdir()
        if stage.startswith('athletes_'):(out/'athletes').mkdir(exist_ok=True)
        stage_env=os.environ.copy()
        for key in ['REPRO_BUILD_INPUTS','REPRO_DOWNLOAD_ALLOWED']:stage_env.pop(key,None)
        if stage=='rebuild_inputs':stage_env.update(REPRO_BUILD_INPUTS='1',REPRO_DOWNLOAD_ALLOWED='0'if a.no_download else'1')
        p=subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'src'/f'{stage}.py'),*args],cwd=ROOT,env=stage_env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8')
        diagnostic=p.stdout.replace(str(ROOT)+'\\','').replace(ROOT.as_posix()+'/','')
        with (out/'logs'/f'{stage}.txt').open('x',encoding='utf-8') as f:f.write(diagnostic)
        stages.append(dict(stage=stage,exit_code=p.returncode,seconds=round(time.monotonic()-start,3)))
        print(('PASS ' if p.returncode==0 else 'FAIL ')+stage,flush=True)
        if stage=='rebuild_inputs' and p.returncode==0:
            for r in json.loads((ROOT/'data/manifest.json').read_text()):assert hashlib.sha256((ROOT/r['path']).read_bytes()).hexdigest()==r['sha256'],r['path']
        if p.returncode:
            print((out/'logs'/f'{stage}.txt').read_text(encoding='utf-8')[-4000:]);return p.returncode
    (out/'execution.json').write_text(json.dumps(dict(stages=stages,seconds=round(time.monotonic()-t,3)),indent=2)+'\n')
    print('Pipeline completed; inspect PASS/FAIL rows for paper agreement.',flush=True)
    print('Full report: '+str(out.relative_to(ROOT)/'REPORT.md'),flush=True)
    return 0
if __name__=='__main__':sys.exit(main())
