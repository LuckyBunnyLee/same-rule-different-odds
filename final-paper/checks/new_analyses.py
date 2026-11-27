"""Independent integer boundary and rational matched-cell checks."""
from pathlib import Path
from fractions import Fraction
from collections import defaultdict
import os,csv,json
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def read(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
marks=read(ROOT/'data/wind/marks.csv');races=defaultdict(list)
for r in marks:
    if r['round']=='F'and r['status']=='OK'and r['event']in ['100m','100mH','110mH']and r['comp']in ['WCH','OG']and r['race_id']!='WCH2019-110mH-M-F-H1':
        r=dict(r);r['place']=int(r['place']);r['ms']=int(Fraction(r['result'])*1000);races[r['race_id']].append(r)
expected=[]
for rid,z in sorted(races.items()):
    byplace=defaultdict(list)
    for r in z:byplace[r['place']].append(r['ms'])
    gaps=[min(byplace[2])-min(byplace[1]),min(byplace[3])-min(byplace[2]),min(byplace[min(p for p in byplace if p>3)])-max(byplace[3])]
    expected.append((rid,gaps))
actual={r['race_id']:r for r in read(OUT/'medal_margins/finals.csv')};assert len(expected)==len(actual)==31
for rid,g in expected:
    r=actual[rid];assert g==[int(r[k])for k in ['winner_margin_ms','silver_bronze_margin_ms','last_medal_margin_ms']]
groups=defaultdict(list);starts=read(ROOT/'data/starts.csv')
outdoor=['WCH2015','WCH2017','WCH2019','OG2020','WCH2022','WCH2023','OG2024','WCH2025'];indoor=['WIC2024','WIC2025']
mapping={'100m':'100m_line','100mH':'100m_line','110mH':'110mH_line','200m':'200m_line','60m':'indoor60_line','60mH':'indoor60_line'}
for r in starts:
    if r['ruling']!='valid'or r['championship']not in outdoor+indoor or not r['rt']:continue
    rt=Fraction(r['rt'])*1000
    if 100<=rt<=300:groups[(r['championship'],r['event'],r['sex'],r['round'])].append(rt)
means={k:sum(v)/len(v)for k,v in groups.items()};errors=[]
for row in read(OUT/'line_shifts/all26.csv'):
    c=row['championship'];pool=outdoor if c in outdoor else indoor;differences=[]
    for key,values in groups.items():
        if key[0]!=c or mapping[key[1]]!=row['line']:continue
        peers=[means[(p,)+key[1:]]for p in pool if p!=c and (p,)+key[1:]in means]
        if peers:
            reference=sum(peers)/len(peers);differences.extend(v-reference for v in values)
    point=sum(differences)/len(differences);errors.append(abs(float(point)-float(row['shift_ms'])));assert len(differences)==int(row['matched_starts'])
assert len(errors)==26 and max(errors)<1e-8
result=dict(passed=True,exact_final_boundaries_checked=93,final_ids_checked=31,rational_line_shifts_checked=26,maximum_point_error_ms=max(errors))
dest=OUT/'new_analyses';dest.mkdir();(dest/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
