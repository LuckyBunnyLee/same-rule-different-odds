import os
from pathlib import Path
from attrib_core_a import *
def ids(d,p):
 d=d.copy();d.insert(0,'row_id',[f'{p}{i+1:04d}' for i in range(len(d))]);return d
base=lambda d:d[(d.early=='uniform20')&(d.sd==2)&(d.a==1)&(d.w==0)]
calls=read(ROOT/'record_calls_grid.csv');save('record_totals_summary.csv',ids(calls[calls.championship.eq('ALL')&calls.rho.isin([0,.25,.5,.75,1])],'D'))
slow=read(ROOT/'slow_line_counts.csv');raw=load_field();mapping={'100m':'100m_line','100mH':'100m_line','110mH':'110mH_line','200m':'200m_line','60m':'60m_line','60mH':'60m_line'};raw['line']=raw.event.map(mapping);ref=loadjs(VER/'model/reference.json');offsets=read(VER/'model/offsets.csv').set_index('championship');rows=[]
for r in slow.itertuples():
 g=raw[raw.championship.eq(r.championship)&raw.line.eq(r.line)&np.isfinite(raw.rt_ms)];row=r._asdict();row.pop('Index')
 for shift,label in [(float(offsets.loc[r.championship,'offset_ms']),'paper_champ_shift'),(r.alpha_ms,'line_shift')]:
  total=band=0.
  for (sex,comp),z in g.groupby(['sex','composition_ms']):
   p=ref[sex+'_exgauss']['params'];fn=lambda t:stats.exponnorm.cdf((t-shift-comp)/1000,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma'])
   total+=len(z)*fn(r.limit_ms);band+=len(z)*max(fn(r.limit_ms)-fn(100),0)
  row['expected_responders_below_using_'+label]=total;row['expected_recorded_legal_band_using_'+label]=band
 rows.append(row)
save('slow_line_counts-b.csv',ids(pd.DataFrame(rows),'S'))
# Aggregate model counts below the new limit are not conditional on the recorded >=100 ms selection.
ag=slow.groupby('rho',as_index=False).agg(observed_legal_below_limit=('observed_legal_below_limit','sum'),expected_all_responders_paper_model=('expected_responders_below_using_paper_champ_shift','sum'),expected_all_responders_line_model=('expected_responders_below_using_line_shift','sum'))
save('slow_line_totals.csv',ids(ag,'J'))
c=base(read(ROOT/'automatic_crossings-b.csv'));save('crossings_base.csv',ids(c.drop(columns='row_id'),'X'))
r=base(read(ROOT/'worst_case_regret-b.csv'));save('regret_base.csv',ids(r.drop(columns='row_id'),'B'))
regions=base(read(ROOT/'winning_regions-b.csv'));runs=[]
for key,z in regions.groupby(['scope','kappa']):
 z=z.sort_values('rho')
 for kind in ['best_rules','best_actionable_rules']:
  group=z[kind].ne(z[kind].shift()).cumsum()
  for _,v in z.groupby(group):runs.append(dict(scope=key[0],kappa=key[1],benchmark=kind,rho_grid_first=v.rho.iloc[0],rho_grid_last=v.rho.iloc[-1],winning_rules=v[kind].iloc[0],first_source_row=v.row_id.iloc[0],last_source_row=v.row_id.iloc[-1],interval_type='Inclusive grid endpoints, not interpolated continuous crossings'))
save('winning_regions_base.csv',ids(pd.DataFrame(runs),'I'))
allr=read(ROOT/'worst_case_regret-b.csv');ops=allr[(allr.scope=='nine')&allr.minimax_regret_operational];count=ops.groupby('rule').agg(scenarios=('row_id','size'),minimum_worst_regret=('worst_regret_operational','min'),maximum_worst_regret=('worst_regret_operational','max')).reset_index();save('minimax_sensitivity_summary.csv',ids(count,'U'))
# Verify the useful invariant of targeted review, conditional on correct settlements.
ac=read(ROOT/'attribution_calls-b.csv');a0=ac[ac.rule.eq('current')].set_index(['scope','early','sd','a','w','rho']);rr=ac[ac.rule.eq('review_25_10')&ac.w.eq(0)].copy();z=rr.join(a0[['W','MR','M']],on=['scope','early','sd','a','w','rho'],rsuffix='_current');d=(z.W+z.MR-z.W_current-z.MR_current);dm=z.M-z.M_current
save('targeted_review_invariant.csv',[dict(row_id='Q0001',scenario_rows=len(z),maximum_W_plus_MR_increase=d.max(),maximum_M_increase=dm.max(),minimum_W_plus_MR_change=d.min(),minimum_M_change=dm.min(),holds=bool(d.max()<1e-10 and dm.max()<1e-10),condition='w=0; a anywhere on specified grid; correct settlements know the right limit; rho full -0.5 to 1.5 grid')])
pur=read(ROOT/'purpose_test_response_share.csv');save('purpose_test_summary.csv',ids(pur[(pur.scope=='nine')&pur.rho.isin([0,.5,1])&(pur.a==1)&(pur.w==0)].drop(columns='row_id'),'Y'))
progress('summaries','Added compact crossing, winner-region, regret and record summaries; clarified the total modeled tail versus the observable legal band at slow lines; checked targeted-review non-harm under correct settlements across the full grid.')
