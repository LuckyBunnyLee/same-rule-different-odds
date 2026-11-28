import os
from pathlib import Path
"""Independent attribution recount. No repository code is imported or executed.

Create-only outputs: a rerun must use a fresh output directory and report name.
CSV source rows are one-based DATA rows (physical line = row + 1).
"""
import os
from pathlib import Path
import json
import math
import csv
import hashlib

HERE = Path(__file__).resolve().parent
OUT = HERE / 'results'
OUT.mkdir(exist_ok=False)
for key in ('TEMP', 'TMP', 'TMPDIR', 'MPLCONFIGDIR'):
    os.environ[key] = str(OUT)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import numpy as np
import pandas as pd
from scipy.special import ndtr
from scipy.integrate import quad
from scipy.optimize import brentq

ROOT = Path(os.environ['AF_REPO_ROOT'])
DATA = ROOT / 'data'
STORED = Path(os.environ['AF_REPRO_OUTPUT'])
SCRIPT = 'run_attrib_check-b.py'
manifest = []

def read_csv(path):
    raw = path.read_bytes()
    manifest.append({'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest()})
    frame = pd.read_csv(path)
    frame['_row'] = np.arange(1, len(frame)+1)
    return frame

def save_csv(name, records):
    f = pd.DataFrame(records)
    with (OUT / name).open('x', encoding='utf-8', newline='') as h:
        f.to_csv(h, index=False, float_format='%.15g')
    return f

def mdtable(headers, rows):
    return '\n'.join(['| '+' | '.join(headers)+' |',
                      '| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(map(str, r))+' |' for r in rows])

def f4(x):
    return f'{x:.4f}'

def rowlist(values):
    vals=sorted(set(int(x) for x in values))
    if not vals: return 'none'
    ranges=[]; start=prev=vals[0]
    for x in vals[1:]:
        if x==prev+1: prev=x
        else:
            ranges.append(str(start) if start==prev else f'{start}-{prev}')
            start=prev=x
    ranges.append(str(start) if start==prev else f'{start}-{prev}')
    return ', '.join(ranges)

starts = read_csv(DATA/'starts.csv')
shifts = read_csv(STORED/'line_shifts/all26.csv')
outdoor = read_csv(STORED/'line_shifts/outdoor24.csv')
offsets = read_csv(STORED/'model/offsets.csv')
finals = read_csv(STORED/'medals/finals.csv')
cases = read_csv(STORED/'medals/cases.csv')
refpath = STORED/'model/reference.json'
reftext = refpath.read_text(encoding='utf-8')
manifest.append({'path':str(refpath), 'sha256':hashlib.sha256(refpath.read_bytes()).hexdigest()})
ref = json.loads(reftext)['M_exgauss']['params']
mu, sigma, tau = [ref[k]*1000 for k in ('mu', 'sigma', 'tau')]
def cdf(x):
    # Distribution of Normal(mu,sigma) + independent Exponential(mean=tau).
    z=(x-mu)/sigma
    return float(ndtr(z)-math.exp(-(x-mu)/tau+sigma*sigma/(2*tau*tau))*ndtr(z-sigma/tau))

mapping = {'100m':'100m_line', '100mH':'100m_line', '110mH':'110mH_line',
           '200m':'200m_line', '60m':'indoor60_line', '60mH':'indoor60_line'}
starts['line']=starts.event.map(mapping)
starts['reading_ms']=pd.to_numeric(starts.rt, errors='coerce')*1000
shifts=shifts.rename(columns={'_row':'shift_row'})
joined=starts.merge(shifts[['championship','line','shift_ms','shift_row']],
                    on=['championship','line'], how='inner', validate='many_to_one')
joined['legal']=joined.ruling.eq('valid') & joined.reading_ms.between(100,300)
joined['flagged']=joined.ruling.eq('FS') & joined.reading_ms.notna()
grid=[0,.25,.5,.75,1]

# 1. Solve y < 100 + alpha*(1-rho), retaining the strict inequality.
eug=starts[(starts.championship=='WCH2022') & starts.ruling.eq('FS') &
           starts.reading_ms.between(93,99)].sort_values('reading_ms')
assert len(eug)==4
item1=[]
for _, s in eug.iterrows():
    a=shifts[(shifts.championship==s.championship)&(shifts.line==s.line)].iloc[0]
    transform=lambda alpha: 1+(100-s.reading_ms)/alpha
    assert a.ci95_high_ms<0
    item1.append(dict(start_id=s.start_id, starts_row=int(s._row), event=s.event,
        sex=s.sex, round=s['round'], reading_ms=s.reading_ms,line=s.line,
        alpha_ms=a.shift_ms,alpha_low=a.ci95_low_ms,alpha_high=a.ci95_high_ms,
        rho_star=transform(a.shift_ms),rho_low=transform(a.ci95_high_ms),
        rho_high=transform(a.ci95_low_ms),shift_row=int(a.shift_row)))
t1=save_csv('item1_thresholds.csv',item1)

# 2. All observed FS labels with a numeric reading; no reading is imputed.
six=shifts.reindex(shifts.shift_ms.abs().sort_values(ascending=False).index).head(6)
ledger=[]; counts=[]
for rho in grid:
    z=joined.copy()
    z['rho']=rho
    z['limit_ms']=100+z.shift_ms*(1-rho)
    z['flagged_at_or_above']=z.flagged & z.reading_ms.ge(z.limit_ms)
    z['legal_below']=z.legal & z.reading_ms.lt(z.limit_ms)
    cols=['_row','start_id','championship','event','sex','round','line','ruling',
          'reading_ms','shift_row','shift_ms','rho','limit_ms','legal','flagged',
          'flagged_at_or_above','legal_below']
    ledger.extend(z[cols].rename(columns={'_row':'starts_row'}).to_dict('records'))
    for label,sub in [('ALL',z)]+[(a.championship+'/'+a.line,
            z[(z.championship==a.championship)&(z.line==a.line)]) for _,a in six.iterrows()]:
        counts.append(dict(scope=label,rho=rho,
            flagged_at_or_above=int(sub.flagged_at_or_above.sum()),
            legal_below=int(sub.legal_below.sum()),
            eligible_flagged=int(sub.flagged.sum()),eligible_legal=int(sub.legal.sum()),
            starts_source_rows=rowlist(sub._row),shift_source_rows=rowlist(sub.shift_row)))
t2=save_csv('item2_counts.csv',counts)
save_csv('item2_start_ledger.csv',ledger)

# 3. Eq. 3: common men's first-round flat reference, overall championship offsets.
offsets['current_per_1000']=[1000*cdf(100-a) for a in offsets.offset_ms]
median_current=float(offsets.current_per_1000.median())
eoffset=offsets.loc[offsets.championship.eq('WCH2022')].iloc[0]
alpha=float(eoffset.offset_ms)
item3=[]
for rho in grid:
    limit=100+alpha*(1-rho)
    below_r=1000*cdf(limit-alpha)
    below100=1000*cdf(100-alpha)
    mass=max(0,below100-below_r)
    item3.append(dict(rho=rho,eugene_alpha_ms=alpha,recorded_limit_ms=limit,
        eugene_under_100_per_1000=below100,under_R_per_1000=below_r,
        under100_at_or_above_R_per_1000=mass,
        median_current_per_1000=median_current,multiple_median_current=mass/median_current))
t3=save_csv('item3_model.csv',item3)
save_csv('item3_offset_baselines.csv',offsets.to_dict('records'))

# 4. Exact integration, not sampled times. Official order conditions equal prints.
# Unique-print winners have at most one rival in support at g<=3.8; ties are integrated jointly.
groups={rid:z.sort_values('place').reset_index(drop=True) for rid,z in finals.groupby('race_id',sort=False)}
assert len(groups)==31
assert 'WCH2019-110mH-M-F-H1' not in groups

def winner_change(rid,g):
    z=groups[rid]; w=z.iloc[0]; others=z.iloc[1:]
    upper=w.time_cs*10+g*(w.lane-1)
    low=others.time_cs*10-10+g*(others.lane-1)
    active=others[low < upper-1e-10]
    if not len(active): return 0.
    tied=others[others.time_cs.eq(w.time_cs)]
    if len(tied):
        assert len(tied)==1
        j=tied.iloc[0]
        d=g*(w.lane-j.lane)
        remaining=others[others.index!=j.name]
        breaks=[10-max(d,0)]
        for _,r in remaining.iterrows():
            q=10*(r.time_cs-w.time_cs)-g*(w.lane-r.lane)
            breaks.extend([q,q+10])
        def survives(u):
            value=2/100*max(0.,10-u-max(d,0))
            for _,r in remaining.iterrows():
                q=10*(r.time_cs-w.time_cs)-g*(w.lane-r.lane)
                value*=min(1.,max(0.,(10-u+q)/10))
            return value
        ans=1-quad(survives,0,10,points=sorted(set(x for x in breaks if 0<x<10)),
                   epsabs=1e-13,epsrel=1e-13)[0]
        return 0. if abs(ans)<1e-13 else ans
    assert len(active)==1, (rid,g,'needs joint integration')
    j=active.iloc[0]
    d=g*(w.lane-j.lane)
    delta=10*(j.time_cs-w.time_cs)
    if delta==0:
        # Two independent uniform fractions, conditional on official gold < silver.
        assert int((z.time_cs==w.time_cs).sum())==2
        if d<=0: return 0.
        if d>=10: return 1.
        return 1-(1-d/10)**2
    # Integrate the rival's survival violation against the winner's uniform time.
    # With unique printed bins, official order imposes no extra restriction.
    assert delta>=10
    threshold=delta-d
    pts=[x for x in (threshold,threshold+10) if 0<x<10]
    probability=quad(lambda u: min(1.,max(0.,(u-threshold)/10))/10,
                     0,10,points=pts,epsabs=1e-13,epsrel=1e-13)[0]
    return float(probability)

replay=[]; totals=[]
for eps in grid[:-1]:
    g=3.8*(1-eps)
    ps=[]
    for rid,z in groups.items():
        prob=winner_change(rid,g)
        ps.append(prob)
        replay.append(dict(eps=eps,g_ms=g,race_id=rid,p_new_winner=prob,
                           finals_rows=rowlist(z._row)))
    totals.append(dict(eps=eps,g_ms=g,expected_new_winner_finals=sum(ps),
                       finals=31,finals_rows=rowlist(finals._row)))
assert abs(totals[0]['expected_new_winner_finals']-2.2702)<1e-10
assert all(winner_change(rid,0)==0 for rid in groups)
named=cases[(cases.g_ms==3.8)&(cases.p_winner>=.5)]
assert len(named)==3
thresholds=[]
for _,case in named.iterrows():
    rid=case.race_id
    g=brentq(lambda x:winner_change(rid,x)-.5,0,3.8,xtol=1e-13)
    thresholds.append(dict(race_id=rid,g_half_ms=g,p_at_threshold=winner_change(rid,g),
        cases_row=int(case._row),finals_rows=rowlist(groups[rid]._row)))
t4=save_csv('item4_replay_totals.csv',totals)
save_csv('item4_per_final.csv',replay)
t4b=save_csv('item4_half_probability.csv',thresholds)
# Verify independently computed control totals against stored output, only after finalizing.
stored_summary=read_csv(STORED/'medals/summary.csv')
stored_per=read_csv(STORED/'medals/per_final.csv')
for g in (2.5,3.8):
    own=sum(winner_change(rid,g) for rid in groups)
    old=float(stored_summary.loc[stored_summary.g_ms.eq(g),'expected_winner'].iloc[0])
    assert abs(own-old)<1e-10, (g,own,old)
    for _,x in stored_per[stored_per.g_ms.eq(g)].iterrows():
        assert abs(winner_change(x.race_id,g)-x.p_winner)<1e-10

# 5. Absolute point shifts, strict 'above', not confidence-limit tests.
assert len(outdoor)==24
item5=[]
for threshold in (10,20):
    selected=outdoor[outdoor.shift_ms.abs()>threshold]
    item5.append(dict(absolute_shift_above_ms=threshold,
        half_absolute_shift_above_ms=threshold/2,count=len(selected),total=24,
        outdoor24_rows=rowlist(selected._row),
        lines='; '.join(selected.championship+'/'+selected.line)))
t5=save_csv('item5_shift_counts.csv',item5)

# Report: each table provides source rows, plus full source membership ledgers.
report=[]
report.append('# Independent attribution-threshold recount\n')
report.append('Own implementation; no repository source code called or imported, no network, and the other attribution seat was not opened. All values below are conditional on the specified attribution split, not estimates of that split.\n')
report.append('Input aliases: `D/` = `'+str(DATA).replace('\\','/')+'/`; `O/` = `'+str(STORED).replace('\\','/')+'/`. CSV rows are one-based data records, excluding the header (physical text line = row + 1). JSON pointers identify records where no CSV row exists. Every calculation uses `'+SCRIPT+'`; full precision results and membership traces are in `results/`. Interval endpoints are displayed to four decimal places.\n')
report.append('## 1. Eugene false-start attribution thresholds\n')
report.append('For negative alpha, `rho* = 1 + (100-y)/alpha`, and the reading is strictly below `R(rho)` only when `rho > rho*`. At equality it is not below the limit. Transforming the alpha interval reverses its endpoint order.\n')
report.append(mdtable(['Reading / group','Start line','alpha ms [95% interval]','rho* [transformed interval]','Input file and row; script'],[
    [f'{r.reading_ms:.0f} ms; {r.sex} {r.event} {r["round"]}',r.line,
     f'{f4(r.alpha_ms)} [{f4(r.alpha_low)}, {f4(r.alpha_high)}]',
     f'{f4(r.rho_star)} [{f4(r.rho_low)}, {f4(r.rho_high)}]',
     f'D/starts.csv row {r.starts_row}; O/line_shifts/all26.csv row {r.shift_row}; {SCRIPT}'] for _,r in t1.iterrows()]))
report.append('\n## 2. Observed readings under the attribution-dependent limit\n')
report.append('F = recorded FS readings at or above R (would not be flagged by that numerical limit); L = recorded legal readings below R (would be newly flagged). FS labels with a numeric reading are retained even if that reading is already at least 100 ms. Legal means valid and 100-300 ms inclusive. The all-lines row covers every line in all26.csv, including the two indoor lines. The detailed lines are the six largest absolute point shifts.\n')
rows=[]
for _,r in t2.iterrows():
    ledger_rows=[i+1 for i,x in enumerate(ledger) if x['rho']==r.rho and
                 (r.scope=='ALL' or x['championship']+'/'+x['line']==r.scope)]
    rows.append([r.scope,f'{r.rho:g}',r.flagged_at_or_above,r.legal_below,
        f'O/line_shifts/all26.csv rows {r.shift_source_rows}; D/starts.csv source rows enumerated in results/item2_start_ledger.csv rows {rowlist(ledger_rows)}; {SCRIPT}'])
report.append(mdtable(['Line / scope','rho','F','L','Input file and row; script'],rows))
report.append(f'\nAcross the shifted lines there are {int(t2.iloc[0].eligible_flagged)} numeric FS readings and {int(t2.iloc[0].eligible_legal)} legal readings. `item2_counts.csv` also lists the exact eligible D/starts.csv rows for each table row; `item2_start_ledger.csv` records every original source row, limit and classification at every rho.\n')
report.append('## 3. Equation 3 legitimate-start probabilities\n')
report.append(f'The model uses the overall Eugene championship offset alpha = {f4(alpha)} ms, not the line-specific shifts of items 1-2. The reference is the untruncated latent ex-Gaussian fitted with truncation allowed in estimation: mu = {f4(mu)}, sigma = {f4(sigma)}, tau = {f4(tau)} ms. The mass requested is `1000*[F0(100-alpha)-F0(R-alpha)]`, with `R-alpha=100-rho*alpha`.\n')
median_sorted=offsets.sort_values('current_per_1000').iloc[8:10]
median_rows=rowlist(median_sorted._row)
report.append(mdtable(['rho','R ms','Eugene under 100 /1,000','Eugene under 100 AND >=R /1,000','Median championship current /1,000','Multiple of median current','Input file and row; script'],[
    [f'{r.rho:g}',f4(r.recorded_limit_ms),f4(r.eugene_under_100_per_1000),
     f4(r.under100_at_or_above_R_per_1000),f4(r.median_current_per_1000),f4(r.multiple_median_current),
     f'O/model/reference.json /M_exgauss/params; O/model/offsets.csv Eugene row {int(eoffset._row)}, median rows {median_rows}; {SCRIPT}'] for _,r in t3.iterrows()]))
report.append(f'\nThe unconditioned Eugene-to-median current-rule ratio is {f4(t3.iloc[0].eugene_under_100_per_1000/median_current)}. The requested residual mass at rho=0 subtracts the {f4(t3.iloc[0].under_R_per_1000)} per 1,000 below R as well.\n')
report.append('## 4. Lane-delay medal replay\n')
report.append('Each latent time is uniform in (printed minus 10 ms, printed], independently before conditioning on the official order of tied printed times. Add g*(lane-1) ms. A common lane origin cancels. Exact integration is used; there is no simulation error. The tied top two in the Olympic men\'s 100 m have a positive gap conditional on their official order. For a three-lane penalty d within 0-10 ms their reversal probability is `1-(1-d/10)^2`, not the unconditional two-uniform probability. The published 5 ms photo margin is not substituted for the rounding-interval model.\n')
medalrows=[]
for _,r in t4.iterrows():
    medalrows.append(['All straight finals',f'{r.eps:g}',f4(r.g_ms),f4(r.expected_new_winner_finals),'—',
        f'O/medals/finals.csv rows {r.finals_rows}; {SCRIPT}'])
for _,r in t4b.iterrows():
    medalrows.append([r.race_id,'—','—','—',f4(r.g_half_ms),
        f'O/medals/finals.csv rows {r.finals_rows}; O/medals/cases.csv row {r.cases_row}; {SCRIPT}'])
report.append(mdtable(['Scope / final','eps','g ms/lane','Expected new-winner finals','Smallest g for P>=0.5, ms/lane','Input file and row; script'],medalrows))
report.append('\nAll 31 finals are evaluated, including the small winning-change probability in the 2017 men\'s 100 m. `item4_per_final.csv` gives every final at every requested eps with exact input row membership. The 2019 men\'s 110 m hurdles appeal final is absent from the supplied 31-final file. The 2015 men\'s 100 m joint bronze is retained; it does not affect a winner-only replay. Own calculations match every stored per-final winner probability at 2.5 and 3.8 ms/lane and both stored totals (1.5000 and 2.2702; O/medals/summary.csv rows 1-2).\n')
report.append('## 5. Outdoor line-shift counts\n')
report.append(mdtable(['Absolute alpha above, ms','Half absolute alpha above, ms','Count / outdoor lines','Input file and row; script'],[
    [int(r.absolute_shift_above_ms),f'{r.half_absolute_shift_above_ms:g}',f'{r["count"]} / {r.total}',
     f'O/line_shifts/outdoor24.csv qualifying rows {r.outdoor24_rows}; denominator rows 1-24; {SCRIPT}'] for _,r in t5.iterrows()]))
report.append('\n## Ambiguities and interpretations\n')
report.append('- Attribution fractions range from zero to one as requested. They are scenario assumptions; the data alone do not identify e, d and p separately. A transformed 95% alpha interval is an interval for the threshold conditional on this model, not an interval estimated for rho itself.\n'
 '- “All start lines” means the 26 supplied line shifts, with 100 m and women\'s 100 m hurdles sharing a line; not championships without a supplied line shift. Missing FS readings are excluded, never assigned zero. Counts concern recorded labels, not adjudicated physiological truth.\n'
 '- Item 3 explicitly invokes Equation 3, so it uses the championship offset and standard reference distribution rather than Eugene\'s separate start-line means or its event mix. “Multiple of the figure for the median championship” means a fixed denominator: the median of the 18 current-rule probabilities, averaging the two middle probabilities. It is not the probability at the median alpha and not a rho-specific residual denominator.\n'
 '- “Under 100 and at or above R” is the joint interval [R,100), rather than all modeled under-100 readings. At rho=1 the interval is empty. Equality conventions cannot change continuous model probabilities but do matter for observed readings.\n'
 '- The medal rounding distribution is conditional on the recorded order within tied printed times, as identified in O/medals/per_final.csv, not independent unconditional times that can already change the official winner at zero delay. The least half-probability delay is continuous and attained; the printed four-decimal value is rounded.\n'
 '- “Above” is strict and applies to absolute point estimates. The count does not require the whole confidence interval to exceed the cutoff.\n')
report.append('Reproduce once in a fresh folder/name with the working numerical interpreter and `-I -B`: `run_attrib_check-b.py`. The script refuses to reuse `results/` or overwrite the report. Input SHA-256 digests are recorded in `results/input_manifest.json`; no athlete identities are exported.\n')
report.append('DONE')
with (HERE/'RESULT-attrib-check.md').open('x',encoding='utf-8',newline='\n') as h:
    h.write('\n'.join(report)+'\n')
with (OUT/'input_manifest.json').open('x',encoding='utf-8') as h:
    json.dump(manifest,h,indent=2)
print(json.dumps({'item1':t1[['reading_ms','rho_star','rho_low','rho_high']].to_dict('records'),
                  'item2_all':t2[t2.scope.eq('ALL')][['rho','flagged_at_or_above','legal_below']].to_dict('records'),
                  'item3':item3,'item4':totals,'half_thresholds':thresholds,'item5':item5},indent=2))
