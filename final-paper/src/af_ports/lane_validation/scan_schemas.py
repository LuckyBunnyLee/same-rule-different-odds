"""Recompute the seat's supplied-data schema check; no values are copied."""
from common_v01 import *
rows=[]
for p in sorted((UP/'data').rglob('*.csv')):
    raw=p.read_bytes();cols=pd.read_csv(p,nrows=0).columns.tolist()
    rows.append(dict(source_file=str(p.relative_to(UP/'data')),columns='|'.join(cols),potential_best_fields='|'.join(c for c in cols if any(t in c.lower() for t in ['personal','season','best'])),sha256=hashlib.sha256(raw).hexdigest()))
save(rows,'data-schema-best-scan-v01.csv')
