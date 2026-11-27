"""Matched-cell start-line shifts and whole-race bootstrap intervals."""
from pathlib import Path
import os,json
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
OUTDOOR=['WCH2015','WCH2017','WCH2019','OG2020','WCH2022','WCH2023','OG2024','WCH2025'];INDOOR=['WIC2024','WIC2025']
LINE={'100m':'100m_line','100mH':'100m_line','110mH':'110mH_line','200m':'200m_line','60m':'indoor60_line','60mH':'indoor60_line'}
DRAWS=10000;SEED=20261127

def main():
    dest=OUT/'line_shifts';dest.mkdir();raw=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False)
    raw['rt_ms']=1000*pd.to_numeric(raw.rt,errors='coerce');d=raw[raw.ruling.eq('valid')&raw.rt_ms.between(100,300)&raw.championship.isin(OUTDOOR+INDOOR)].copy();d['line']=d.event.map(LINE)
    cells=['event','sex','round'];key=['championship']+cells
    race=d.groupby(key+['race_id'],sort=True).rt_ms.agg(['sum','count']).reset_index();observed={};samples={};rng=np.random.default_rng(SEED)
    for k,z in race.groupby(key,sort=True):
        sums=z['sum'].to_numpy();sizes=z['count'].to_numpy();n=len(z)
        if n==1:s=np.full(DRAWS,float(sums[0]));w=np.full(DRAWS,float(sizes[0]))
        else:
            multiplicity=rng.multinomial(n,np.full(n,1/n),size=DRAWS);s=multiplicity @ sums;w=multiplicity @ sizes
        observed[k]=(float(sums.sum()),int(sizes.sum()));samples[k]=(s,w,s/w)
    rows=[];unmatched=[]
    for champ in OUTDOOR+INDOOR:
        pool=OUTDOOR if champ in OUTDOOR else INDOOR
        for line,g in d[d.championship.eq(champ)].groupby('line',sort=True):
            numerator=0.;denominator=0;draw_sum=np.zeros(DRAWS);draw_n=np.zeros(DRAWS);references=[]
            for cell,z in g.groupby(cells,sort=True):
                target=(champ,)+cell;peers=[(c,)+cell for c in pool if c!=champ and (c,)+cell in observed]
                if not peers:unmatched.append(dict(championship=champ,line=line,event=cell[0],sex=cell[1],round=cell[2],excluded_starts=len(z)));continue
                reference=np.mean([observed[p][0]/observed[p][1]for p in peers]);s,n=observed[target];numerator+=s-n*reference;denominator+=n;references.append(len(peers))
                reference_draw=np.mean([samples[p][2]for p in peers],axis=0);ss,nn,_=samples[target];draw_sum+=ss-nn*reference_draw;draw_n+=nn
            assert denominator and np.all(draw_n>0);point=numerator/denominator;lo,hi=np.quantile(draw_sum/draw_n,[.025,.975])
            rows.append(dict(championship=champ,calendar_year=2021 if champ=='OG2020'else int(champ[-4:]),line=line,reference_pool='other seven outdoor meets'if champ in OUTDOOR else'other one indoor meet',shift_ms=point,ci95_low_ms=float(lo),ci95_high_ms=float(hi),matched_starts=denominator,unmatched_starts=len(g)-denominator,races=g.race_id.nunique(),matched_cells=len(references),min_reference_meets_per_cell=min(references),max_reference_meets_per_cell=max(references),beyond5=abs(point)>5,beyond10=abs(point)>10))
    result=pd.DataFrame(rows);outdoor=result[result.championship.isin(OUTDOOR)];assert len(result)==26 and len(outdoor)==24
    result.to_csv(dest/'all26.csv',index=False,lineterminator='\n');outdoor.to_csv(dest/'outdoor24.csv',index=False,lineterminator='\n');pd.DataFrame(unmatched).to_csv(dest/'unmatched.csv',index=False,lineterminator='\n')
    summary={}
    for label,z in [('all26',result),('outdoor24',outdoor),('indoor2',result[~result.championship.isin(OUTDOOR)]),('outdoor100',outdoor[outdoor.line.eq('100m_line')])]:summary[label]=dict(cells=len(z),beyond5=int(z.beyond5.sum()),beyond10=int(z.beyond10.sum()))
    summary.update(draws=DRAWS,seed=SEED,threshold='Strict absolute point shift >5 or >10 ms; not interval exclusion.',reference='Equal championship means in exact event/sex/round cells; weighted by target starts; unmatched cells excluded.')
    (dest/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    metrics=[]
    for group,values in summary.items():
        if isinstance(values,dict):
            for k,v in values.items():metrics.append(dict(metric='lines.'+group+'.'+k,value=float(v),source='line_shifts/summary.json#'+group+'/'+k,scope='matched-cell line-shift recount'))
    pd.DataFrame(metrics).to_csv(dest/'metrics.csv',index=False,lineterminator='\n');print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
