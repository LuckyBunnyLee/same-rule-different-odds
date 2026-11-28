import os
from pathlib import Path
"""Correct source line references and write a citable completed-part note."""
from common_v01 import *

def main():
    facts=pd.read_csv(ROOT/'part4_reference_facts-v02.csv')
    facts.loc[facts.question.eq('Start-system own trigger'),'source_lines']='force.py 13-14 and 25-26; lanes.py 244-253; finishing.py 245-250'
    save(facts,'part4_reference_facts-v03.csv')
    evidence=[]
    for source,terms in [('DATA.md',['Ready Time definition','onset_5pct_s','red_minus_onset_ms','wf_ready_time_s']),
      ('src/force.py',['rt_waveform_lanes.csv','onset_5pct_s']),
      ('src/lanes.py',['rt_waveform_lanes.csv',"w['onset_ms']"]),
      ('src/finishing.py',['race-level Ready Time','onset_ms'])]:
        lines=read(UP/source,False).splitlines()
        for i,line in enumerate(lines,1):
            if any(term in line for term in terms):evidence.append(dict(source_file=source,source_line=i,exact_text=line.strip()))
    save(evidence,'part4_reference_source_lines-v01.csv')
    d=pd.read_csv(ROOT/'part4_finishing_sensitivity-v02.csv')
    rows=['# Part 4, completed evidence note','',
      'The supplied tables place force onset after a trigger; they do not identify that hardware trigger, preserve the raw time axis or establish its independence from the start system. Ready Time is explicitly undefined in the data dictionary. One race-level Ready Time record is not proof of common physical synchronization across its lane channels.',
      '', 'A shift common to every lane of a race cancels in within-race differences. A lane-dependent recording delay does not cancel and could shift onset and reaction together. Their agreement is a check on the detector, not an independent clock.',
      '', '| Method | Outcome | Estimate (ms/lane) | 95% interval | 95% half-width | 80% power MDE | Local file and CSV row |',
      '|---|---|---:|---|---:|---:|---|']
    for i,r in d.iterrows():
        rows.append(f"| {r.method} | {r.outcome} | {r.b:.4f} | {r.lo:.4f} to {r.hi:.4f} | {r.ci_half_width:.4f} | {r.mde80_fixed_se:.4f} | part4_finishing_sensitivity-v02.csv row {i+2} |")
    rows+=['','The half-width is the observed standard error times the two-sided 95% t critical value. The MDE solves the two-sided noncentral-t power equation at 80% with that standard error fixed; it is a design-sensitivity calculation, not a claim that the observed effect was detected.',
      '', 'The onset/reading comparison covers only the eleven measured start lines, not all twenty-six eligible lines. Coverage is explicit in part4_force_coverage-v02.csv. The correlation is descriptive because the cell estimates share races, championships and timing conventions. Source-line evidence is preserved in part4_reference_source_lines-v01.csv; the corrected facts table is part4_reference_facts-v03.csv.','']
    text('\n'.join(rows),'part4_completed-note-v01.md')
    js(READS,'inputs-part4-evidence-v01.json')

if __name__=='__main__':main()
