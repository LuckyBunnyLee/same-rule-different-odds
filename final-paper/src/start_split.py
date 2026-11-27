"""Predeclared data firewall: expose only records through Eugene to selection.

The splitter inspects the first championship-ID field to retain whole CSV rows.
It never decodes or parses held-out outcome fields, and emits no held-out values.
"""
from pathlib import Path
import json,hashlib
import os
BASE=Path(__file__).resolve().parents[1];HERE=BASE/'src';OUT=Path(os.environ['REPRO_OUTPUT_DIR'])/'start_selection'
SOURCE=BASE/'data/starts.csv'
PAST=['WCH1999','WCH2001','WCH2003','WCH2005','WCH2007','WCH2009','WCH2011','WCH2013','WCH2015','WCH2017','WCH2019','OG2020','WCH2022']

def main():
    OUT.mkdir(exist_ok=False);allowed={x.encode() for x in PAST};kept=[]
    with SOURCE.open('rb') as f:
        header=f.readline()
        for raw_line in f:
            identifier=raw_line.partition(b',')[0].strip(b'"')
            if identifier in allowed:kept.append(raw_line)
    payload=header+b''.join(kept)
    with (OUT/'selection-input-f.csv').open('xb') as f:f.write(payload)
    protocol=dict(selection_championships=['WCH2017','WCH2019','OG2020','WCH2022'],
        history_baseline='WCH2015 has identified athletes but no usable prior identified histories; earlier anonymous starts do not link.',
        allowed_input_championships=PAST,grid_min_starts=[15,25,40],grid_threshold_ms=[5,10,15],
        selection_order=['No newly flagged legal readings in selection meets','Most of four Eugene near-limit readings cleared without review','Largest threshold ms','Largest minimum starts'],
        review_definition='A referred reading is neither a newly flagged legal reading nor a cleared FS.',
        input_sha256=hashlib.sha256(payload).hexdigest(),selection_input_records=len(kept),
        extraction='Only championship IDs are inspected to split; held-out outcome fields are not parsed or decoded by the splitter, and are absent from the selector input.')
    with (OUT/'selection-protocol-f.json').open('x',encoding='utf-8') as f:json.dump(protocol,f,indent=2)
    print(json.dumps(dict(selection_input_records=len(kept),selection_championships=protocol['selection_championships'],later_outcomes_exposed_to_selector=False),indent=2))

if __name__=='__main__':main()
