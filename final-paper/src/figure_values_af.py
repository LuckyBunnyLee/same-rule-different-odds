"""Prepare plot values from the current executed stages, never seat snapshots."""
from figure_af_style import *
from scipy.stats import exponnorm
def main():
    dest=OUT/'figure_inputs';dest.mkdir(exist_ok=False)
    def save(df,name):df.to_csv(dest/name,index=False,float_format='%.15g',lineterminator='\n')
    def read(name):return pd.read_csv(OUT/'af_attribution/work'/name)
    base=read('frontier_base-b.csv');base['source_csv_row']=np.arange(len(base))+2
    sens=read('frontier_sensitivity-b.csv');sens['source_csv_row']=np.arange(len(sens))+2
    filters=sens.scope.eq('nine')&sens.early.eq('uniform20')&sens.sd.eq(2)&sens.w.eq(0)
    scoreboard=pd.read_csv(OUT/'comparison/model_scoreboard.csv');rows=[]
    mapping=[('current','Current rule','current'),('day_25_10','Fix 1, limit moved',None),('review_25_10','Fix 1, review only',None),('alarm_test_25_10','Fix 1, then a signal test',None),('installation','Fix 3, signal test before the meet','installation'),('ceiling_paper','Ceiling: every offset known','calibration')]
    for rule,label,stored in mapping:
        for settled in [1,0]:
            if stored:
                ix=int(np.flatnonzero(scoreboard.policy.eq(stored))[0]);r=scoreboard.iloc[ix]
                rows.append(dict(rule=rule,label=label,all_reviews_settled=settled,W=r.wrong_all_reviews if settled else r.wrong_no_reviews,M_pct=r.early_all_reviews_pct if settled else r.early_no_reviews_pct,V=r.reviews,source_file='scoreboard-v01.csv',source_csv_row=ix+2))
            else:
                r=sens[filters&sens.a.eq(settled)&sens.rule.eq(rule)].iloc[0]
                rows.append(dict(rule=rule,label=label,all_reviews_settled=settled,W=r.W,M_pct=r.M*100,V=r.V,source_file='frontier-sensitivity-v01.csv',source_csv_row=int(r.source_csv_row),row_id=r.row_id))
    save(pd.DataFrame(rows),'figure9-rule-points-v01.csv')
    # Preserve every existing point except the two Fix 3 marks.
    points=pd.DataFrame(rows)
    for a,file in [(1,'frontier_base-b.csv'),(0,'frontier_sensitivity-b.csv')]:
        frame=pd.read_csv(OUT/'af_attribution/work'/file,float_precision='round_trip');ix=frame.index[frame.scope.eq('nine')&frame.early.eq('uniform20')&frame.sd.eq(2)&frame.a.eq(a)&frame.w.eq(0)&frame.rule.eq('verified')][0];r=frame.loc[ix]
        mask=points.rule.eq('installation')&points.all_reviews_settled.eq(a)
        for col,value in dict(W=r.W,M_pct=r.M*100,V=r.V,source_file='frontier_base-b-v01.csv'if a else'frontier_sensitivity-b-v01.csv',source_csv_row=ix+2,row_id=r.row_id).items():points.loc[mask,col]=value
    save(points,'rule-points-v01.csv')

    guard=base[base.scope.eq('nine')&base.rule.str.startswith('guard_')].copy();guard['guard_ms']=guard.rule.str.removeprefix('guard_').astype(float);guard['M_pct']=100*guard.M;guard=guard.sort_values('guard_ms');save(guard,'figure9-guard-curve-v01.csv')
    paper=scoreboard[scoreboard.policy.eq('guard')].iloc[0];g=guard[np.isclose(guard.W,paper.wrong_all_reviews,atol=1e-11)&np.isclose(guard.M_pct,paper.early_all_reviews_pct,atol=1e-9)];assert len(g)==1;save(g,'figure9-paper-guard-v01.csv')
    fixed=read('frontier_fixed_limits.csv');fixed['source_csv_row']=np.arange(len(fixed))+2
    curve=[]
    for i,r in guard.reset_index(drop=True).iterrows():curve.append(dict(fixed_limit_ms=100-r.guard_ms,W=r.W,M_pct=r.M_pct,source_file='print-v27/fig10_guard_curve-v01.csv',source_csv_row=i+2,row_id=r.row_id,original_guard=True))
    for r in fixed[fixed.fixed_limit_ms.gt(100)|fixed.fixed_limit_ms.eq(94)].itertuples():curve.append(dict(fixed_limit_ms=r.fixed_limit_ms,W=r.W,M_pct=r.M_pct,source_file='inputs-v29/frontier_fixed_limits-v01.csv',source_csv_row=r.source_csv_row,row_id=r.row_id,original_guard=False))
    curve=pd.DataFrame(curve).sort_values('fixed_limit_ms',ascending=False).reset_index(drop=True);save(curve,'single-limit-curve-v01.csv');save(fixed[fixed.fixed_limit_ms.isin([94,115])],'new-marks-v01.csv')
    z=curve.sort_values('W');edge=.95;y=float(np.interp(edge,z.W,z.M_pct))
    save(pd.DataFrame([dict(role='offscale_115_indicator',x=edge,y_pct=y,arrow_from_x=.915,marked_limit_ms=115,marked_wrong_flags=float(fixed.loc[fixed.fixed_limit_ms.eq(115),'W'].iloc[0]),marked_early_pct=float(fixed.loc[fixed.fixed_limit_ms.eq(115),'M_pct'].iloc[0]),source_bracket_low='100 ms FL010',source_bracket_high='102.5 ms FL011')]),'offscale-arrow-v01.csv')
    errors=read('attribution_calls_base-b.csv');errors['source_csv_row']=np.arange(len(errors))+2
    errors=errors[errors.scope.eq('nine')&errors.rho.between(-1e-10,1+1e-10)&errors.rule.isin(['current','day_25_10','review_25_10','alarm_test_25_10'])].copy();errors['rho']=np.clip(errors.rho,0,1);errors['errors_per_championship']=errors.W+errors.MR+.5*errors.M
    np.testing.assert_allclose(errors.errors_per_championship,errors['E_kappa_0.5'],atol=1e-12);assert all(errors.groupby('rule').size()==21);save(errors,'figure10-rule-curves-v01.csv')
    cross=read('crossings_base.csv');cross['source_csv_row']=np.arange(len(cross))+2;cross=cross[cross.scope.eq('nine')&cross.kappa.eq(.5)&cross.rule.eq('day_25_10')];assert len(cross)==1;save(cross,'figure10-crossing-v01.csv')
    ref=js('model/reference.json')['M_exgauss']['params'];offsets=pd.read_csv(OUT/'model/offsets.csv');alpha=float(offsets.loc[offsets.championship.eq('WCH2022'),'offset_ms'].iloc[0])
    def cdf(ms):return exponnorm.cdf(np.asarray(ms)/1000,ref['tau']/ref['sigma'],loc=ref['mu'],scale=ref['sigma'])
    median=float(np.median(1000*cdf(100-offsets.offset_ms.to_numpy())));rho=np.linspace(0,1,401);count=1000*(cdf(100-alpha)-cdf(100-rho*alpha))
    save(pd.DataFrame(dict(rho=rho,eugene_legitimate_flagged_above_strict_per1000=count,typical_current_all_under100_per1000=median,eugene_to_typical_ratio_not_plotted=count/median,source_alpha_ms=alpha)),'figure10-call-curve-v01.csv')
    for a,b in [('medal_share_summary.csv','medal-shares-v01.csv'),('published_thousandths_thresholds.csv','photo-thresholds-v01.csv'),('eugene_rho_thresholds.csv','call-thresholds-v01.csv')]:save(read(a),b)
    decisions=pd.read_csv(OUT/'comparison/eugene_decisions.csv');cases=decisions[decisions.ruling.eq('FS')].sort_values('start_order');save(cases,'eugene-four-points.csv')
    old=pd.read_csv(OUT/'comparison/eugene_step_paths.csv').copy();old['order']='release';save(old,'release-label-paths.csv')
    result=dict(passed=True,input_role='Fresh calculated outputs only',reference_role='none',count_scale='per 1000',share_symbol='tau')
    (dest/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
