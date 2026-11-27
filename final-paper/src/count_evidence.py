from pathlib import Path
import os,json,hashlib,math,time
import numpy as np,pandas as pd
from scipy import stats

def run(root,out,draws,seed):
    started=time.monotonic();inputs=root;progress=out/'progress.md'
    upstream=Path(os.environ['REPRO_OUTPUT_DIR'])
    paths={'starts.csv':root/'data/starts.csv','offsets.csv':upstream/'model/offsets.csv','model.json':upstream/'model/model.json','reference.json':upstream/'model/reference.json','nine_scope.json':upstream/'comparison/scope.json','impact_by_championship.csv':upstream/'impact/tables/solutions_by_championship_d.csv'}
    def save(name,rows):
        frame=rows if isinstance(rows,pd.DataFrame)else pd.DataFrame(rows)
        with(out/(name+'.csv')).open('x',encoding='utf-8',newline='')as f:frame.to_csv(f,index=False,lineterminator='\n')
    def js(name,obj):
        with(out/(name+'.json')).open('x',encoding='utf-8')as f:json.dump(obj,f,indent=2,default=lambda x:x.item()if hasattr(x,'item')else str(x));f.write('\n')
    def update(message):
        with progress.open('a',encoding='utf-8')as f:f.write('\n'+message+'\n')
        print(message,flush=True)
    d=pd.read_csv(paths['starts.csv'],keep_default_na=False);off=pd.read_csv(paths['offsets.csv']).set_index('championship');model=json.loads((paths['model.json']).read_text());reference=json.loads((paths['reference.json']).read_text())
    d['rt_ms']=pd.to_numeric(d.rt,errors='coerce')*1000;d['alpha_ms']=d.championship.map(off.offset_ms);d['average_ms']=d.rt_ms-d.alpha_ms;d['composition_ms']=d['round'].map(model['rounds'])+d.event_type.map(model['events']);d['reference_ms']=d.average_ms-d.composition_ms
    d['legal']=d.ruling.eq('valid')&d.rt_ms.between(100,300);d['cluster']=np.where(d.athlete.ne(''),'ATHLETE:'+d.athlete,'UNLINKED:'+d.start_id)
    assert d.legal.sum()==6408 and len(d)==6452 and d.alpha_ms.notna().all()and d.composition_ms.notna().all()
    fast=off[off.offset_ms.lt(0)].sort_values('offset_ms').index.tolist();all_champs=off.index.tolist();history=json.loads((paths['nine_scope.json']).read_text())['championships']
    def cdf(sex,t):
        p=reference[sex+'_exgauss']['params'];return stats.exponnorm.cdf(np.asarray(t)/1000,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma'])
    ref_mask=d.sex.eq('M')&d['round'].eq('R1')&d.event_type.eq('flat')
    masks={'reference_M_R1_flat':ref_mask,'all_legal':pd.Series(True,index=d.index)}
    rng=np.random.default_rng(seed)
    def cluster_boot(a,threshold,column='average_ms'):
        g=a.groupby('cluster',sort=True).agg(n=('start_id','size'));k=a.assign(hit=a[column].lt(threshold)).groupby('cluster',sort=True).hit.sum();n=g.n.to_numpy(float);k=k.to_numpy(float);G=len(n);result=np.empty(draws)
        for start in range(0,draws,500):
            count=min(500,draws-start);weights=rng.multinomial(G,np.full(G,1/G),size=count);result[start:start+count]=(weights @ k)/(weights @ n)
        return result
    counted=[];pool_rows=[];bootrows=[]
    for population,mask in masks.items():
        for champ in fast:
            threshold=100-float(off.loc[champ,'offset_ms']);a=d[mask&d.legal&d.championship.ne(champ)].copy();hits=a.average_ms.lt(threshold);sample=cluster_boot(a,threshold);lo,hi=np.quantile(sample,[.025,.975]);point=float(hits.mean());baseline=float(cdf('M',threshold));mixed=np.array([float(cdf(sex,threshold-c))for sex,c in zip(a.sex,a.composition_ms)]).mean()
            record=dict(population=population,championship=champ,alpha_ms=off.loc[champ,'offset_ms'],threshold_ms=threshold,donor_championships=a.championship.nunique(),starts=len(a),hits=int(hits.sum()),below_average_100=int(a.average_ms.lt(100).sum()),known_athletes=a.loc[a.athlete.ne(''),'athlete'].nunique(),unlinked_starts=int(a.athlete.eq('').sum()),bootstrap_clusters=a.cluster.nunique(),share=point,per1000=1000*point,ci_low_per1000=1000*lo,ci_high_per1000=1000*hi,model_reference_per1000=1000*baseline,model_donor_mix_per1000=1000*mixed,count_over_model_reference=point/baseline,count_over_model_donor_mix=point/mixed,faster_donor_championships=int(sum(off.loc[j,'offset_ms']<off.loc[champ,'offset_ms']for j in a.championship.unique())))
            record.update(bootstrap_degenerate=bool(lo==hi),iid_exact_low_per1000=1000*(0. if record['hits']==0 else stats.beta.ppf(.025,record['hits'],record['starts']-record['hits']+1)),iid_exact_high_per1000=1000*(1. if record['hits']==record['starts']else stats.beta.ppf(.975,record['hits']+1,record['starts']-record['hits'])))
            counted.append(record)
            for j,g in a.groupby('championship'):pool_rows.append(dict(population=population,target=champ,donor=j,donor_alpha_ms=off.loc[j,'offset_ms'],own_adjusted_lower_limit_ms=100-off.loc[j,'offset_ms'],target_threshold_ms=threshold,threshold_above_donor_lower_limit=threshold>=100-off.loc[j,'offset_ms'],starts=len(g),hits=int(g.average_ms.lt(threshold).sum())))
            if champ=='WCH2022':
                save('A1-'+population+'-Eugene-starts',a[['start_id','athlete','cluster','championship','sex','event','event_type','round','rt_ms','alpha_ms','average_ms','composition_ms']].assign(hit=hits))
                bootrows.extend(dict(population=population,draw=i,share=float(p))for i,p in enumerate(sample))
    save('A-counts',counted);save('A-donor-pools',pool_rows);save('A1-Eugene-bootstrap',bootrows)
    support=[]
    for r in counted:
        donors=[x for x in pool_rows if x['population']==r['population']and x['target']==r['championship']and x['threshold_above_donor_lower_limit']]
        N=sum(x['starts']for x in donors);K=sum(x['hits']for x in donors);support.append(dict(population=r['population'],championship=r['championship'],supported_donor_championships=len(donors),starts=N,hits=K,per1000=1000*K/N,full_pool_per1000=r['per1000']))
    save('A3-observable-donor-support-sensitivity',support)
    supplemental=[]
    for name,mask,column in [('modern_identified_reference',ref_mask&d.athlete.ne(''),'average_ms'),('modern_identified_all',d.athlete.ne(''),'average_ms'),('fitted_reference_all_men_standardized',d.sex.eq('M'),'reference_ms')]:
        a=d[mask&d.legal&d.championship.ne('WCH2022')];threshold=100-off.loc['WCH2022','offset_ms'];sample=cluster_boot(a,threshold,column);lo,hi=np.quantile(sample,[.025,.975]);supplemental.append(dict(population=name,starts=len(a),hits=int(a[column].lt(threshold).sum()),known_athletes=a.loc[a.athlete.ne(''),'athlete'].nunique(),unlinked_starts=int(a.athlete.eq('').sum()),bootstrap_clusters=a.cluster.nunique(),per1000=1000*a[column].lt(threshold).mean(),ci_low_per1000=1000*lo,ci_high_per1000=1000*hi))
    save('A1-Eugene-sensitivity',supplemental)
    update(f'A1 complete: both requested observed donor pools counted for every negative-offset championship; {draws:,} athlete-cluster bootstrap draws at fixed offsets, with unlinked historical rows as singleton clusters and linked-athlete-only sensitivities.')
    omissions=[];fs_details=[]
    for record in counted:
        pop=record['population'];champ=record['championship'];threshold=record['threshold_ms'];a=d[masks[pop]&d.championship.ne(champ)];fs=a[a.ruling.eq('FS')];known=fs[fs.rt_ms.notna()];low=known[known.average_ms.lt(threshold)];missing=fs[fs.rt_ms.isna()];N=record['starts'];K=record['hits'];M=len(low)+len(missing);upper=(K+M)/(N+M);long_valid=a[a.ruling.eq('valid')&a.rt_ms.gt(300)];upper_record_with_long=(K+M)/(N+M+len(long_valid));minimum_with_long=K/(N+len(long_valid))
        omissions.append(dict(population=pop,championship=champ,legal_starts=N,legal_hits=K,recorded_false_starts=len(fs),published_fs_readings=len(known),sub100_fs_readings=int(known.rt_ms.lt(100).sum()),label_only_fs_ge100=int(known.rt_ms.ge(100).sum()),known_fs_below_target=len(low),fs_missing=len(missing),maximum_additional_numerator=M,observed_legal_per1000=1000*K/N,maximum_record_completion_per1000=1000*upper,maximum_increment_per1000=1000*(upper-K/N),valid_gt300=len(long_valid),legal_plus_long_per1000=1000*minimum_with_long,completion_including_long_valid_per1000=1000*upper_record_with_long))
        if champ=='WCH2022':
            for r in fs.itertuples():fs_details.append(dict(population=pop,start_id=r.start_id,championship=r.championship,reading_ms=r.rt_ms,average_ms=r.average_ms,published=bool(np.isfinite(r.rt_ms)),below_target=bool(r.average_ms<threshold)if np.isfinite(r.average_ms)else'',legitimacy='Unknown; false-start ruling is not a label of physiological legitimacy.'))
    save('A2-recorded-omission-sensitivity',omissions);save('A2-Eugene-donor-false-starts',fs_details)
    update('A2 complete: recorded-FS completion maxima and upper-300-ms exclusions quantified. These are finite-record sensitivities, not an upper bound on unrecorded legitimate reactions.')
    correlations=[]
    for population,g in pd.DataFrame(counted).groupby('population'):
        for field in ['model_reference_per1000','model_donor_mix_per1000']:
            correlations.append(dict(population=population,comparison=field,championships=len(g),pearson=float(stats.pearsonr(g.per1000,g[field]).statistic),spearman=float(stats.spearmanr(g.per1000,g[field]).statistic),median_count_over_model=float(np.median(g.per1000/g[field]))))
    save('A3-correlations',correlations)
    update('A3 complete: counted-versus-fitted tables and correlations saved; donor support gaps are explicit for fast targets other than Eugene.')
    # Independently reproduce the original sex/composition-weighted policy expectation.
    expected=[];cell_rows=[];lookup={(r['population'],r['championship']):r['share']for r in counted}
    for champ,field in d.groupby('championship',sort=True):
        alpha=float(off.loc[champ,'offset_ms']);baseline=0.;matched=0.;counted_component=0.;fallback_component=0.;empirical_cells=0;fallback_cells=0
        for (sex,round_,event_type),cell in field.groupby(['sex','round','event_type']):
            composition=float(cell.composition_ms.iloc[0]);pmodel=float(cdf(sex,100-alpha-composition));baseline+=len(cell)*pmodel
            donors=d[d.legal&d.championship.ne(champ)&d.sex.eq(sex)&d['round'].eq(round_)&d.event_type.eq(event_type)];available=alpha<0 and len(donors)>0
            if available:probability=float(donors.average_ms.lt(100-alpha).mean());component=len(cell)*probability;counted_component+=component;empirical_cells+=1
            else:probability=pmodel;component=len(cell)*probability;fallback_component+=component;fallback_cells+=1
            matched+=component
            cell_rows.append(dict(championship=champ,alpha_ms=alpha,sex=sex,round=round_,event_type=event_type,target_starts=len(cell),donor_starts=len(donors),donor_hits=int(donors.average_ms.lt(100-alpha).sum())if len(donors)else 0,uses_count=available,model_probability=pmodel,used_probability=probability,expected_flags=component))
        row=dict(championship=champ,alpha_ms=alpha,field=len(field),model_expected_flags=baseline,matched_hybrid_expected_flags=matched,matched_counted_component=counted_component,matched_model_component=fallback_component,matched_empirical_cells=empirical_cells,matched_fallback_cells=fallback_cells)
        for name in masks:
            component=len(field)*lookup[(name,champ)]if alpha<0 else 0.;row[name+'_hybrid']=component if alpha<0 else baseline;row[name+'_count_component']=component;row[name+'_model_component']=0. if alpha<0 else baseline
        expected.append(row)
    expected=pd.DataFrame(expected);old=pd.read_csv(paths['impact_by_championship.csv']);old=old[old.setting.eq('actual')&old.policy.eq('current')].set_index('championship');max_error=max(abs(r.model_expected_flags-old.loc[r.championship,'wrong_flags'])for r in expected.itertuples());assert max_error<1e-10
    save('A4-by-championship',expected);save('A4-composition-cells',cell_rows);totals=[]
    for label,champs in [('all_18',all_champs),('history_9',history)]:
        x=expected[expected.championship.isin(champs)];n=len(champs);original=float(x.model_expected_flags.sum())
        for name,hybrid,count,rest in [('reference_M_R1_flat','reference_M_R1_flat_hybrid','reference_M_R1_flat_count_component','reference_M_R1_flat_model_component'),('all_legal','all_legal_hybrid','all_legal_count_component','all_legal_model_component'),('composition_matched','matched_hybrid_expected_flags','matched_counted_component','matched_model_component')]:
            total=float(x[hybrid].sum());c=float(x[count].sum());m=float(x[rest].sum());assert abs(total-c-m)<1e-10;totals.append(dict(cohort=label,championships=n,method=name,original_total=original,original_per_championship=original/n,hybrid_total=total,hybrid_per_championship=total/n,counted_component=c,model_component=m,share_of_hybrid_expected_flags_from_counts=c/total,negative_championships=int(x.alpha_ms.lt(0).sum()),negative_championship_field_share=float(x.loc[x.alpha_ms.lt(0),'field'].sum()/x.field.sum())))
    save('A4-hybrid-totals',totals)
    update('A4 complete: original 0.59/all-18 and 0.87/history-nine expectations independently reproduced; two requested pooled-count substitutions and a composition-matched alternative saved.')

    metrics=[]
    def add(key,value,source):metrics.append(dict(metric='evidence.count.'+key,value=float(value),source=source,scope='empirical counted share on fitted average-championship scale'))
    for row in counted:
        if row['championship']=='WCH2022':
            tag='reference'if row['population']=='reference_M_R1_flat'else'all'
            for key in ['starts','hits','known_athletes','unlinked_starts','share','per1000','ci_low_per1000','ci_high_per1000','threshold_ms']:add(tag+'.'+key,row[key],'count_evidence/A-counts.csv#'+row['population']+'/WCH2022')
            if tag=='all':add('all.model_donor_mix_per1000',row['model_donor_mix_per1000'],'count_evidence/A-counts.csv#all_legal/WCH2022/model_donor_mix_per1000')
    for row in correlations:
        if row['comparison']=='model_reference_per1000':
            tag='reference'if row['population']=='reference_M_R1_flat'else'all'
            add(tag+'.correlation',row['pearson'],'count_evidence/A3-correlations.csv#'+row['population'])
            group=[r for r in counted if r['population']==row['population']];add(tag+'.negative_championships',len(group),'count_evidence/A-counts.csv')
            add(tag+'.count_larger',sum(r['per1000']>r['model_reference_per1000']for r in group),'count_evidence/A-counts.csv')
    for row in totals:
        if row['method']=='composition_matched':
            for key in ['original_per_championship','hybrid_per_championship','share_of_hybrid_expected_flags_from_counts']:add(row['cohort']+'.'+key,row[key],'count_evidence/A4-hybrid-totals.csv#composition_matched/'+row['cohort'])
    save('metrics',metrics)
    from evidence_contract import validate
    validate('count',metrics,out)

if __name__=='__main__':
    import os
    root=Path(__file__).resolve().parents[1];dest=Path(os.environ['REPRO_OUTPUT_DIR'])/'count_evidence';dest.mkdir(exist_ok=False);run(root,dest,20000,20261127017)
