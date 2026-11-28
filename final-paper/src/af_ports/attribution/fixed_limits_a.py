"""Fixed-limit continuation of the checked Purpose frontier; exclusive new writes."""
from evaluator_e import *

for name in ['frontier_fixed_limits.csv','RESULT-attrib-fixed-limits.md','CHECK-fixed-limits.json']:
 assert not (ROOT/name).exists(),name
inputs=['evaluator_e.py','attrib_core_a.py','templates-b.pkl','frontier_base-b.csv','scenario_manifest.json']
before={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in inputs}
e=Evaluator();base=read(ROOT/'frontier_base-b.csv');base=base[base.scope.eq('nine')&base.early.eq('uniform20')&base.sd.eq(2)&base.a.eq(1)&base.w.eq(0)]
limits=sorted(set(np.arange(80,120.0001,2.5).tolist()+[94.,115.]));scenario=dict(standard='P',rho=0.,early='uniform20',resolution=1.,wrong_review=0.,accuracy=2.)
rows=[]
for i,limit in enumerate(limits):
 key=f'fixed_{limit:g}';e.data['templates'][key]={}
 for champ in e.data['target']:
  e.data['templates'][key][champ]=[dict(sex=c['sex'],comp=c['comp'],n=c['n'],kind='static',F=point(limit),P=point(limit),B=point(limit)) for c in e.data['templates']['current'][champ]]
 v=e.aggregate(key,**scenario)
 # Separate direct formulas verify both the same field-count average and the
 # fixed early-start population, including when the limit is raised.
 directW=[];directM=[]
 for champ in e.data['target']:
  alpha=e.data['offsets'][champ];directW.append(sum(c['n']*e.cdf(c['sex'],limit,alpha,c['comp']) for c in e.data['templates']['current'][champ]));directM.append(float(np.clip((100+alpha-limit)/20,0,1)))
 assert abs(v['W']-np.mean(directW))<1e-12
 assert abs(v['M']-np.mean(directM))<1e-12
 assert v['MR']==0 and abs(v['V'])<1e-12
 rows.append(dict(row_id=f'FL{i+1:03d}',fixed_limit_ms=limit,W=v['W'],M=v['M'],M_pct=100*v['M'],V=v['V'],guard_equivalent_ms=100-limit,on_regular_2_5_ms_grid=bool(limit in np.arange(80,120.0001,2.5)),scope='nine',standard='P',early='uniform20',early_interval='[R_P-20,R_P); R_P=100+championship offset',a=1,w=0,sd_ms=2))
df=pd.DataFrame(rows)
checks=[]
for limit,rule in [(100.,'current'),(85.,'guard_15.000000000')]:
 q=df[df.fixed_limit_ms.eq(limit)].iloc[0];old=base[base.rule.eq(rule)].iloc[0]
 error={k:float(q[k]-old[k]) for k in ['W','M','V']};assert max(abs(v) for v in error.values())<1e-12
 checks.append(dict(limit_ms=limit,new_row=q.row_id,base_rule=rule,base_row=old.row_id,difference=error,passed=True))
assert df.W.is_monotonic_increasing and df.M.is_monotonic_decreasing
alarm_rules=['day_25_10','day_15_15','review_25_10','review_15_15','alarm_test_25_10','alarm_test_15_15'];alarms=base[base.rule.isin(alarm_rules)].copy();dominance=[]
for limit in [94.,115.]:
 q=df[df.fixed_limit_ms.eq(limit)].iloc[0]
 for _,a in alarms.iterrows():dominance.append(dict(limit_ms=limit,fixed_row=q.row_id,alarm_rule=a.rule,base_row=a.row_id,alarm_W=float(a.W),alarm_M=float(a.M),alarm_V=float(a.V),beats_on_both=bool(a.W<q.W and a.M<q.M)))
save('frontier_fixed_limits.csv',df)
output=[]
def source(q):return f'[frontier_fixed_limits.csv](frontier_fixed_limits.csv), {q.row_id}'
output.append(table(['Fixed limit','Wrong flags per championship W','Early starts passing M','Reviews per championship V','Own file and row'],[[f'{q.fixed_limit_ms:g} ms',f'{q.W:.6f}',f'{q.M:.9f} ({q.M_pct:.4f}%)',f'{q.V:g}',source(q)] for _,q in df[df.fixed_limit_ms.isin([94,115])].iterrows()]))
output.append('These points use the same evaluator, fitted fields and Purpose scenario as frontier_base-b.csv: the championship-mean aggregation, correctly settled reviews and the base test accuracy are unchanged. The fixed-limit policies themselves use no reviews or tests. See [fixed_limits_a.py](fixed_limits_a.py), scenario and the fixed-policy construction; [frontier_fixed_limits.csv](frontier_fixed_limits.csv), scope, standard, early, a, w and sd_ms columns. No literature lookup or new model fit was performed; the proposed limits are those specified in the follow-up.\n')
output.append('Early starts remain uniformly distributed over the 20 ms immediately below each championship\'s right Purpose limit R_P=100+alpha, regardless of the fixed policy limit. Raising the fixed limit does **not** move or redefine those early starts. Their passing share at a championship is clip((R_P−fixed_limit)/20,0,1), averaged equally over championships. Thus a raised policy limit can wrongly flag more legitimate responders while letting fewer of the unchanged early-start population pass. Source: [frontier_fixed_limits.csv](frontier_fixed_limits.csv), early_interval in every row; [fixed_limits_a.py](fixed_limits_a.py), directM.\n')
output.append('Neither proposed point is beaten on both W and M by any of the day-one-alarm alternatives in the base frontier. Each alarm alternative has fewer wrong flags than the raised proposed limit but passes more early starts; each passes fewer early starts than the lower proposed limit but has more wrong flags. This is dominance on those two error measures only; reviews are shown separately. The exact alarm comparison values are below; combine each with the proposed-point rows above.\n')
# Check the plain-language statements rather than assuming the intended result.
for limit in [94.,115.]:
 q=df[df.fixed_limit_ms.eq(limit)].iloc[0]
 assert not any(d['beats_on_both'] for d in dominance if d['limit_ms']==limit)
 if limit==94:assert (alarms.W>q.W).all() and (alarms.M<q.M).all()
 else:assert (alarms.W<q.W).all() and (alarms.M>q.M).all()
output.append(table(['Alarm-based rule','W','M (fraction)','V','Own source row'],[[q.rule,f'{q.W:.6f}',f'{q.M:.9f}',f'{q.V:.6f}',f'[frontier_base-b.csv](frontier_base-b.csv), {q.row_id}'] for _,q in alarms.iterrows()]))
output.append('The continuity checks passed to the stored precision. Differences below are new minus stored; the current-rule and guard-band values were not copied into the new curve.\n')
output.append(table(['Fixed-limit row','Base row','Difference W','Difference M','Difference V'],[[f'{c["limit_ms"]:g} ms: {c["new_row"]}',f'{c["base_rule"]}: {c["base_row"]}',f'{c["difference"]["W"]:.3g}',f'{c["difference"]["M"]:.3g}',f'{c["difference"]["V"]:.3g}'] for c in checks]))
output.append('Check source: [CHECK-fixed-limits.json](CHECK-fixed-limits.json), continuity_checks. The lower check is exactly a guard band of 15 ms; the original base also contains the separately rounded and unrounded paper guard widths.\n')
output.append('Plotted values for the figure seat follow. Use W on the horizontal axis and M on the vertical axis, or M_pct for a percentage axis. The regular curve includes every requested grid point; the extra study-proposed point is retained between its grid neighbors. Both proposed points are already in this single table, so no duplicate markers are needed. Positive guard_equivalent_ms means a lowered limit; negative means a raised limit.\n')
output.append(table(['Fixed limit (ms)','W','M (fraction)','M (%)','V','CSV row'],[[f'{q.fixed_limit_ms:g}',f'{q.W:.9f}',f'{q.M:.9f}',f'{q.M_pct:.6f}',f'{q.V:g}',q.row_id] for _,q in df.iterrows()]))
output.append('Source for all plotted rows: [frontier_fixed_limits.csv](frontier_fixed_limits.csv). Reproduction script: [fixed_limits_a.py](fixed_limits_a.py). The CSV retains additional precision and the equivalent guard width. Existing files were left unchanged.\n')
output.append('DONE\n')
with (ROOT/'RESULT-attrib-fixed-limits.md').open('x',encoding='utf-8',newline='\n') as f:f.write('\n'.join(output))
after={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in inputs};assert before==after
js('CHECK-fixed-limits.json',dict(passed=True,continuity_checks=checks,direct_formula_check_tolerance=1e-12,curve_W_increases=True,curve_M_decreases=True,all_fixed_V_zero=True,alarm_dominance_comparisons=dominance,existing_input_hashes_unchanged=before==after,input_hashes=before,report_last_line=(ROOT/'RESULT-attrib-fixed-limits.md').read_text(encoding='utf-8').splitlines()[-1]))
print(df[df.fixed_limit_ms.isin([85,94,100,115])][['row_id','fixed_limit_ms','W','M','V']].to_string(index=False));print('Both continuity checks and all direct-formula checks passed; no alarm-based rule dominates either proposed point.')
