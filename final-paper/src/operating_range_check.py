"""Independent CSV/Decimal recount of the operating-range summaries."""
from pathlib import Path
from decimal import Decimal as D
import csv,json,time
TOL=D('1e-10')
def check(source,dest):
 source=Path(source);dest=Path(dest);start=time.monotonic()
 def read(name):
  with(source/name).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
 def key(r):return(r['early'],D(r['sd']),D(r['a']),D(r['w']))
 def num(r,c):return D(r[c])
 freq=[D(str(x))for x in json.loads((source/'scenario_manifest.json').read_text())['kappa']]
 f={key(r)+(r['rule'],):r for r in read('frontier_sensitivity-b.csv')if r['scope']=='nine'}
 base={r['rule']:r for r in read('frontier_base-b.csv')if r['scope']=='nine'};guard=next(r for r in read('frontier_fixed_limits.csv')if num(r,'fixed_limit_ms')==85)
 settings=['15_15','25_10'];rules={'current','verified'}|{r+'_'+s for s in settings for r in ['day','review','alarm_test']};strict=[];cur={}
 with(source/'attribution_calls-b.csv').open(encoding='utf-8-sig',newline='')as stream:
  for r in csv.DictReader(stream):
   if r['scope']!='nine'or r['rule']not in rules or not(D(0)<=num(r,'rho')<=D(1)):continue
   if r['rule']=='current':cur[key(r)+(num(r,'rho'),)]=r
   else:strict.append(r)
 expected={}
 def add(s,q,r,v):expected[s,q,r]=v
 for s in settings:
  group={r:r+'_'+s for r in ['day','review','alarm_test']};group['verified']='verified';any_kind=set();any_total=set();earliest={}
  for family,rule in group.items():
   cases=[r for k,r in f.items()if k[-1]==rule];assert len(cases)==240
   counts=dict(total_increased=0,total_strictly_lower=0,either_kind_increased=0,wrong_flags_increased=0,early_passing_increased=0);max_total=None;dw=[];dm=[]
   for r in cases:
    c=f[key(r)+('current',)];w=num(r,'W')-num(c,'W');m=num(r,'M')-num(c,'M');dw.append(w);dm.append(m)
    counts['wrong_flags_increased']+=w>TOL;counts['early_passing_increased']+=m>TOL;counts['either_kind_increased']+=w>TOL or m>TOL
    if family!='verified'and(w>TOL or m>TOL):any_kind.add(key(r))
    for prevalence in freq:
     diff=w+prevalence*m;counts['total_increased']+=diff>TOL;counts['total_strictly_lower']+=diff<-TOL;max_total=diff if max_total is None else max(max_total,diff)
     if family!='verified'and diff>TOL:any_total.add(key(r)+(prevalence,))
   for q,v in counts.items():add(s,'purpose.'+q,family,D(v))
   add(s,'purpose.maximum_total_delta',family,max_total);add(s,'purpose.maximum_W_delta',family,max(dw));add(s,'purpose.maximum_M_delta',family,max(dm));add(s,'purpose.maximum_wrong_flags',family,max(num(r,'W')for r in cases))
   for wrong in [D(0),D('.25')]:
    for only5 in ([False,True]if family=='verified'and wrong==D('.25')else[False]):
     first=None;mx=None
     for r in strict:
      if r['rule']!=rule or num(r,'w')!=wrong or only5 and num(r,'sd')!=5:continue
      c=cur[key(r)+(num(r,'rho'),)]
      for prevalence in freq:
       diff=num(r,'W')+num(r,'MR')+prevalence*num(r,'M')-num(c,'W')-num(c,'MR')-prevalence*num(c,'M');mx=diff if mx is None else max(mx,diff)
       if diff>TOL:first=num(r,'rho')if first is None else min(first,num(r,'rho'))
     suffix=('correct'if wrong==0 else'quarter_wrong')+('.sd5'if only5 else'');add(s,'strict.first_loss.'+suffix,family,first if first is not None else'never');add(s,'strict.maximum_delta.'+suffix,family,mx)
     if family!='verified'and not only5 and first is not None:earliest[wrong]=min(earliest.get(wrong,first),first)
   if family in ['alarm_test','verified']:
    for sd in [D(1),D(5)]:add(s,'reviews.sd'+str(sd),family,num(f[('uniform20',sd,D(1),D(0),rule)],'V'))
   r=base[rule]
   for label,g in [('fixed85',guard),('table_guard',base['guard_15.229819364'])]:
    for prevalence in [D('.05'),D('.5'),D(2)]:add(s,'cost_weight.'+label+'.frequency_'+str(float(prevalence)),family,(num(r,'W')-num(g,'W'))/(prevalence*(num(g,'M')-num(r,'M'))))
    for prevalence in [D('.05'),D(2)]:add(s,'cost_weight.scale.frequency_'+str(float(prevalence))+'.'+label,family,D('.5')/prevalence)
  add(s,'purpose.maximum_wrong_flags','current',max(num(r,'W')for k,r in f.items()if k[-1]=='current'))
  add(s,'purpose.any_rule_either_kind_increased','any_alarm_rule',D(len(any_kind)));add(s,'purpose.any_rule_total_increased','any_alarm_rule',D(len(any_total)))
  for wrong in [D(0),D('.25')]:add(s,'strict.first_loss.'+('correct'if wrong==0 else'quarter_wrong'),'any_alarm_rule',earliest.get(wrong,'never'))
 actual={}
 with(dest/'values.csv').open(encoding='utf-8',newline='')as f:
  for r in csv.DictReader(f):actual[r['setting'],r['quantity'],r['rule']]=r
 comparisons=[]
 for k,v in expected.items():
  r=actual[k];a=r['value'];numeric=isinstance(v,D);diff=D(a)-v if numeric else'';passed=abs(diff)<=TOL if numeric else a==v
  comparisons.append(dict(setting=k[0],quantity=k[1],rule=k[2],stage=a,independent=str(v),difference=str(diff),passed=passed,source_row=r['row_id']))
 with(dest/'independent_comparison.csv').open('x',encoding='utf-8',newline='')as f:w=csv.DictWriter(f,comparisons[0]);w.writeheader();w.writerows(comparisons)
 result=dict(passed=all(r['passed']for r in comparisons),compared=len(comparisons),failures=[r for r in comparisons if not r['passed']],nonzero_arithmetic_residuals=sum(bool(r['difference'])and D(r['difference'])!=0 for r in comparisons),maximum_residual=str(max(abs(D(r['difference']))for r in comparisons if r['difference']!='')),seconds=time.monotonic()-start,method='Independent standard-library CSV selection and Decimal arithmetic. No pandas, and none of the summary functions or tables of the first calculation.')
 with(dest/'independent_validation.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2);f.write('\n')
 return result
