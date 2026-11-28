"""Independent numerical and scope reconciliation of attribution results."""
from pathlib import Path
import os,json
import pandas as pd,numpy as np
W=Path(__file__).resolve().parent;O=Path(os.environ['AF_REPRO_OUTPUT']);A=O/'af_attribution/work';B=W/'results';checks=[]
def record(label,difference,tolerance=1e-10):
    passed=abs(float(difference))<=tolerance
    checks.append(dict(check=label,difference=float(difference),tolerance=tolerance,passed=passed));assert passed,label
a=pd.read_csv(A/'eugene_rho_thresholds.csv');b=pd.read_csv(B/'item1_thresholds.csv')
for x in b.itertuples():
    y=a[a.start_id.eq(x.start_id)].iloc[0]
    for lhs,rhs in [('rho_star','rho_star'),('rho_star_low','rho_low'),('rho_star_high','rho_high')]:record(x.start_id+'.'+lhs,y[lhs]-getattr(x,rhs))
a=pd.read_csv(A/'medal_share_summary.csv');b=pd.read_csv(B/'item4_replay_totals.csv')
for x in b.itertuples():
    y=a[a.parent_lane_slope_ms.eq(3.8)&np.isclose(a.share_in_times,1-x.eps)].iloc[0]
    # One original winner cell uses Sobol integration; this second implementation
    # is exact. Compare at the report's four decimals, retaining the difference.
    record('medal_winners_eps_'+str(x.eps),y.expected_new_winners-x.expected_new_winner_finals,5e-5)
a=pd.read_csv(A/'record_calls_grid.csv');b=pd.read_csv(B/'item2_counts.csv');detail=pd.read_csv(B/'item2_start_ledger.csv')
offsets=pd.read_csv(A/'record_start_offsets.csv');subset=set(offsets.loc[offsets.resolution.eq('line'),'start_id']);coverage=[];corrected=[]
for x in b[b.scope.eq('ALL')].itertuples():
    full=detail[detail.rho.eq(x.rho)].copy();overlap=full[full.start_id.isin(subset)]
    def counts(z):
        flag=z.ruling.eq('FS')&z.reading_ms.lt(100)
        legal=z.ruling.eq('valid')&z.reading_ms.between(100,300)
        return int((flag&z.reading_ms.ge(z.limit_ms)).sum()),int((legal&z.reading_ms.lt(z.limit_ms)).sum())
    f,l=counts(overlap);ff,ll=counts(full)
    y=a[a.resolution.eq('line')&a.championship.eq('ALL')&a.rho.eq(x.rho)].iloc[0]
    record('record_overlap_clearances_rho_'+str(x.rho),y.flagged_readings_now_legal-f)
    record('record_overlap_new_legal_flags_rho_'+str(x.rho),y.legal_readings_now_under_limit-l)
    corrected.append(dict(rho=x.rho,flagged_readings_no_longer_flagged=ff,legal_readings_newly_flagged=ll,readings=len(full),start_lines=full[['championship','line']].drop_duplicates().shape[0],timing_flag_definition='FS numeric reading below 100 ms; unchanged label-only FS retained'))
    extra=full[~full.start_id.isin(subset)]
    for (c,line),z in extra.groupby(['championship','line']):
        ef,el=counts(z);coverage.append(dict(rho=x.rho,championship=c,line=line,omitted_from_primary_seat=len(z),actual_flags_cleared=ef,new_legal_flags=el,label_only_FS=int((z.ruling.eq('FS')&z.reading_ms.ge(100)).sum())))
for filename,rows in [('independent-crosschecks.csv',checks),('corrected-record-counts.csv',corrected),('primary-seat-scope-difference.csv',coverage)]:
    with (W/filename).open('x',encoding='utf-8',newline='')as f:pd.DataFrame(rows).to_csv(f,index=False,float_format='%.15g')
with (W/'independent-validation.json').open('x',encoding='utf-8')as f:json.dump(dict(passed=True,checks=len(checks),primary_record_readings=len(subset),full_record_readings=corrected[0]['readings'],full_start_lines=corrected[0]['start_lines'],finding='Primary seat maps indoor events to a label absent from the line-shift table, omitting both indoor lines. Its stored result is reproduced for comparison. The independent implementation includes all lines and supplies the corrected numerical-change counts. It also retains label-only FS, which never become a new numerical clearance.',corrected_record_source='corrected-record-counts.csv'),f,indent=2)
