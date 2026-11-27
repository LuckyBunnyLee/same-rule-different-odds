"""Wind panel B: two different sprinters; printed order reverses in still air."""
from figure_style import *
from decimal import Decimal
import hashlib

def values():
    pairs=pd.read_csv(ROOT/'data/wind/figure_final_pairs.csv').sort_values('order')
    marks=pd.read_csv(ROOT/'data/wind/marks.csv',keep_default_na=False).set_index('mark_id')
    changed=csv('wind_all/qualifier_changes.csv');rows=[]
    def still(t,w):
        t=Decimal(str(t));w=Decimal(str(w));return t-Decimal('.0449')*w+Decimal('.009459')*t*w-Decimal('.0042')*w*w
    for r in pairs.itertuples():
        took=marks.loc[r.outgoing_mark_id];missed=marks.loc[r.incoming_mark_id]
        assert r.outgoing_mark_id in set(changed[changed.change.eq('loses_q')].mark_id) and r.incoming_mark_id in set(changed[changed.change.eq('gains_q')].mark_id)
        assert took.event==missed.event=='100m' and took['round']==missed['round']=='SF'
        a=still(took.result,took.wind);b=still(missed.result,missed.wind);assert float(took.result)<float(missed.result) and a>b
        rows.append(dict(championship_year=int(took.year),sex='Men'if took.sex=='M'else'Women',round='semifinals',took_place_heat=int(took.heat),took_place_printed_s=f'{float(took.result):.2f}',took_place_wind_mps=f'{float(took.wind):+.1f}',took_place_still_air_s=f'{a:.3f}',missed_out_heat=int(missed.heat),missed_out_printed_s=f'{float(missed.result):.2f}',missed_out_wind_mps=f'{float(missed.wind):+.1f}',missed_out_still_air_s=f'{b:.3f}',still_air_gap_ms=f'{(a-b)*1000:.6f}'))
    result=pd.DataFrame(rows);assert len(result)==5
    result.to_csv(OUT/'figures/figure_06_values.csv',index=False,lineterminator='\n');return result

def main():
    places=values()
    counts=csv('wind_all/summary.csv').set_index('event').to_dict('index')
    fig=plt.figure(figsize=(6.5,3.25));heading(fig,'Wind changes scores and who reaches a final','The same rule acts on runs made in different wind.')
    a=fig.add_axes([.105,.30,.27,.46])
    a.plot([2,2.1],[1125,1113],'o-',color=BLUE,lw=1,ms=4,label='Current');a.plot([2,2.1],[1125,1124.4],'s-',color=TEAL,lw=1,ms=3.5,label='Continuous')
    a.set_xlim(1.985,2.13);a.set_ylim(1110,1129);a.set_xticks([2,2.1],['+2.0','+2.1']);a.set_yticks([1110,1120,1125]);a.set_xlabel('Wind reading (m/s)');a.set_ylabel('Result score (points)');clean(a,'y');panel(a,'A','The same 10.24 s run')
    a.annotate('1125',(2,1125),xytext=(0,6),textcoords='offset points',ha='center',fontsize=8,fontweight='bold')
    a.annotate('1124.4',(2.1,1124.4),xytext=(-3,-12),textcoords='offset points',ha='right',fontsize=8,color=TEAL)
    a.annotate('1113',(2.1,1113),xytext=(-3,5),textcoords='offset points',ha='right',fontsize=8,color=BLUE)
    a.text(1.994,1117.5,'12-point drop',fontsize=8,color=BLUE);a.legend(frameon=False,loc='lower left',fontsize=8,borderpad=0,handlelength=1,handletextpad=.3,labelspacing=.15)
    def text(x,y,value,**kwargs):
        kwargs.setdefault('fontsize',8)
        return fig.text(x/468,y/234,value,**kwargs)
    text(224.64,196,'B  Five places in 100 m finals went to\nthe slower run in still air.',fontsize=9.4,fontweight='bold',va='top',linespacing=1.05)
    text(349,160,'Printed time',fontweight='bold');text(349,151,'(wind)',fontweight='bold')
    text(421,160,'In still air',fontweight='bold');text(421,151,'(s)',fontweight='bold')
    for i,r in enumerate(places.itertuples()):
        y=137-i*19.8
        text(224.64,y-4.4,f'{r.championship_year} {r.sex}\nsemifinals',va='center',linespacing=1.05)
        text(284,y,'Took the place',color=BLUE)
        text(349,y,f'{r.took_place_printed_s} ({r.took_place_wind_mps})',color=BLUE,fontweight='bold')
        text(421,y,r.took_place_still_air_s,color=BLUE)
        text(284,y-8.8,'Missed out',color=TEAL)
        text(349,y-8.8,f'{r.missed_out_printed_s} ({r.missed_out_wind_mps})',color=TEAL)
        text(421,y-8.8,r.missed_out_still_air_s,color=TEAL,fontweight='bold')
    fig.text(.035,.10,f"100 m: {int(counts['100m']['changed_places'])} of {int(counts['100m']['time_places'])} places awarded on time\nchange, {int(counts['100m']['changed_final_places'])} of {int(counts['100m']['final_time_places'])} in finals.",fontsize=8,color=GRAY)
    fig.text(.48,.10,f"All four sprint events: {int(counts['ALL']['changed_places'])} of {int(counts['ALL']['time_places'])} places\nchange, {int(counts['ALL']['changed_final_places'])} of {int(counts['ALL']['final_time_places'])} in finals.",fontsize=8,color=GRAY)
    save(fig,'figure_06')
if __name__=='__main__':main()
