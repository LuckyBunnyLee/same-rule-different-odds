"""Confirmed overlap, residual supplied flags and conditional coverage estimates."""
from pathlib import Path
import os,json
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    dest=OUT/'capture_recapture';dest.mkdir();base=ROOT/'data/literature';old=pd.read_csv(base/'protocol-2026-09/audit_screening.csv');new=pd.read_csv(base/'search_audit.csv');links=pd.read_csv(base/'search_overlap_links.csv')
    n1=int(old.decision.eq('include').sum());n2=len(new);shared=len(links);assert links.search_id.is_unique and links.original_study_row.is_unique
    residual=new[~new.id.isin(links.search_id)];probable=residual[residual.in_original_40.eq('likely-match')];probable[['id','in_original_40']].to_csv(dest/'probable_flags.csv',index=False,lineterminator='\n')
    rows=[]
    # Overlap +2 is the specified sensitivity, not the residual flag count.
    for overlap in [shared,shared+2]:
        union=n1+n2-overlap;grid=np.arange(union,10001);accepted=grid[(hypergeom.cdf(overlap,grid,n1,n2)>=.025)&(hypergeom.sf(overlap-1,grid,n1,n2)>=.025)];lo=int(accepted[0]);hi=int(accepted[-1]);assert hi<grid[-1]
        for method,total in [('Lincoln-Petersen',n1*n2/overlap),('Chapman',(n1+1)*(n2+1)/(overlap+1)-1)]:rows.append(dict(overlap=overlap,method=method,estimated_total=total,ci95_total_low=lo,ci95_total_high=hi,audited_coverage_pct=100*n1/total,ci95_coverage_low_pct=100*n1/hi,ci95_coverage_high_pct=100*n1/lo,observed_union=union))
    pd.DataFrame(rows).to_csv(dest/'estimates.csv',index=False,lineterminator='\n')
    summary=dict(search1_included=n1,search2_included=n2,confirmed_overlap=shared,probable_additional_title_links=len(probable),probable_ids=probable.id.astype(int).tolist(),unmatched_new=len(residual)-len(probable),assumption='Independent searches in a closed eligible population with comparable capture probabilities. Shared indexes and citation seeds may violate this assumption; link/coding uncertainty is not in these intervals.')
    (dest/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');metrics=[]
    for k,v in summary.items():
        if isinstance(v,int):metrics.append(dict(metric='capture.'+k,value=float(v),source='capture_recapture/summary.json#'+k,scope='supplied coding recount'))
    for row in rows:
        for k,v in row.items():
            if k not in ['overlap','method']:metrics.append(dict(metric='capture.'+str(row['overlap'])+'.'+row['method'].split('-')[0].lower()+'.'+k,value=v,source='capture_recapture/estimates.csv#'+str(row['overlap'])+'/'+row['method']+'/'+k,scope='conditional capture-recapture model'))
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False,lineterminator='\n');print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
