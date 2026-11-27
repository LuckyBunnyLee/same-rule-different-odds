"""End-of-day update sensitivity, with the printed original-rule review fallback."""
from pathlib import Path
import os,json
import numpy as np
import pandas as pd
import prospective as P
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])

def main():
    dest=OUT/'end_of_day';dest.mkdir()
    raw,_=P.load();tables=[];alarms=[]
    for version in ['L','W']:
        tl,al,_,_=P.replay(raw,version,lag='day');tables.append(tl);alarms.append(al)
    timeline=pd.concat(tables,ignore_index=True)
    timeline.to_csv(dest/'timeline.csv',index=False,lineterminator='\n')
    pd.concat(alarms,ignore_index=True).to_csv(dest/'alarms.csv',index=False,lineterminator='\n')
    score=pd.read_csv(OUT/'prospective/table_C.csv');score=score[score.cohort.eq('history_9')&score.policy.isin(['L','L_day','W','W_day'])]
    rows=[]
    for r in score.itertuples():
        rows.append(dict(policy=r.policy,championships=r.championships,wrong_all_reviews=r.wrong_flags_per_championship,wrong_no_reviews=r.wrong_flags_current_fallback,early_all_reviews_pct=r.early_starts_passing_pct,early_no_reviews_pct=r.early_passing_current_fallback_pct,reviews=r.reviews_per_championship))
    pd.DataFrame(rows).to_csv(dest/'model_scoreboard.csv',index=False,lineterminator='\n')
    base=pd.read_csv(OUT/'prospective/timeline.csv');record=[]
    for version in ['L','W']:
        z=timeline[timeline.version.eq(version)];b=base[base.version.eq(version)]
        near=z[z.championship.eq('WCH2022')&z.date.eq('2022-07-17')&z.ruling.eq('FS')&z.rt_ms.round().isin([95,93,99])]
        ref=b.set_index('start_id').loc[near.start_id]
        record.append(dict(version=version,new_legal_flags=int((z.ruling.eq('valid')&z.rt_ms.ge(100)&z.outcome.eq('timing flag')).sum()),cleared_flags=int((z.ruling.eq('FS')&z.rt_ms.lt(100)&z.outcome.eq('no timing flag')).sum()),reviews=int(z.review.sum()),eugene_july17_count=len(near),eugene_july17_cleared=int(near.outcome.eq('no timing flag').sum()),eugene_july17_outcomes_unchanged=near.outcome.tolist()==ref.outcome.tolist()))
        near.to_csv(dest/('eugene_july17_'+version+'.csv'),index=False,lineterminator='\n')
    pd.DataFrame(record).to_csv(dest/'record.csv',index=False,lineterminator='\n')
    print(json.dumps(dict(model=rows,record=record)),flush=True)
if __name__=='__main__':main()
