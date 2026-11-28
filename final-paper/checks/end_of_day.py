"""Independent calendar-prefix medians, exact-binomial intervals and decisions."""
from pathlib import Path
from math import comb,floor
import os,json,csv
from datetime import time
import numpy as np
import pandas as pd
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
ROOT=Path(__file__).resolve().parents[1]
clock={r['race_id']:(r['date'],time.fromisoformat(r['sched_start_local']),int(r['heat']),r['race_id'])for r in csv.DictReader((ROOT/'data/derived/races.csv').open(encoding='utf-8'))}
t=pd.read_csv(OUT/'end_of_day/timeline.csv');checked=0
for (_,champ),z in t.groupby(['version','championship']):
    ids=z.drop_duplicates('race_id').race_id.tolist();assert ids==sorted(ids,key=lambda rid:clock[rid])
for (version,champ,scope),g in t.groupby(['version','championship','scope']):
    history=[];active=False
    for date,z in g.groupby('date',sort=True):
        n=len(history);v=sorted(history);m=float(np.median(v)) if n else np.nan
        if n>=6:
            mass=0;k=0
            while True:
                mass+=comb(n,k)
                if mass/(1<<n)>=.025:break
                k+=1
            lo=v[k-1];hi=v[n-k]
        else:lo=-np.inf;hi=np.inf
        assert z.prior_n.eq(n).all() and z.active.eq(active).all()
        assert (z.estimate_ms.isna().all() if not n else np.max(np.abs(z.estimate_ms-m))<1e-9)
        cut=floor(100+m+.5) if active else 100.
        lower=cut+lo-m if active else cut;upper=cut+hi-m if active else cut
        assert np.max(np.abs(z.limit_ms-cut))<1e-9
        assert np.max(np.abs(z.review_low_ms-lower))<1e-9 and np.max(np.abs(z.review_high_ms-upper))<1e-9
        review=active&z.rt_ms.notna()&z.rt_ms.between(lower,upper)
        assert review.eq(z.review).all()
        history.extend(z.difference_ms.dropna().tolist());n=len(history);v=sorted(history)
        if n>=25:
            mass=0;k=0
            while True:
                mass+=comb(n,k)
                if mass/(1<<n)>=.025:break
                k+=1
            active=active or (abs(float(np.median(v)))>10 and (v[k-1]>0 or v[n-k]<0))
        checked+=len(z)
a=pd.read_csv(OUT/'end_of_day/model_scoreboard.csv');d=pd.read_csv(OUT/'prospective/model_by_championship.csv')
for r in a.itertuples():
    z=d[d.championship.isin(t.championship.unique())&d.policy.eq(r.policy)]
    assert z.championship.nunique()==9
    for field,col,factor in [('wrong_all_reviews','wrong',1),('wrong_no_reviews','wrong_current_fallback',1),('early_all_reviews_pct','early',100),('early_no_reviews_pct','early_current_fallback',100),('reviews','review',1)]:
        assert abs(getattr(r,field)-z[col].mean()*factor)<1e-9
result=dict(passed=True,decisions_checked=checked,calendar_prefix_only=True,model_endpoints_checked=20,unsettled_review_fallback='original 100 ms rule')
(OUT/'end_of_day/independent_validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
