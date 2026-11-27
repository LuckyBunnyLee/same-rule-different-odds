from pathlib import Path
import os,csv,json,math,importlib.util

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['REPRO_OUTPUT_DIR'])

def read(p):
    with p.open(encoding='utf-8') as f:return list(csv.DictReader(f))

def main():
    dest=OUT/'checks/common_nine';dest.mkdir(parents=True)
    spec=importlib.util.spec_from_file_location('independent_prefix',ROOT/'checks/prospective.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    rows=read(ROOT/'data/starts.csv');lookup={r['start_id']:r for r in rows}
    offsets={r['championship']:float(r['offset_ms']) for r in read(OUT/'model/offsets.csv')}
    spread=json.loads((OUT/'model/model.json').read_text())['u'];guard=1.645*spread
    primary={r['policy']:r for r in read(OUT/'comparison/record_by_policy.csv')};checks=[]
    for policy in ['current','guard','calibration']:
        cleared=[];new=[]
        for r in rows:
            if r['championship'] not in module.TARGET or not r['rt']:continue
            value=float(r['rt'])*1000;cut=100-guard if policy=='guard' else 100+offsets[r['championship']] if policy=='calibration' else 100.
            if r['ruling']=='FS' and value<100 and value>=cut:cleared.append(r['start_id'])
            if r['ruling']=='valid' and value>=100 and value<cut:new.append(r['start_id'])
        assert len(cleared)==int(primary[policy]['cleared']) and len(new)==int(primary[policy]['new_legal_flags'])
        checks.append(dict(policy=policy,cleared=len(cleared),new_legal_flags=len(new),new_ids=';'.join(new)))
        if policy=='calibration':assert len(new)==1 and lookup[new[0]]['championship']=='WCH2017' and round(float(lookup[new[0]]['rt'])*1000)==104
    post_primary={(int(r['min_starts']),int(r['min_shift_ms']),r['championship'],r['line']):r for r in read(OUT/'comparison/post_eugene_by_line.csv')}
    post_checked=0
    mine=[];grid=read(OUT/'comparison/alarm_grid.csv')
    for g in grid:
        n=int(g['min_starts']);shift=int(g['min_shift_ms'])
        decisions,alarm_records,_=module.replay(rows,True,min_starts=n,min_shift=shift)
        new=0;near={}
        for d in decisions:
            r=lookup[d['start_id']]
            if r['rt'] and r['ruling']=='valid' and float(r['rt'])>=.1 and d['outcome']=='timing flag':new+=1
            if r['championship']=='WCH2022' and r['rt'] and r['ruling']=='FS' and .09<=float(r['rt'])<.1:near[str(round(float(r['rt'])*1000))]=int(d['outcome']=='no timing flag')
        for (pn,ps,c,line),r in post_primary.items():
            if (pn,ps)!=(n,shift):continue
            ds=[d for d in decisions if d['championship']==c and d['scope']==line]
            fresh=dict(new_legal_flags=0,cleared_flags=0,reviews=0)
            for d in ds:
                x=lookup[d['start_id']];rt=float(x['rt'])*1000 if x['rt'] else math.nan
                fresh['new_legal_flags']+=x['ruling']=='valid' and rt>=100 and d['outcome']=='timing flag'
                fresh['cleared_flags']+=x['ruling']=='FS' and rt<100 and d['outcome']=='no timing flag'
                fresh['reviews']+=d['outcome']=='review'
            assert all(v==int(r[k]) for k,v in fresh.items()),(n,shift,c,line,fresh,r)
            alarm=next((a for a in alarm_records if a['championship']==c and a['scope']==line),None)
            assert (alarm is not None)==(r['alarm_fired']=='True')
            if alarm:assert (alarm['date'],alarm['race_id'])==(r['alarm_date'],r['alarm_race'])
            post_checked+=1
        assert new==int(g['new_legal_flags'])
        for reading in ['95','93','99','96']:assert near[reading]==int(g['cleared_'+reading])
        mine.append(dict(min_starts=n,min_shift_ms=shift,new_legal_flags=new,**{'cleared_'+k:v for k,v in near.items()}))
    for name,data in [('record.csv',checks),('alarm_grid.csv',mine)]:
        with (dest/name).open('x',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,data[0].keys(),lineterminator='\n');w.writeheader();w.writerows(data)
    # With no reviews settled, the final cutoff is 100 clipped to the review
    # band. Independently integrate the uniform early-start challenge at that
    # cutoff, using this reader's own histories and binomial intervals.
    details=read(OUT/'prospective/model_by_championship.csv');integrals=[]
    for version in ['W','L']:
        decisions,_,_=module.replay(rows,version=='L')
        for c in module.TARGET:
            probabilities=[]
            for d in decisions:
                if d['championship']!=c:continue
                cut=max(d['review_low_ms'],min(100.,d['review_high_ms'])) if d['active'] else 100.
                probabilities.append(1-min(1.,max(0.,(cut-offsets[c]-80.)/20.)))
            value=math.fsum(probabilities)/len(probabilities)
            primary_value=float(next(r['early_current_fallback'] for r in details if r['championship']==c and r['policy']==version+'_point'))
            assert abs(value-primary_value)<1e-12
            integrals.append(dict(version=version,championship=c,independent_early_fraction=value,primary_early_fraction=primary_value,error=value-primary_value))
    with (dest/'early_integrals.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,integrals[0].keys(),lineterminator='\n');w.writeheader();w.writerows(integrals)
    result=dict(passed=True,post_eugene_line_rows_checked=post_checked,record_policies_checked=len(checks),alarm_settings_checked=len(mine),prefix_decisions_checked=len(decisions)*len(mine),early_current_fallback_integrals_checked=len(integrals),calibration_new_legal_reading_ms=104,scope='Independent CSV arithmetic, exact-binomial prefix replay and current-rule early-passing integrals; online bootstrap limits are not independently reimplemented here.')
    (dest/'validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result),flush=True)
if __name__=='__main__':main()
