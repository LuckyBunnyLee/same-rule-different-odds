from pathlib import Path
import os,sys,subprocess,json
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    dest=OUT/'checks';dest.mkdir()
    jobs=[('pairs',[ROOT/'data/starts.csv',OUT/'athletes/pairs/pair_summary_sorted_b.csv']),('lanes',[ROOT/'data/derived/rt_athletes.csv']),('lines_live',[ROOT/'data/derived/rt_athletes.csv',ROOT/'data/starts.csv']),('wind_recount',[])]
    result=[]
    for name,args in jobs:
        p=subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'checks'/f'{name}.py'),*map(str,args)],capture_output=True,text=True,encoding='utf-8')
        diagnostic=(p.stdout+p.stderr).replace(str(ROOT)+'\\','').replace(ROOT.as_posix()+'/','')
        (dest/(name+'.txt')).write_text(diagnostic,encoding='utf-8')
        assert p.returncode==0,p.stderr
        if name=='pairs':assert 'pairs differing from analysis: 0' in p.stdout
        result.append(dict(check=name,exit_code=p.returncode))
    (dest/'status.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
