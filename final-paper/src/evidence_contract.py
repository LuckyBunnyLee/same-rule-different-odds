"""Compare regenerated aggregate evidence with the pinned source-analysis values."""
from pathlib import Path
import os,json,math
ROOT=Path(__file__).resolve().parents[1]
def validate(stage,metrics,dest):
    expected=json.loads((ROOT/'data/evidence_targets.json').read_text())[stage];actual={r['metric']:float(r['value'])for r in metrics};checks=[]
    for key,value in expected.items():
        found=actual.get(key);tolerance=1e-9*max(abs(value),.001);okay=found is not None and math.isfinite(found)and abs(found-value)<=tolerance
        checks.append(dict(metric=key,expected=value,regenerated=found,tolerance=tolerance,passed=okay))
    assert all(r['passed']for r in checks),[r for r in checks if not r['passed']]
    with(dest/'validation.json').open('x',encoding='utf-8')as f:json.dump(dict(passed=True,stage=stage,reference_checks=checks),f,indent=2);f.write('\n')
    print(stage+': '+str(len(checks))+' source-reference checks PASS',flush=True)
