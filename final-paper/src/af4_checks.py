"""Executed compact-paper arithmetic, coded-table counts and supplement checks."""
from pathlib import Path
import csv,json,hashlib,os,collections
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def read(p):
 with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def writecsv(p,rows):
 with p.open('x',encoding='utf-8',newline='')as f:w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
def run():
 dest=OUT/'short_text_checks';dest.mkdir(exist_ok=False);base=ROOT/'data/literature'
 inventory=read(base/'inventory.csv');first=read(base/'search_audit.csv');second=read(base/'second_coding.csv');lookup={r['id']:r for r in first}
 assert len(lookup)==len(first)and len({r['id']for r in second})==len(second)and set(lookup)=={r['id']for r in second}
 primary=[r for r in inventory if r['exposed']=='yes'];strict=[r for r in inventory if r['strict_exposed']=='yes'];upper=[r for r in inventory if r['upper_bound_exposed']=='yes'];unclassified=[r for r in inventory if r['exposed']!='yes'and r['upper_bound_exposed']=='yes']
 assert all(r['exposed']=='yes'for r in strict)and all(r['upper_bound_exposed']=='yes'for r in primary)
 assert all('U'in r['design_classes'].split(';')for r in unclassified)and len(upper)==len(primary)+len(unclassified)
 abstract=[r for r in second if r['basis']=='abstract'];pairs=[]
 for r in abstract:
  a=lookup[r['id']];unknown=a['exposed']!='yes'and'U'in a['design_classes'].split(';')
  pairs.append(dict(id=r['id'],first_exposed=a['exposed'],first_design=a['design_classes'],second_exposed=r['exposed'],extra=r['exposed']=='yes'and a['exposed']!='yes',first_unclassified=unknown))
 first_yes=[r for r in pairs if r['first_exposed']=='yes'];second_yes=[r for r in pairs if r['second_exposed']=='yes'];shared=[r for r in second_yes if r['first_exposed']=='yes'];extra=[r for r in second_yes if r['first_exposed']!='yes'];unknown=[r for r in extra if r['first_unclassified']];other=[r for r in extra if not r['first_unclassified']]
 assert len(second_yes)==len(shared)+len(extra)and len(extra)==len(unknown)+len(other)
 assert all(set(r['first_design'].split(';'))<={'M','W'}for r in other)
 counts=dict(literature_n=len(inventory),literature_primary=len(primary),literature_strict=len(strict),literature_upper=len(upper),literature_unclassified=len(unclassified),coder_n=len(pairs),coder_first_yes=len(first_yes),coder_second_yes=len(second_yes),coder_shared_yes=len(shared),coder_first_yes_not_second=len(first_yes)-len(shared),coder_extra=len(extra),coder_extra_unclassified=len(unknown),coder_extra_other=len(other),coder_title_only_excluded=len(second)-len(abstract))
 writecsv(dest/'coding_breakdown.csv',pairs);writecsv(dest/'counts.csv',[counts])
 shifts=read(OUT/'line_shifts/outdoor24.csv');tokyo=next(r for r in shifts if r['championship']=='WCH2025'and r['line']=='100m_line');raw=float(tokyo['shift_ms']);rounded=round(raw);translated=(100+rounded)/1000
 translation=dict(reference_seconds=.100,raw_shift_ms=raw,printed_shift_ms=rounded,translated_seconds=translated,rounding='Round the independently regenerated line shift to its printed integer ms before the illustrative addition.')
 with(dest/'tokyo_translation.json').open('x',encoding='utf-8')as f:json.dump(translation,f,indent=2);f.write('\n')
 metrics=[dict(metric='af4.'+k,value=v,source='short_text_checks/counts.csv#'+k,scope='recount of supplied study codes')for k,v in counts.items()]
 metrics.append(dict(metric='af4.tokyo_shifted_limit_seconds',value=translated,source='line_shifts/outdoor24.csv#WCH2025/100m_line; short_text_checks/tokyo_translation.json#(100+printed_shift_ms)/1000',scope='executed arithmetic on a printed offset'))
 writecsv(dest/'metrics.csv',metrics)
 with(dest/'validation.json').open('x',encoding='utf-8')as f:json.dump(dict(passed=True,counts=counts,translation=translation,scope='Counts and coding cross-tabs are regenerated from supplied classifications; their study-design judgments and protocol dates remain documentary evidence.'),f,indent=2);f.write('\n')
 return metrics

def verify_documents():
 proof=json.loads((ROOT/'data/supplement_provenance.json').read_text());raw=(ROOT/'SUPPLEMENT.md').read_bytes();assert hashlib.sha256(raw).hexdigest()==proof['supplement_sha256']
 lines=raw.decode('utf-8').splitlines(keepends=True);appendix=''.join(lines[proof['appendix_first_line']-1:proof['appendix_last_line']]);assert hashlib.sha256(appendix.encode()).hexdigest()==proof['appendix_sha256']and proof['appendix_verbatim']
 plain=raw.decode('utf-8').splitlines();coverage=read(ROOT/'data/supplement_coverage.csv');bindings=read(ROOT/'data/supplement_numbers.csv');external=read(ROOT/'data/supplement_external_facts.csv');by={r['id']:r for r in bindings}
 assert len(coverage)==len(bindings)+len(external)==proof['coverage_occurrences']and len(by)==len(bindings)
 for r in coverage:
  assert plain[int(r['line'])-1][int(r['start']):int(r['end'])]==r['token'],r
  if r['ledger']=='supplement':
   b=by[r['id']];assert all(b[k]==r[k]for k in ['line','start','end','token'])and b['source_id']
 for r in read(ROOT/'data/supplement_source_map.csv'):
  assert hashlib.sha256(plain[int(r['line'])-1].encode()).hexdigest()==r['text_sha256']
 mapping=json.loads((ROOT/'data/figure_map.json').read_text());figures=[]
 for r in mapping:
  a=json.loads((OUT/'figures'/(r['output']+'.layout.json')).read_text());height=a['inches'][1]*72
  assert abs(height-r['height_pt'])<1e-8 and abs(a['inches'][0]-6.5)<1e-12 and a['source_lines']==0 and a['minimum_visible_text_pt']>=8
  figures.append(dict(number=r['number'],height_pt=height,minimum_text_pt=a['minimum_visible_text_pt']))
 assert abs(sum(x['height_pt']for x in figures)-2910)<1e-8
 value=dict(passed=True,supplement_rows=len(bindings),supplement_external=len(external),supplement_positions_checked=len(coverage),appendix_verbatim_hash=proof['appendix_sha256'],compact_figures=figures,total_height_pt=sum(x['height_pt']for x in figures),paper_sha256=json.loads((ROOT/'data/methods_scope.json').read_text())['paper_sha256'])
 with(OUT/'short_text_checks/document_validation.json').open('x',encoding='utf-8')as f:json.dump(value,f,indent=2);f.write('\n')
 return value
