"""Tabulate supplied screening decisions and two independent coding tables."""
from pathlib import Path
import os,json
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def main():
    dest=OUT/'search';dest.mkdir();base=ROOT/'data/literature'
    flow=pd.read_csv(base/'search_flow.csv');a=pd.read_csv(base/'search_audit.csv');b=pd.read_csv(base/'second_coding.csv');queries=pd.read_csv(base/'search_queries.csv')
    merged=a.merge(b,on='id',suffixes=('_first','_second'),validate='one_to_one');abstract=merged[merged.basis_second.eq('abstract')]
    overlap=int(a.in_original_40.isin(['yes','likely-match']).sum())
    counts=dict(records=len(flow),title_retained=int(flow.title_screen.sum()),abstract_retained=int(flow.abstract_screen.sum()),included=len(a),original_overlap=overlap,original_overlap_confirmed=int(a.in_original_40.eq('yes').sum()),original_overlap_likely=int(a.in_original_40.eq('likely-match').sum()),original_not_found=40-overlap,indexes=queries.source.nunique(),seeds=8,first_exposed=int(a.exposed.eq('yes').sum()),most_cited_n=10,most_cited_exposed=int(a.sort_values('citation_count',ascending=False).head(10).exposed.eq('yes').sum()),blind_abstract_n=len(abstract),blind_abstract_exposed=int(abstract.exposed_second.eq('yes').sum()),blind_abstract_unclear=int(abstract.exposed_second.eq('unclear').sum()),first_same_abstract_exposed=int(abstract.exposed_first.eq('yes').sum()))
    original=pd.read_csv(base/'protocol-2026-09/audit_screening.csv');studies=pd.read_csv(base/'protocol-2026-09/audit_studies.csv')
    protocol=(base/'protocol-2026-09/audit_protocol.md').read_text(encoding='utf-8')
    assert '2026-09-30' in protocol and original.decision.eq('include').sum()==studies.loc[studies.in_primary.eq('yes'),'study_id'].nunique()
    links=pd.read_csv(base/'search_overlap_links.csv');assert links.search_id.is_unique and links.original_study_row.is_unique and links.original_study_row.between(1,40).all()
    counts['original_exact_links']=len(links)
    counts.update(original_records=len(original),original_included=int(original.decision.eq('include').sum()),protocol_day=30,protocol_year=2026)
    assert int(flow.included.sum())==len(a)==len(b) and len(merged)==36
    merged.to_csv(dest/'coding_comparison.csv',index=False);pd.DataFrame([counts]).to_csv(dest/'counts.csv',index=False)
    (dest/'summary.json').write_text(json.dumps(counts,indent=2)+'\n');print(json.dumps(counts),flush=True)
if __name__=='__main__':main()
