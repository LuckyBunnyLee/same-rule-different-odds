"""Exact common-heat wind certificates under upward gauge rounding."""
from pathlib import Path
from fractions import Fraction as F
import csv,json,os,itertools
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ['REPRO_OUTPUT_DIR'])
def corrected(event,t,w):return t+(-F('.0449')+F('.009459')*t)*w-F('.0042')*w*w if event=='100m'else t+F('.090'if event=='200m'else'.093')*w-F('.010')*w*w
def envelope(r):
    lo=r['w']-F('.10');hi=r['w'];values=[]
    for t in [r['t']-F('.01'),r['t']]:
        a=-F('.0449')+F('.009459')*t if r['event']=='100m'else F('.090'if r['event']=='200m'else'.093');b=F('.0042'if r['event']=='100m'else'.010');vertex=a/(2*b)
        for w in [lo,hi]+([vertex]if lo<=vertex<=hi else[]):values.append(corrected(r['event'],t,w))
    return min(values),max(values)
def support(a,b):
    if a['race_id']!=b['race_id']:
        x,y=envelope(a);u,v=envelope(b);return x-v,y-u
    lo=a['t']-b['t']-F('.01');hi=a['t']-b['t']+F('.01')
    if a['event']!='100m':return lo,hi
    values=[gap*(1+F('.009459')*w)for gap in [lo,hi]for w in [a['w']-F('.10'),a['w']]];return min(values),max(values)
def main():
    dest=OUT/'wind_rounding';dest.mkdir()
    def read(p):
        with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
    groups={}
    for r in read(OUT/'wind_all/analysis_marks.csv'):
        r=dict(r,t=F(r['time_s']),w=F(r['wind']));key='-'.join(r[k]for k in ['event','comp','year','sex','round']);groups.setdefault(key,[]).append(r)
    cohorts=[];pairs=[];ranks=[]
    for row in read(OUT/'wind_all/rounds.csv'):
        if row['verified_replay']!='True':continue
        field=[r for r in groups[row['cohort_id']]if r['qual']!='Q'];k=int(row['q_slots']);old={r['mark_id']for r in field if r['qual']=='q'};ordered=sorted(field,key=lambda r:(corrected(r['event'],r['t'],r['w']),r['mark_id']));new={r['mark_id']for r in ordered[:k]}
        incoming=[r for r in ordered if r['mark_id']in new-old];outgoing=sorted([r for r in field if r['mark_id']in old-new],key=lambda r:(r['t'],r['mark_id']))
        gi=go=0
        for r in field:
            differences=[support(o,r)for o in field if o['mark_id']!=r['mark_id']];best=1+sum(hi<=0 for lo,hi in differences);worst=1+sum(lo<0 for lo,hi in differences);selected=worst<=k;excluded=best>k
            gi+=r['mark_id']in new-old and selected;go+=r['mark_id']in old-new and excluded
            ranks.append(dict(cohort_id=row['cohort_id'],mark_id=r['mark_id'],best_rank_bound=best,worst_rank_bound=worst,guaranteed_selected=selected,guaranteed_excluded=excluded))
        pair_counts=[]
        for permutation in itertools.permutations(outgoing):pair_counts.append(sum(support(a,b)[1]<=0 for a,b in zip(incoming,permutation)))
        context={key:row[key]for key in ['cohort_id','event','comp','year','sex','round']}
        cohorts.append(dict(**context,changes=len(incoming),certain_field_lower_bound=max(gi,go),certain_pair_min=min(pair_counts,default=0),certain_pair_max=max(pair_counts,default=0)))
        for a,b in zip(incoming,outgoing):
            lo,hi=support(a,b);pairs.append(dict(**context,incoming_id=a['mark_id'],outgoing_id=b['mark_id'],minimum_advantage_ms=float(-1000*hi),certain=hi<=0,shared_heat=a['race_id']==b['race_id']))
    def write(name,rows):
        with(dest/name).open('x',encoding='utf-8',newline='')as f:w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    write('cohorts.csv',cohorts);write('pairs.csv',pairs);write('rank_bounds.csv',ranks)
    summary=dict(rounds=len(cohorts),changes=len(pairs),final_changes=sum(r['round']=='SF'for r in pairs),certain_pair_changes=sum(r['certain']for r in pairs),certain_pair_final_changes=sum(r['certain']and r['round']=='SF'for r in pairs),certain_field_changes=sum(r['certain_field_lower_bound']for r in cohorts),certain_field_final_changes=sum(r['certain_field_lower_bound']for r in cohorts if r['round']=='SF'),wind_interval='(printed - 0.10, printed], common to each heat',time_interval='(printed - 0.01, printed]',method='Exact rational polynomial support, time/wind corners and interior wind vertex; same-heat differences use one wind. Excluded lower endpoints justify a strict inversion when its supremum is zero.')
    (dest/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');write('metrics.csv',[dict(metric='wind_cert.'+k,value=float(v),source='wind_rounding/summary.json#'+k,scope='shared-heat rational rounding certificate')for k,v in summary.items()if isinstance(v,int)]);print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
