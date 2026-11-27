"""Independent standard-library count of supplied screening and coding decisions."""
from pathlib import Path
import os,csv,json
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def read(name):
    with (ROOT/'data/literature'/name).open(encoding='utf-8') as f:return list(csv.DictReader(f))
flow=read('search_flow.csv');a=read('search_audit.csv');b=read('second_coding.csv');lookup={r['id']:r for r in a};sub=[r for r in b if r['basis']=='abstract']
assert len(flow)==3135 and sum(r['title_screen']=='True' for r in flow)==147 and sum(r['abstract_screen']=='True' for r in flow)==56 and sum(r['included']=='True' for r in flow)==36
assert len(a)==len(b)==len(set(r['id'] for r in a))==36
assert sum(r['in_original_40'] in ['yes','likely-match'] for r in a)==34 and sum(r['in_original_40']=='yes' for r in a)==27
assert len(sub)==27 and sum(r['exposed']=='yes' for r in sub)==26 and sum(r['exposed']=='unclear' for r in sub)==1 and sum(lookup[r['id']]['exposed']=='yes' for r in sub)==22
assert sum(r['exposed']=='yes' for r in sorted(a,key=lambda r:int(r['citation_count']),reverse=True)[:10])==10
original=read('protocol-2026-09/audit_screening.csv');studies=read('protocol-2026-09/audit_studies.csv')
assert len(original)==558 and sum(r['decision']=='include' for r in original)==40 and len(set(r['study_id'] for r in studies if r['in_primary']=='yes'))==40
links=read('search_overlap_links.csv');assert len(links)==32 and len(set(r['search_id']for r in links))==len(set(r['original_study_row']for r in links))==32 and all(any(r[k]=='True'for k in ['doi_match','study_id_match','title_year_match'])for r in links)
result=dict(passed=True,flow_records_checked=len(flow),coding_records_checked=len(a),blind_abstract_records_checked=len(sub),original_overlap_includes_seven_likely_matches=True,index_coverage_not_established_by_search_absence=True)
(OUT/'search/independent_validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
