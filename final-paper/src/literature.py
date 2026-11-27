from pathlib import Path
import os,sys,subprocess,json
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])/'literature'
def main():
    OUT.mkdir()
    for name in ['contrasts','placebos']:
        subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'src'/f'{name}.py'),'--out',str(OUT/name)],check=True)
    m=json.loads((OUT.parent/'model/model.json').read_text());u=round(m['u'],3);lo,hi=map(lambda x:round(x,3),m['u_ci'])
    rows=[]
    for n in range(1,51):
        c=1.96*np.sqrt(2/n)
        rows.append(dict(balanced_equivalent_n_per_group=n,F95_ms=c*u,F95_sd_ci_low_ms=c*lo,F95_sd_ci_high_ms=c*hi))
    pd.DataFrame(rows).to_csv(OUT/'noise_curve.csv',index=False)
    studies=pd.read_csv(ROOT/'data/literature/inventory.csv');findings=pd.read_csv(ROOT/'data/literature/findings.csv');rules=pd.read_csv(ROOT/'data/literature/rule_changes.csv')
    summary=dict(studies=len(studies),exposed=int(studies.exposed.astype(str).str.lower().isin(['true','1','yes']).sum()),exposed_findings=len(findings),rule_change_findings=len(rules),rule_directions=rules.reported_direction.value_counts().to_dict(),judgment_scope='Counts reproduce the supplied coding table; the coding judgments and literature search are not regenerated from raw articles.')
    (OUT/'audit_summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
