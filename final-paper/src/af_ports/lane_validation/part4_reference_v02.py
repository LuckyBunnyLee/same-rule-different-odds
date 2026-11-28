import os
from pathlib import Path
"""Timing-reference audit, detector consistency and direct finish sensitivity."""
from common_v01 import *

def main():
    force=read(Path(os.environ['AF_REPRO_OUTPUT'])/'lanes/force_trace_slopes.csv')
    all26=read(Path(os.environ['AF_REPRO_OUTPUT'])/'line_shifts/all26.csv')
    wide=force.pivot(index=['champ','line'],columns='outcome',values='b').reset_index()
    wide=wide.rename(columns={'rt_ms':'reading_slope','onset_ms':'onset_slope','red_minus_onset_ms':'detector_gap_slope'})
    wide['onset_minus_reading_slope']=wide.onset_slope-wide.reading_slope
    save(wide,'part4_force_pairs-v02.csv')
    x=wide.reading_slope.to_numpy();y=wide.onset_slope.to_numpy()
    lin=stats.linregress(x,y)
    r=stats.pearsonr(x,y)
    rows=[dict(metric='force_coverage',value=len(wide),denominator=len(all26),unit='start lines'),
     dict(metric='force_championships',value=wide.champ.nunique(),unit='championships'),
     dict(metric='onset_reading_correlation',value=r.statistic,unit='r',interpretation='descriptive detector consistency, shared trigger reference'),
     dict(metric='onset_on_reading_slope',value=lin.slope,unit='ms/ms',interpretation='unweighted descriptive fit across measured cells'),
     dict(metric='onset_minus_reading_rmse',value=np.sqrt(np.mean((y-x)**2)),unit='ms/lane'),
     dict(metric='onset_minus_reading_mean',value=np.mean(y-x),unit='ms/lane')]
    save(rows,'part4_tracking-v02.csv')
    coverage=all26[['championship','line']].copy()
    aliases={'200m_stagger':'200m_line','60m_line':'indoor60_line'}
    measured={(r.champ,aliases.get(r.line,r.line))for r in wide.itertuples()}
    coverage['force_slopes_available']=[(r.championship,r.line)in measured for r in coverage.itertuples()]
    assert int(coverage.force_slopes_available.sum())==len(wide)
    save(coverage,'part4_force_coverage-v02.csv')
    checks=[]
    for name in ['lane_fixed_effects','lane_first_differences']:
        d=read(Path(os.environ['AF_REPRO_OUTPUT'])/'finishing'/f'{name}.csv')
        a=d[d.championship.eq('WCH2025')&d.line.eq('100m_line')].copy()
        for idx,row in a.iterrows():
            result=row.to_dict();result['source_file']=name+'.csv';result['source_csv_row']=idx+2
            result['method']='athlete_race_FE'if name=='lane_fixed_effects'else'adjacent_round_first_difference'
            critical=stats.t.ppf(.975,row['df'])
            result['critical_t']=critical;result['ci_half_width']=critical*row.se
            result['rejects_zero_at_5pct']=row.lo>0 or row.hi<0
            # Two-sided noncentral-t power, fixed observed standard error.
            def power(delta):
                ncp=delta/row.se
                return stats.nct.cdf(-critical,row['df'],ncp)+stats.nct.sf(critical,row['df'],ncp)
            result['mde80_fixed_se']=optimize.brentq(lambda delta:power(delta)-.8,.00001,5*row.se)
            result['mde_definition']='positive true slope with 80% two-sided .05 noncentral-t power, observed SE held fixed'
            checks.append(result)
    save(checks,'part4_finishing_sensitivity-v02.csv')
    data=read(UP/'DATA.md',False).splitlines()
    wf=read(UP/'data/derived/rt_waveform.csv')
    lane=read(UP/'data/lanes/rt_waveform_lanes.csv')
    for src in ['force.py','finishing.py','lanes.py','lanes_uncertainty.py']:read(UP/'src'/src,False)
    facts=[
     dict(question='Force-axis zero',finding='The dictionary defines onset_5pct_s as force-rise onset after trigger, in seconds. The derived CSV contains no raw axis, trigger timestamp or clock metadata.',source='DATA.md',source_lines='195',status='after trigger defined; hardware identity not established'),
     dict(question='Start-system own trigger',finding='None of the supplied code or CSV fields identifies the physical trigger or provides an independent calibration of it. The reproduction code consumes derived measurements; it does not build them from original charts.',source='src/force.py; src/lanes.py; src/finishing.py; data/lanes/rt_waveform_lanes.csv',source_lines='force.py 18-19; lanes.py 287-298; finishing.py 245-250',status='not established by these inputs'),
     dict(question='One reference across lanes',finding='Lane onsets are grouped by race_id and marked after trigger; Ready Time is race-level. There is no published trigger identifier or common time-axis object in these derived inputs proving one physical trigger or ruling out lane-dependent channel delays.',source='DATA.md; data/derived/rt_waveform.csv; data/lanes/rt_waveform_lanes.csv',source_lines='DATA.md 88-100 and 187-196',status='common race convention represented; physical synchronization not independently verified'),
     dict(question='Ready Time',finding='wf_ready_time_s is recorded Ready Time in seconds. DATA.md explicitly says its definition is not published. It cannot be equated to time since set, sound arrival, force-onset zero or an independent clock.',source='DATA.md',source_lines='11; 99',status='definition unknown'),
     dict(question='Independent reference',finding='No field supplies independently timed sound arrival, gun-to-clock calibration or another time origin. No such record is reconstructed here.',source='data/derived/rt_waveform.csv; data/lanes/rt_waveform_lanes.csv; DATA.md',source_lines='DATA.md 88-100 and 187-196',status='absent'),
     dict(question='A race-common additive trigger error',finding='An additive shift identical for every lane cancels in within-race lane differences and in detection minus onset. It can affect means between races, championships and start lines if their reference shifts differ.',source='algebra: observed time = physical time + race-common error',source_lines='not an empirical hardware assertion',status='mathematical invariance'),
     dict(question='Lane-dependent trigger/channel error',finding='A lane-dependent delay can move both onset and reaction slopes together. Their agreement therefore checks the detector, not an independent clock or the finishing-time reference.',source='same additive-error algebra; part4_force_pairs-v02.csv',source_lines='all rows',status='not excluded by shared-reference consistency')]
    save(facts,'part4_reference_facts-v02.csv')
    save([dict(table='rt_waveform',rows=len(wf),races=wf.race_id.nunique(),fields=';'.join(wf.columns),duplicate_race_rows=int(wf.race_id.duplicated().sum())),
          dict(table='rt_waveform_lanes',rows=len(lane),races=lane.race_id.nunique(),fields=';'.join(lane.columns),duplicate_race_lane_rows=int(lane.duplicated(['race_id','lane']).sum()))],'part4_schema-v02.csv')
    js(READS,'inputs-part4-v02.json')
    text('# Progress, snapshot A\n\nPart 4 completed first while the two unlisted start-level inputs await authorization.\n\nWritten: part4_reference_facts-v02.csv, force coverage and tracking tables, and finishing sensitivity with all interval endpoints retained unrounded. Force coverage is limited to the measured subset; physical trigger identity and independent synchronization are not supplied.\n\nParts 1 to 3 remain in progress. New-name progress snapshots will be PROGRESS-b.md, PROGRESS-c.md and PROGRESS-d.md, because the brief forbids overwriting even our own files.\n','PROGRESS.md')
    print(pd.DataFrame(rows).to_string(index=False))
    print(pd.DataFrame(checks)[['method','outcome','b','lo','hi','ci_half_width','mde80_fixed_se']].to_string(index=False))

if __name__=='__main__':main()
