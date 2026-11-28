"""Arithmetic operating ranges from this run's attribution sensitivity tables."""
from pathlib import Path
import os,json,hashlib,time,math
import numpy as np,pandas as pd

EPS=1e-10
SETTINGS=['15_15','25_10']
FILES=['frontier_sensitivity-b.csv','frontier_base-b.csv','frontier_fixed_limits.csv','attribution_calls-b.csv','scenario_manifest.json','scenario_manifest-b.csv']
def generate(source,dest):
 begin=time.monotonic();source=Path(source);dest=Path(dest);dest.mkdir(parents=True,exist_ok=False)
 manifest=json.loads((source/'scenario_manifest.json').read_text());frequencies=np.asarray(manifest['kappa'],float)
 manifest_ids=pd.read_csv(source/'scenario_manifest-b.csv').set_index('key').row_id.to_dict()
 f=pd.read_csv(source/'frontier_sensitivity-b.csv',float_precision='round_trip');f=f[f.scope.eq('nine')].copy()
 b=pd.read_csv(source/'frontier_base-b.csv',float_precision='round_trip');b=b[b.scope.eq('nine')].copy()
 fixed=pd.read_csv(source/'frontier_fixed_limits.csv',float_precision='round_trip')
 wanted={'current','verified'}|{family+'_'+s for s in SETTINGS for family in ['day','review','alarm_test']}
 parts=[]
 for chunk in pd.read_csv(source/'attribution_calls-b.csv',chunksize=150000,float_precision='round_trip'):
  parts.append(chunk[chunk.scope.eq('nine')&chunk.rule.isin(wanted)&chunk.rho.ge(-EPS)&chunk.rho.le(1+EPS)])
 strict=pd.concat(parts,ignore_index=True);strict['rho']=strict.rho.round(10)
 axes=['early','sd','a','w'];values=[];checks=[];witnesses=[]
 def put(setting,name,rule,value,unit,file,rows,selector,arithmetic='',note=''):
  rid='O'+str(len(values)+1).zfill(5)
  ids=sorted(set(str(x)for x in rows));values.append(dict(row_id=rid,setting=setting,quantity=name,rule=rule,value=value,unit=unit,source_file=file,source_rows=';'.join(ids),selector=selector,arithmetic=arithmetic,note=note));return rid
 def check(setting,name,ok,actual,expected,required=True):checks.append(dict(setting=setting,check=name,passed=bool(ok),actual=actual,expected=expected,required=bool(required)))
 def cite(rows):return rows.row_id.astype(str).tolist()
 def witness(rid,frame,comparison_col='row_id_current'):
  for r in frame.to_dict('records'):
   witnesses.append(dict(result_row=rid,source_row=r.get('row_id',''),comparison_row=r.get(comparison_col,''),early=r.get('early',''),sd=r.get('sd',''),a=r.get('a',''),w=r.get('w',''),rho=r.get('rho',''),frequency=r.get('frequency',''),rule_value=r.get('E',''),current_value=r.get('E_current',''),difference=r.get('delta',''),W=r.get('W',''),MR=r.get('MR',''),M=r.get('M',''),W_current=r.get('W_current',''),MR_current=r.get('MR_current',''),M_current=r.get('M_current',''),wrong_flag_delta=r.get('dW',''),early_share_delta=r.get('dM','')))
 def joined(frame,keys):
  cur=frame[frame.rule.eq('current')][keys+['row_id','W','MR','M']]
  assert not cur.duplicated(keys).any()
  return frame.merge(cur,on=keys,suffixes=('','_current'),validate='many_to_one')
 p=joined(f,axes);l=joined(strict,axes+['rho'])
 coverage=f[axes].drop_duplicates();assert len(coverage)==240
 assert set(coverage.early)==set(manifest['early_shapes'])and set(coverage.sd)==set(manifest['test_sd_ms'])and set(coverage.a)==set(manifest['a'])and set(coverage.w)==set(manifest['w'])
 assert np.allclose(sorted(strict.rho.unique()),np.arange(21)*.05,atol=1e-12)
 assert not f.duplicated(axes+['rule']).any()and not strict.duplicated(axes+['rho','rule']).any()
 base_selector="scope=nine, early=uniform20, sd=2, a=1, w=0"
 for setting in SETTINGS:
  method_rules={family:family+'_'+setting for family in ['day','review','alarm_test']};method_rules['verified']='verified'
  for name,val,unit in [('dial_combinations',len(coverage),'combinations'),('frequency_combinations',len(coverage)*len(frequencies),'combinations'),('early_patterns',len(manifest['early_shapes']),'patterns'),('test_errors',len(manifest['test_sd_ms']),'errors'),('review_shares',len(manifest['a']),'shares'),('wrong_review_shares',len(manifest['w']),'shares'),('frequencies',len(frequencies),'frequencies'),('response_shares',strict.rho.nunique(),'shares'),('response_step',.05,'response share'),('response_min',float(strict.rho.min()),'response share'),('response_max',float(strict.rho.max()),'response share'),('model_championships',manifest['model_championships'],'championships'),('minimum_starts',int(setting.split('_')[0]),'returning starts'),('minimum_shift',int(setting.split('_')[1]),'ms')]:
   put(setting,'design.'+name,'all',val,unit,'scenario_manifest-b.csv',['M'+str(i).zfill(3)for i in range(1,len(manifest)+1)],'axes in scenario manifest','product of independent axis lengths'if'combinations'in name else'axis cardinality or step')
  for key in ['kappa','test_sd_ms','a','w']:
   for i,val in enumerate(manifest[key],1):put(setting,'design.'+key+'.'+str(i),'all',val,'axis value','scenario_manifest-b.csv',[manifest_ids[key]],'key='+key,'declared axis value')
  for axis,expected in [('kappa',[.05,.2,.5,1.,2.]),('test_sd_ms',[1,2,3,5]),('a',[0,.5,.75,.9,1]),('w',[0,.1,.25])]:
   actual=list(manifest[axis]);check(setting,'declared_axis.'+axis,actual==expected,json.dumps(actual),json.dumps(expected))
  check(setting,'nine_championships',manifest['model_championships']==9,manifest['model_championships'],9)
  check(setting,'full_purpose_coverage',len(coverage)==240,len(coverage),240)
  check(setting,'full_strict_grid',strict.rho.nunique()==21,strict.rho.nunique(),21)
  for family,rule in method_rules.items():
   z=p[p.rule.eq(rule)].copy();assert len(z)==240
   z['dW']=z.W-z.W_current;z['dM']=z.M-z.M_current
   q=z.loc[z.index.repeat(len(frequencies))].copy();q['frequency']=np.tile(frequencies,len(z));q['E']=q.W+q.frequency*q.M;q['E_current']=q.W_current+q.frequency*q.M_current;q['delta']=q.E-q.E_current
   sources=cite(z)+z.row_id_current.astype(str).tolist()
   for label,mask,denom in [('total_increased',q.delta>EPS,1200),('total_strictly_lower',q.delta<-EPS,1200),('either_kind_increased',(z.dW>EPS)|(z.dM>EPS),240),('wrong_flags_increased',z.dW>EPS,240),('early_passing_increased',z.dM>EPS,240)]:
    rid=put(setting,'purpose.'+label,family,int(mask.sum()),'of '+str(denom),'frontier_sensitivity-b.csv',sources,'scope=nine, rule='+rule,'E=W+frequency*M; compare to current at identical early/sd/a/w',note='Comparison tolerance '+str(EPS))
    witness(rid,q[mask]if len(mask)==len(q)else z[mask])
   max_delta=float(q.delta.max());put(setting,'purpose.maximum_total_delta',family,max_delta,'errors/championship','frontier_sensitivity-b.csv',sources,'rule='+rule,'max(E-E_current)')
   put(setting,'purpose.maximum_W_delta',family,float(z.dW.max()),'wrong flags/championship','frontier_sensitivity-b.csv',sources,'rule='+rule,'max(W-W_current)')
   put(setting,'purpose.maximum_M_delta',family,float(z.dM.max()),'share early passing','frontier_sensitivity-b.csv',sources,'rule='+rule,'max(M-M_current)')
   peak=z[z.W.eq(z.W.max())];rid=put(setting,'purpose.maximum_wrong_flags',family,float(z.W.max()),'wrong flags/championship','frontier_sensitivity-b.csv',cite(peak),'rule='+rule,'max(W)');witness(rid,peak)
   if family=='day':check(setting,'day.maximum_W_occurs_with_quarter_wrong',bool(peak.w.eq(.25).all()),json.dumps(sorted(peak.w.unique().tolist())),.25,required=setting=='15_15')
   if family=='alarm_test':
    check(setting,'alarm.maximum_W_at_sd5',bool(peak.sd.eq(5).all()),json.dumps(sorted(peak.sd.unique().tolist())),5,required=setting=='15_15')
    check(setting,'alarm.maximum_W_no_reviews_settled',bool(peak.a.eq(0).all()),json.dumps(sorted(peak.a.unique().tolist())),0,required=setting=='15_15')
   for axis in ['sd','a','w']:
    put(setting,'purpose.maximum_wrong_flags.'+axis+'.min',family,float(peak[axis].min()),'axis value','frontier_sensitivity-b.csv',cite(peak),'all maximizing rows','minimum '+axis+' among ties')
    put(setting,'purpose.maximum_wrong_flags.'+axis+'.max',family,float(peak[axis].max()),'axis value','frontier_sensitivity-b.csv',cite(peak),'all maximizing rows','maximum '+axis+' among ties')
   check(setting,family+'.whole_offset_never_more_total',not(q.delta>EPS).any(),int((q.delta>EPS).sum()),0)
   check(setting,family+'.whole_offset_never_more_either',not((z.dW>EPS)|(z.dM>EPS)).any(),int(((z.dW>EPS)|(z.dM>EPS)).sum()),0,required=setting=='15_15')
   if family=='verified':check(setting,'verified.whole_offset_fewer_all',bool((q.delta<-EPS).all()),int((q.delta<-EPS).sum()),1200)
   # First loss is the earliest tested share over every other dial, not a base-case crossing.
   for wrong in [0.,.25]:
    zz=l[l.rule.eq(rule)&l.w.eq(wrong)].copy()
    for only5 in ([False,True]if family=='verified'and wrong==.25 else[False]):
     zz0=zz[zz.sd.eq(5)].copy()if only5 else zz.copy()
     expanded=zz0.loc[zz0.index.repeat(len(frequencies))].copy();expanded['frequency']=np.tile(frequencies,len(zz0))
     expanded['E']=expanded.W+expanded.MR+expanded.frequency*expanded.M;expanded['E_current']=expanded.W_current+expanded.MR_current+expanded.frequency*expanded.M_current;expanded['delta']=expanded.E-expanded.E_current
     losers=expanded[expanded.delta>EPS];share=float(losers.rho.min())if len(losers)else None;first=losers[losers.rho.eq(share)]if share is not None else losers
     suffix=('correct'if wrong==0 else'quarter_wrong')+('.sd5'if only5 else'')
     rid=put(setting,'strict.first_loss.'+suffix,family,share if share is not None else'never','response share','attribution_calls-b.csv',cite(first if share is not None else expanded)+(first if share is not None else expanded).row_id_current.astype(str).tolist(),'rule='+rule+', w='+str(wrong)+(', sd=5'if only5 else'')+', rho in [0,1]; all early/a/frequency settings','min rho where W+MR+frequency*M exceeds matching current by '+str(EPS),note='Tested grid endpoints only, no interpolation; never means no loss on this grid.');witness(rid,first)
     put(setting,'strict.maximum_delta.'+suffix,family,float(expanded.delta.max()),'errors/championship','attribution_calls-b.csv',cite(expanded[expanded.delta.eq(expanded.delta.max())])+expanded[expanded.delta.eq(expanded.delta.max())].row_id_current.astype(str).tolist(),'same selector as first loss','max(E-E_current)')
   if family in ['alarm_test','verified']:
    for sd in [1,5]:
     row=z[z.early.eq('uniform20')&z.sd.eq(sd)&z.a.eq(1)&z.w.eq(0)];assert len(row)==1
     put(setting,'reviews.sd'+str(sd),family,float(row.V.iloc[0]),'reviews/championship','frontier_sensitivity-b.csv',cite(row),'early=uniform20, a=1, w=0, sd='+str(sd),'V')
  alarm_rules=list(method_rules.values())[:3]
  allp=p[p.rule.isin(alarm_rules)].copy();allp['dW']=allp.W-allp.W_current;allp['dM']=allp.M-allp.M_current
  flags=allp.groupby(axes,dropna=False).apply(lambda z:bool(((z.dW>EPS)|(z.dM>EPS)).any()),include_groups=False)
  put(setting,'purpose.any_rule_either_kind_increased','any_alarm_rule',int(flags.sum()),'of 240','frontier_sensitivity-b.csv',cite(allp)+allp.row_id_current.tolist(),'the three alarm rules, all four dials','count dial combinations where any rule raises W or M')
  allq=allp.loc[allp.index.repeat(len(frequencies))].copy();allq['frequency']=np.tile(frequencies,len(allp));allq['delta']=allq.W+allq.frequency*allq.M-allq.W_current-allq.frequency*allq.M_current
  flags=allq.groupby(axes+['frequency']).delta.max().gt(EPS)
  put(setting,'purpose.any_rule_total_increased','any_alarm_rule',int(flags.sum()),'of 1200','frontier_sensitivity-b.csv',cite(allp)+allp.row_id_current.tolist(),'the three alarm rules, all dials and frequencies','count combinations where any rule raises total errors')
  for wrong in [0.,.25]:
   allr=l[l.rule.isin(alarm_rules)&l.w.eq(wrong)].copy();allr=allr.loc[allr.index.repeat(len(frequencies))].copy();allr['frequency']=np.tile(frequencies,len(allr)//len(frequencies));allr['E']=allr.W+allr.MR+allr.frequency*allr.M;allr['E_current']=allr.W_current+allr.MR_current+allr.frequency*allr.M_current;allr['delta']=allr.E-allr.E_current
   loses=allr[allr.delta>EPS];first=float(loses.rho.min())if len(loses)else None;firstrows=loses[loses.rho.eq(first)]if first is not None else loses
   rid=put(setting,'strict.first_loss.'+('correct'if wrong==0 else'quarter_wrong'),'any_alarm_rule',first if first is not None else'never','response share','attribution_calls-b.csv',cite(firstrows)+firstrows.row_id_current.tolist(),'any of the three alarm rules, w='+str(wrong),'earliest grid loss across rules and other dials',note='Distinguish first loss among the rules from the first loss of each individual rule.');witness(rid,firstrows)
  cur=f[f.rule.eq('current')];put(setting,'purpose.maximum_wrong_flags','current',float(cur.W.max()),'wrong flags/championship','frontier_sensitivity-b.csv',cite(cur[cur.W.eq(cur.W.max())]),'current across all dials','max(W)')
  # The literal 85 ms comparator is kept distinct from the fitted guard that prints as 85 ms.
  guards={'fixed85':fixed[fixed.fixed_limit_ms.eq(85)].iloc[0]}
  model_guard=b[b.rule.eq('guard_15.229819364')].iloc[0];guards['table_guard']=model_guard
  for guard_name,g in guards.items():
   for family,rule in method_rules.items():
    r=b[b.rule.eq(rule)];assert len(r)==1;r=r.iloc[0];den=float(g.M)-float(r.M);assert den>0
    for frequency in [.05,.5,2.]:
     weight=(float(r.W)-float(g.W))/(frequency*den)
     put(setting,'cost_weight.'+guard_name+'.frequency_'+str(frequency),family,weight,'wrongful flags per early start passing','frontier_base-b.csv; frontier_fixed_limits.csv',[r.row_id,g.row_id],base_selector+', frequency='+str(frequency)+', guard='+guard_name,'(W_rule-W_guard)/(frequency*(M_guard-M_rule))',note='Strictly cheaper above this weight; equal at it. fixed85 is literal 85 ms; table_guard uses the fitted guard displayed as 85 ms.')
    middle=(float(r.W)-float(g.W))/(.5*den)
    for frequency,target in [(.05,10.),(2.,.25)]:
     ratio=((float(r.W)-float(g.W))/(frequency*den))/middle
     put(setting,'cost_weight.scale.frequency_'+str(frequency)+'.'+guard_name,family,ratio,'multiple of base weight','frontier_base-b.csv; frontier_fixed_limits.csv',[r.row_id,g.row_id],'frequency='+str(frequency),'base frequency / frequency')
     check(setting,'cost_inverse_frequency.'+guard_name+'.'+family+'.'+str(frequency),abs(ratio-target)<1e-12,ratio,target)
 # Checks of the quoted rounded statements are required only at the named 15/15 setting.
 expectations=[('purpose.maximum_wrong_flags','day',.53,2),('purpose.maximum_wrong_flags','alarm_test',.60,2),('purpose.maximum_wrong_flags','current',.87,2),('strict.first_loss.correct','alarm_test',.90,2),('strict.first_loss.correct','review','never',None),('strict.first_loss.quarter_wrong','day',.65,2),('strict.first_loss.quarter_wrong','review',.75,2),('strict.first_loss.quarter_wrong','alarm_test',.65,2),('reviews.sd1','alarm_test',.02,2),('reviews.sd5','alarm_test',.34,2),('reviews.sd1','verified',.13,2),('reviews.sd5','verified',1.9,1),('strict.first_loss.correct','verified',.90,2),('strict.first_loss.quarter_wrong.sd5','verified',.40,2)]
 expectations += [('strict.first_loss.quarter_wrong','any_alarm_rule',.65,2),('purpose.any_rule_total_increased','any_alarm_rule',0,0),('purpose.any_rule_either_kind_increased','any_alarm_rule',0,0),('purpose.total_strictly_lower','verified',1200,0)]
 expectations += [('cost_weight.fixed85.frequency_0.5',r,v,p)for r,v,p in [('verified',.05,2),('review',1.2,1),('day',1.3,1),('alarm_test',1.6,1)]]
 comparison=[]
 for setting in SETTINGS:
  for quantity,rule,expected,places in expectations:
   row=next(x for x in values if x['setting']==setting and x['quantity']==quantity and x['rule']==rule);actual=row['value'];ok=actual=='never'if expected=='never'else isinstance(actual,(int,float))and round(actual,places)==expected
   check(setting,'quoted.'+quantity+'.'+rule,ok,actual,expected,required=setting=='15_15')
   comparison.append(dict(setting=setting,quantity=quantity,rule=rule,regenerated=actual,printed=expected,difference=actual-expected if isinstance(actual,(int,float))and isinstance(expected,(int,float))else'',agrees_at_printed_precision=ok,source_row=row['row_id']))
 frame=pd.DataFrame(values);frame.to_csv(dest/'values.csv',index=False)
 pd.DataFrame(witnesses).to_csv(dest/'witnesses.csv',index=False)
 pd.DataFrame(checks).to_csv(dest/'checks.csv',index=False);pd.DataFrame(comparison).to_csv(dest/'printed_comparison.csv',index=False)
 metrics=[]
 for r in values:
  if isinstance(r['value'],(int,float,np.integer,np.floating))and np.isfinite(r['value']):metrics.append(dict(metric='operating_range.'+r['setting']+'.'+r['quantity']+'.'+r['rule'],value=r['value'],source='operating_range/values.csv#'+r['row_id'],scope='arithmetic from freshly regenerated attribution tables'))
 pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False)
 result=dict(passed=all(c['passed']for c in checks if c['required']),seconds=time.monotonic()-begin,settings=SETTINGS,values=len(values),numeric_metrics=len(metrics),checks=len(checks),required_checks=sum(c['required']for c in checks),required_failures=[c for c in checks if c['required']and not c['passed']],informational_statement_failures=[c for c in checks if not c['required']and not c['passed']],inputs=[dict(file=f,sha256=hashlib.sha256((source/f).read_bytes()).hexdigest())for f in FILES],interpretation='At 15 starts/15 ms, the earliest tested loss is 0.65 for the moved limit and alarm followed by a test, and 0.75 for review. Each individual value and the collective first loss are required checks. The 25-start/10-ms comparison retains setting differences explicitly.',scope='Nine unweighted championships; P: W+frequency*M; L: W+MR+frequency*M. First loss is a minimum over all other stated dials on the 0:0.05:1 grid. No continuous interpolation. All decisions use tolerance 1e-10; raw deltas are exported. Cost weights distinguish literal 85 ms from the fitted approximately 85 ms guard.')
 with(dest/'validation.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2);f.write('\n')
 return result

def main():
 root=Path(__file__).resolve().parents[1];out=Path(os.environ['REPRO_OUTPUT_DIR']).resolve();assert root in out.parents
 result=generate(out/'af_attribution/work',out/'operating_range');print(json.dumps(result),flush=True)
 from operating_range_check import check
 independent=check(out/'af_attribution/work',out/'operating_range');print('Independent arithmetic check: '+json.dumps(independent),flush=True)
 if not result['passed']or not independent['passed']:raise SystemExit(1)
if __name__=='__main__':main()
