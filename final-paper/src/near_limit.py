"""Observed legal near-limit counts; no fitted reaction-time family."""
from pathlib import Path
from decimal import Decimal,InvalidOperation
import csv,json,hashlib,math,statistics
from scipy.stats import beta
import os
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])/'near_limit';OUT.mkdir(exist_ok=False)
SOURCE=ROOT/'data/starts.csv'
raw=list(csv.DictReader(SOURCE.open(newline='',encoding='utf-8-sig')))
champs=sorted({r['championship'] for r in raw},key=lambda c:min((r['date'] for r in raw if r['championship']==c and r['date']),default=c))
assert len(champs)==18
def legal(r):
    try:return r['ruling']=='valid' and Decimal('.100')<=Decimal(r['rt'])<=Decimal('.300')
    except InvalidOperation:return False
def cp(k,n,alpha):
    return (0. if k==0 else float(beta.ppf(alpha/2,k,n-k+1)),1. if k==n else float(beta.ppf(1-alpha/2,k+1,n-k)))
def ratio(a,b):return a/b if b else math.inf if a else math.nan
def save(name,rs):
    with (OUT/name).open('x',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
counts=[];comparisons=[]
for pop in ['both sexes','men']:
    groups={c:[r for r in raw if r['championship']==c and legal(r) and (pop=='both sexes' or r['sex']=='M')] for c in champs}
    for c in champs:
        counts.append(dict(population=pop,championship=c,n=len(groups[c]),**{f'under_{t}':sum(Decimal(r['rt'])*1000<t for r in groups[c]) for t in [105,110,115,120]}))
    table=[r for r in counts if r['population']==pop];e=next(r for r in table if r['championship']=='WCH2022');tok=next(r for r in table if r['championship']=='WCH2025');others=[r for r in table if r!=e]
    for t in [105,110,115,120]:
        key=f'under_{t}';ke=e[key];ne=e['n'];ko=sum(r[key] for r in others);no=sum(r['n'] for r in others)
        # Bonferroni simultaneous exact binomial confidence sets, transformed to RR.
        le,ue=cp(ke,ne,.05/2);lo,uo=cp(ko,no,.05/2)
        intervals={r['championship']:cp(r[key],r['n'],.05/18) for r in table}
        l18=statistics.median([x[0] for x in intervals.values()]);u18=statistics.median([x[1] for x in intervals.values()])
        le18,ue18=intervals['WCH2022'];l17=statistics.median([intervals[r['championship']][0] for r in others]);u17=statistics.median([intervals[r['championship']][1] for r in others])
        m18=statistics.median([r[key]/r['n'] for r in table]);m17=statistics.median([r[key]/r['n'] for r in others])
        comparisons.append(dict(population=pop,under_ms=t,eugene_k=ke,eugene_n=ne,eugene_share=ke/ne,other17_k=ko,other17_n=no,other17_share=ko/no,pooled_ratio=ratio(ke/ne,ko/no),pooled_ci_low=ratio(le,uo),pooled_ci_high=ratio(ue,lo),median18_share=m18,median18_ratio=ratio(ke/ne,m18),median18_ci_low=ratio(le18,u18),median18_ci_high=ratio(ue18,l18),median_other17_share=m17,median_other17_ratio=ratio(ke/ne,m17),median_other17_ci_low=ratio(le18,u17),median_other17_ci_high=ratio(ue18,l17),tokyo_k=tok[key],tokyo_n=tok['n'],tokyo_share=tok[key]/tok['n']))
assert sum(r['n'] for r in counts if r['population']=='both sexes')==6408
assert sum(r['n'] for r in counts if r['population']=='men')==3472
save('B-counts-f.csv',counts);save('B-comparisons-f.csv',comparisons)
result=dict(source=SOURCE.relative_to(ROOT).as_posix(),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),legal_definition='ruling valid, 0.100 through 0.300 s inclusive; strict threshold comparisons using Decimal',thresholds_ms=[105,110,115,120],ci_method='Conservative exact 95% confidence sets for risk ratios via simultaneous Clopper-Pearson bounds. Pooled comparator: two 97.5% marginal intervals. Median comparator: eighteen (1-0.05/18) marginal intervals, median of lower and upper bounds, ratio interval transformed from same joint set. Median over all 18 is primary; median over other 17 also supplied.',counts=counts,comparisons=comparisons)
with (OUT/'B-results-f.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=True)
