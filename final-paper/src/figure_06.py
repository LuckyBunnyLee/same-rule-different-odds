"""Four wind panels from freshly regenerated calibration and fixed-cohort replays."""
from figure_style import *
from decimal import Decimal
from scipy.stats import t as student_t
from pathlib import Path
import hashlib
W,H=468.,403.2
def values():
    output_root()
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


def prepare():
    BASE=OUT/'wind_extended'
    pairs=pd.read_csv(BASE/'figure_pairs.csv');pairs['source_csv_row']=np.arange(len(pairs))+2
    pairs=pairs[pairs.event=='100m'].sort_values('predicted_difference_s_adjusted',kind='stable').reset_index(drop=True)
    fit=pd.read_csv(BASE/'pairs/calibration.csv');fit=fit[fit.event=='100m'].iloc[0]
    assert len(pairs)==int(fit.pairs_or_starts)==749 and int(fit.athletes)==278
    assert [round(fit[k],2)for k in['b','lo','hi']]==[.85,.54,1.15]
    assert abs(pairs.predicted_difference_s_adjusted.mean())<1e-10 and abs(pairs.observed_adjusted_difference_s.mean())<1e-10
    bins=[];membership=[]
    for index,indices in enumerate(np.array_split(np.arange(len(pairs)),8),1):
        group=pairs.iloc[indices];n=len(group)
        x=group.predicted_difference_s_adjusted;y=group.observed_adjusted_difference_s
        se=float(y.std(ddof=1)/np.sqrt(n));critical=float(student_t.ppf(.975,n-1))
        mean=float(y.mean());half=critical*se
        bins.append({'bin':index,'n':n,'x_min':float(x.min()),'x_max':float(x.max()),'x_mean':float(x.mean()),'y_mean':mean,'y_sd':float(y.std(ddof=1)),'y_se':se,'t_critical':critical,'ci95_low':mean-half,'ci95_high':mean+half})
        for row in group.itertuples():membership.append({'source_csv_row':row.source_csv_row,'bin':index,'predicted_difference_s_adjusted':row.predicted_difference_s_adjusted,'observed_adjusted_difference_s':row.observed_adjusted_difference_s})
    bins=pd.DataFrame(bins);assert bins.n.sum()==749 and bins.n.max()-bins.n.min()<=1
    plain=pd.read_csv(BASE/'pairs/plain-count.csv');plain=plain[plain.event=='ALL'].iloc[0]
    assert [int(plain.faster_in_favourable_wind),int(plain.pairs)]==[273,410]
    sensitivity=pd.read_csv(BASE/'variants/sensitivity.csv')
    scales=sensitivity[sensitivity.scale.notna()].sort_values('scale')
    assert scales.scale.tolist()==[.5,.75,1,1.25,1.5]
    assert scales.final_places_changed.tolist()==[7,11,13,14,15]
    own=sensitivity[sensitivity.variant=='own_estimate'].iloc[0];assert own.final_places_changed==10
    places=values()
    counts=csv('wind_all/summary.csv').set_index('event').to_dict('index')
    counts={k:{c:int(v) for c,v in row.items()}for k,row in counts.items()}
    assert [counts['100m'][k]for k in ['time_places','changed_places','final_time_places','changed_final_places']]==[92,8,28,5]and [counts['ALL'][k]for k in ['time_places','changed_places','final_time_places','changed_final_places']]==[245,32,89,13]
    return bins,pd.DataFrame(membership),fit,plain,scales,own,places,counts

def export_values(bins,membership,fit,plain,scales,own,counts):
    dest=output_root()
    for frame,name in[(bins,'fig08_panelA_bins-v01.csv'),(membership,'fig08_panelA_membership-v01.csv')]:
        with(dest/name).open('x',encoding='utf-8',newline='')as f:frame.to_csv(f,index=False,lineterminator='\n')
    records=[]
    def record(panel,quantity,entity,value,shown,unit,source,column,selector='',calculation=''):
        records.append({'panel':panel,'quantity':quantity,'entity':entity,'value':value,'displayed':shown,'unit':unit,'source_file':source,'source_column':column,'source_row':selector,'calculation':calculation})
    for row in bins.itertuples():
        for key in['n','x_min','x_max','x_mean','y_mean','y_sd','y_se','t_critical','ci95_low','ci95_high']:
            value=getattr(row,key)
            record('A',key,f'bin {row.bin}',value,''if key not in['x_mean','y_mean','ci95_low','ci95_high']else f'{value:.12g}','count'if key=='n'else'unitless'if key=='t_critical'else's','wind_extended/figure_pairs.csv','predicted_difference_s_adjusted;observed_adjusted_difference_s',f'event=100m; equal-count bin={row.bin}','stable sort by centered x; array_split into eight bins; mean interval = mean +/- t(.975,n-1)*sample_sd/sqrt(n)')
    for key,label in[('b','saved calibration slope'),('lo','saved slope interval low'),('hi','saved slope interval high')]:record('A',key,label,float(fit[key]),f'{fit[key]:.2f}','unitless','wind_extended/pairs/calibration.csv',key,'event=100m','saved result; not refitted')
    for key in['pairs_or_starts','athletes']:record('A',key,'100 m',int(fit[key]),str(int(fit[key])),'count','wind_extended/pairs/calibration.csv',key,'event=100m')
    record('A','line_intercept','centered calibration',0,'','s','wind_extended/pairs/validation.json','A: within-transition centering','100m','zero for the supplied centered x and y; slope from saved table')
    for key in['faster_in_favourable_wind','pairs']:record('A',key,'all four events',int(plain[key]),str(int(plain[key])),'count','wind_extended/pairs/plain-count.csv',key,'event=ALL','corrected plain count, superseding original orientation')
    record('A','wind_separation_cutoff','corrected plain count',1,'1','m/s','wind_extended/pairs/validation.json','A.3 corrected descriptive count','winds >=1 m/s apart')
    record('A','mean_interval_level','bin mean',95,'','percent','src/figure_06.py','Panel A','95% intervals for mean of y','nominal descriptive pair-level Student-t intervals; saved slope interval separately uses athlete clustering')
    record('A','reference_slope','one-to-one',1,'One-to-one','unitless','src/figure_06.py','Panel A','dashed one-to-one line')
    for row in scales.itertuples():
        record('C','wind_multiplier',row.variant,row.scale,str(row.scale),'multiple','wind_extended/variants/sensitivity.csv','scale','variant='+row.variant)
        record('C','final_places_changed',row.variant,int(row.final_places_changed),str(int(row.final_places_changed)),'places','wind_extended/variants/sensitivity.csv','final_places_changed','variant='+row.variant)
    record('C','own_final_places_changed','own-data adjustment',int(own.final_places_changed),str(int(own.final_places_changed)),'places','wind_extended/variants/sensitivity.csv','final_places_changed','variant=own_estimate','horizontal marker is a y-level comparison, not an estimated multiplier')
    record('C','final_places_denominator','all four events',counts['ALL']['final_time_places'],str(counts['ALL']['final_time_places']),'places','wind_all/summary.csv','ALL.final_time_places')
    with(dest/'fig08_wind-values-v01.csv').open('x',encoding='utf-8',newline='')as f:pd.DataFrame(records).to_csv(f,index=False,lineterminator='\n')
    summary={'pairs_100m':int(fit.pairs_or_starts),'sprinters_100m':int(fit.athletes),'bin_counts':bins.n.astype(int).tolist(),'slope':float(fit.b),'slope_ci95':[float(fit.lo),float(fit.hi)],'fit_refitted':False,'bin_interval_method':'descriptive pair-level Student-t mean interval; t(.975,n-1)*sample_sd/sqrt(n)','corrected_faster_count':int(plain.faster_in_favourable_wind),'corrected_high_wind_pairs':int(plain.pairs),'scales':scales.scale.tolist(),'changed_final_places':scales.final_places_changed.astype(int).tolist(),'own_changed_final_places':int(own.final_places_changed),'final_places_denominator':counts['ALL']['final_time_places'],'values_records':len(records)}
    with(dest/'fig08_source-check-v01.json').open('x',encoding='utf-8')as f:json.dump(summary,f,indent=2)

def main():
    bins,membership,fit,plain,scales,own,places,counts=prepare()
    fig=plt.figure(figsize=(W/72,H/72))
    def text(x,y,value,**kw):
        kw.setdefault('fontsize',8);kw.setdefault('va','top')
        return fig.text(x/W,1-y/H,value,**kw)
    text(16.38,4.6,'Wind decides places, and the adjustment holds on the same sprinters.',fontsize=11.2,fontweight='bold')
    text(16.38,24,'The same rule acts on runs made in different wind.',color=GRAY)
    text(16.38,38,'A  The same sprinters,\na different wind.',fontsize=9.4,fontweight='bold',linespacing=1.05)
    text(16.38,64,f'Slope {fit.b:.2f} (95% interval {fit.lo:.2f} to {fit.hi:.2f})',color=BLUE)
    text(16.38,77,f'{int(fit.pairs_or_starts)} pairs, {int(fit.athletes)} sprinters',color=GRAY)
    fig.add_artist(plt.Line2D([133/W,143/W],[1-82/H]*2,color=GRAY,lw=.7,ls='--',transform=fig.transFigure))
    text(146,77,'One-to-one',color=GRAY)
    a=fig.add_axes([51/W,1-166/H,154/W,68/H])
    line_x=np.array([-.085,.085])
    a.plot(line_x,line_x,color=GRAY,lw=.7,ls='--',zorder=1)
    a.plot(line_x,float(fit.b)*line_x,color=BLUE,lw=1,zorder=2)
    a.errorbar(bins.x_mean,bins.y_mean,yerr=np.array([bins.y_mean-bins.ci95_low,bins.ci95_high-bins.y_mean]),fmt='o',color=BLUE,mfc=BLUE,ms=3.2,lw=.7,capsize=2,zorder=3)
    a.set_xlim(-.085,.085);a.set_ylim(-.10,.15)
    a.set_xticks([-.08,0,.08],['-0.08','0','0.08']);a.set_yticks([-.1,0,.1],['-0.10','0','0.10'])
    a.set_xlabel('Predicted change in time (s)',fontsize=8.2,labelpad=3);a.set_ylabel('Observed change (s)',fontsize=8.2,labelpad=3);clean(a,'y');a.tick_params(axis='x',pad=4)
    # B retains the existing table at its original point coordinates.
    text(224.64,38,'B  Five places in 100 m finals went to\nthe slower run in still air.',fontsize=9.4,fontweight='bold',linespacing=1.05)
    text(349,74,'Printed time',va='baseline',fontweight='bold');text(349,83,'(wind)',va='baseline',fontweight='bold')
    text(421,74,'In still air',va='baseline',fontweight='bold');text(421,83,'(s)',va='baseline',fontweight='bold')
    for i,row in enumerate(places.itertuples()):
        y=97+i*19.8
        text(224.64,y+4.4,f'{row.championship_year} {row.sex}\nsemifinals',va='center',linespacing=1.05)
        text(284,y,'Took the place',va='baseline',color=BLUE)
        text(349,y,f'{row.took_place_printed_s} ({row.took_place_wind_mps})',va='baseline',color=BLUE,fontweight='bold')
        text(421,y,row.took_place_still_air_s,va='baseline',color=BLUE)
        text(284,y+8.8,'Missed out',va='baseline',color=TEAL)
        text(349,y+8.8,f'{row.missed_out_printed_s} ({row.missed_out_wind_mps})',va='baseline',color=TEAL)
        text(421,y+8.8,row.missed_out_still_air_s,va='baseline',color=TEAL,fontweight='bold')
    text(16.38,197,f'All four events: faster in the more favourable wind in {int(plain.faster_in_favourable_wind)} of {int(plain.pairs)} pairs with winds 1 m/s or more apart.',color=GRAY)
    text(16.38,217,'C  Places in finals change\nwhatever the size of the wind effect.',fontsize=9.4,fontweight='bold',linespacing=1.05)
    text(224.64,217,'D  The same 10.24 s run',fontsize=9.4,fontweight='bold')
    c=fig.add_axes([51/W,1-327/H,154/W,72/H])
    c.plot(scales.scale,scales.final_places_changed,'o-',color=BLUE,lw=1,ms=3.5)
    for row in scales.itertuples():
        accent=row.variant=='published';color=ORANGE if accent else BLUE
        if accent:c.plot(row.scale,row.final_places_changed,'o',ms=4.5,color=ORANGE,zorder=4)
        c.annotate(str(int(row.final_places_changed)),(row.scale,row.final_places_changed),xytext=(0,5),textcoords='offset points',ha='center',fontsize=8,color=color)
    own_y=float(own.final_places_changed)
    c.axhline(own_y,xmin=.78,xmax=.92,color=TEAL,lw=1.1)
    c.annotate(f'Our own estimate: {int(own_y)}',xy=(1.40,own_y),xytext=(.86,own_y-2.5),fontsize=8,color=TEAL,va='top',arrowprops={'arrowstyle':'-','color':TEAL,'lw':.6})
    c.set_xlim(.45,1.55);c.set_ylim(0,16)
    c.set_xticks(scales.scale,['0.5','0.75','1.0','1.25','1.5']);c.set_yticks([0,4,8,12,16])
    for label,value in zip(c.get_xticklabels(),scales.scale):
        if value==1:label.set_color(ORANGE);label.set_fontweight('bold')
    c.set_xlabel('Wind effect / published adjustment',fontsize=8.2,labelpad=3)
    c.set_ylabel(f'Places in finals\nthat change (of {counts["ALL"]["final_time_places"]})',fontsize=8.2,labelpad=3)
    clean(c,'y')
    # D keeps the approved score anchors, deduction and legend.
    d=fig.add_axes([292/W,1-327/H,154/W,72/H])
    d.plot([2,2.1],[1125,1113],'o-',color=BLUE,lw=1,ms=4,label='Current')
    d.plot([2,2.1],[1125,1124.4],'s-',color=TEAL,lw=1,ms=3.5,label='Continuous')
    d.set_xlim(1.985,2.13);d.set_ylim(1110,1129);d.set_xticks([2,2.1],['+2.0','+2.1']);d.set_yticks([1110,1120,1125])
    d.set_xlabel('Wind reading (m/s)',fontsize=8.2,labelpad=3);d.set_ylabel('Result score (points)',fontsize=8.2,labelpad=3);clean(d,'y')
    d.annotate('1125',(2,1125),xytext=(0,6),textcoords='offset points',ha='center',fontsize=8,fontweight='bold')
    d.annotate('1124.4',(2.1,1124.4),xytext=(-3,-12),textcoords='offset points',ha='right',fontsize=8,color=TEAL)
    d.annotate('1113',(2.1,1113),xytext=(5,0),textcoords='offset points',ha='left',va='center',fontsize=8,color=BLUE)
    d.text(1.994,1117.5,'12-point drop',fontsize=8,color=BLUE)
    d.legend(frameon=False,loc='lower left',fontsize=8,borderpad=0,handlelength=1,handletextpad=.3,labelspacing=.15)
    text(16.38,364,f'100 m: {counts["100m"]["changed_places"]} of {counts["100m"]["time_places"]} places awarded on time\nchange, {counts["100m"]["changed_final_places"]} of {counts["100m"]["final_time_places"]} in finals.',color=GRAY)
    text(224.64,364,f'All four sprint events: {counts["ALL"]["changed_places"]} of {counts["ALL"]["time_places"]} places\nchange, {counts["ALL"]["changed_final_places"]} of {counts["ALL"]["final_time_places"]} in finals.',color=GRAY)
    export_values(bins,membership,fit,plain,scales,own,counts)
    save(fig,'figure_06')

if __name__=='__main__':main()
