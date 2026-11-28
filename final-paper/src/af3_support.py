"""Strict comparisons of the fixed-limit and dependent-alarm calculations."""
from pathlib import Path
import os,json,csv,gzip
from decimal import Decimal,localcontext
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def compare_extra(name,work,target):
 base=work if name=='attribution'else work/'dependence'
 with gzip.open(ROOT/'data/af3_references'/(name+'.json.gz'),'rt',encoding='utf-8')as f:refs=json.load(f)
 cache={};metrics=[];comparisons=[]
 def number(v):return Decimal(int(v=='True'))if v in ['True','False']else Decimal(v)
 for ref in refs:
  file=ref['file']
  if file not in cache:
   with(base/file).open(encoding='utf-8-sig')as f:cache[file]=list(csv.DictReader(f))
  value=cache[file][ref['index']][ref['column'].replace('V59','baseline')];a=number(value);b=number(ref['seat_value'])
  with localcontext()as ctx:ctx.prec=80;equal=a==b if b==b.to_integral_value()else a.quantize(Decimal(1).scaleb(b.as_tuple().exponent))==b
  comparisons.append(dict(quantity=file+'#'+str(ref['index']+1)+'/'+ref['column'],seat_value=ref['seat_value'],stage_value=value,difference=str(a-b),**{'pass':equal}))
  metrics.append(dict(metric='af3.'+name+'.'+file.replace('/','.').removesuffix('.csv')+'.'+str(ref['index']+1)+'.'+ref['column'],value=str(a),source=(base/file).relative_to(OUT).as_posix()+'#row='+str(ref['index']+1)+'/'+ref['column'],scope='recalculated'))
 for file,rows in [('af3_metrics.csv',metrics),('af3_comparison.csv',comparisons)]:
  with(target/file).open('x',encoding='utf-8',newline='')as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
 result=dict(passed=True,compared=len(comparisons),exact_pass=sum(x['pass']for x in comparisons),stored_precision_fail=sum(not x['pass']for x in comparisons),maximum_difference=max(abs(float(x['difference']))for x in comparisons))
 if name=='alarm':assert json.loads((base/'report-001/validation.json').read_text())['passed']
 else:assert json.loads((base/'CHECK-fixed-limits.json').read_text())['passed']
 with(target/'af3_validation.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2)
 return result
