"""The start is in the time: compact 4.70-inch layout; saved values unchanged, no fit."""
from figure_style import *
import hashlib
from pathlib import Path


def main():
    shifts=csv('finishing/start_line_shifts.csv');shifts=shifts[shifts.line=='100m_line'].copy()
    pairs=csv('finishing/championship_time_replay_pairs.csv');wind=csv('finishing/wind_equivalents.csv')
    finals=csv('finishing/medal_candidate_finals.csv')
    probs=csv('medals/per_final.csv');selected=probs[probs.g_ms.eq(3.8)&probs.det_winner.eq(1)].sort_values(['year','comp','event','sex'])
    marks=pd.read_csv(ROOT/'data/wind/marks.csv',keep_default_na=False);case_rows=[]
    for r in selected.itertuples():
        z=marks[marks.race_id.eq(r.race_id)].copy();z['rank']=pd.to_numeric(z.place,errors='coerce');z=z[z['rank'].notna()].sort_values('rank');gold=z.iloc[0]
        z['changed_s']=pd.to_numeric(z.result,errors='coerce')+.0038*pd.to_numeric(z.lane,errors='coerce');other=z.sort_values('changed_s').iloc[0]
        difference=float(gold.lane)-float(other.lane)
        case_rows.append(dict(year=r.year,championship=r.comp,event=r.event,sex=r.sex,probability_winner=r.p_winner,lane_difference=difference,delay_difference_ms=3.8*difference,printed_margin_ms=1000*(float(other.result)-float(gold.result)),gradient_ms=3.8))
    cases=pd.DataFrame(case_rows)
    finish=csv('finishing/lane_fixed_effects.csv');finish=finish[(finish.championship=='WCH2025')&(finish.line=='100m_line')&(finish.outcome=='finish_ms')&finish.matched_reactions].iloc[0]
    reaction=js('finishing/reaction_sanity.json');usual=js('wind/summary-b.json')['verified_pairs_median_wind_difference_mps']
    coeff={'a':-.0449,'cp':.009459,'b':-.0042}
    starts=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False);dated=starts[starts.date.ne('')]
    calendar=dated.groupby('championship').date.min().str[:4].astype(int).rename('calendar_year').to_frame()
    params=json.loads((ROOT/'data/figure_parameters.json').read_text());confidence=params['confidence_level_pct'];photo=pd.Series(params['photo_finish']);design=params['times_design']
    reference_time=float(next(c for c in wind if c.startswith('tailwind_at_')).split('_at_')[1].split('s_')[0])
    linear=coeff['a']+coeff['cp']*reference_time;quadratic=coeff['b']
    def wind_to_ms(w):
        w=np.asarray(w);return -1000*(linear*w+quadratic*w*w)
    def ms_to_wind(ms):
        ms=np.asarray(ms);return (-linear+np.sqrt(linear*linear-4*quadratic*ms/1000))/(2*quadratic)
    assert np.allclose(ms_to_wind(-wind.delay_ms),wind.tailwind_at_10s_mps,atol=1e-10)
    assert np.allclose(ms_to_wind(wind.delay_ms),-wind.headwind_at_10s_mps,atol=1e-10)
    shifts['year']=shifts.championship.map(lambda c:int(calendar.loc[c,'calendar_year'])if c in calendar.index else int(c[-4:]))
    shifts=shifts.sort_values('year');assert len(shifts)==8
    indexed=shifts.set_index('championship');span=indexed.loc['WCH2025','shift_ms']-indexed.loc['WCH2022','shift_ms']
    assert [round(indexed.loc[c,'shift_ms'],1)for c in ['WCH2022','WCH2025','WCH2019','OG2020']]==[-21.4,29.8,-.6,-10.4]
    wind_span=wind[wind.delay_ms==round(span)].iloc[0];assert round(span)==51 and round(wind_span.tailwind_at_10s_mps,1)==1.1
    assert usual==.45 and confidence==95 and round(finish.b,1)==4.8 and round(finish.lo,1)==-4.7 and round(finish.hi,1)==14.3 and round(reaction['b'],1)==3.8
    assert len(cases)==3 and all(cases.lane_difference==3)and all(cases.delay_difference_ms.round(1)==11.4)
    assert int(photo.published_margin_ms)==5
    values=[]
    def record(panel,quantity,entity,raw,shown,unit,file,column,selector='',calculation=''):
        values.append({'panel':panel,'quantity':quantity,'entity':entity,'value':raw,'displayed':shown,'unit':unit,'source_file':file,'source_column':column,'source_row':selector,'calculation':calculation})
    shift_source='finishing/start_line_shifts.csv';pair_source='finishing/championship_time_replay_pairs.csv'
    for r in shifts.itertuples():
        selector=f'championship={r.championship};line=100m_line'
        record('A','start_line_shift',r.championship,r.shift_ms,f'{r.shift_ms:+.1f}'if r.championship in ['WCH2022','WCH2025']else '', 'ms',shift_source,'shift_ms',selector)
        record('A','calendar_year',r.championship,r.year,str(r.year),'year','data/starts.csv'if r.championship in calendar.index else shift_source,'calendar_year'if r.championship in calendar.index else'championship',selector,'calendar year, or year encoded in championship key')
    record('A','championship_span','2022 Worlds to 2025 Worlds',span,f'{span:.0f}','ms',shift_source,'shift_ms','WCH2022;WCH2025','2025 minus 2022')
    record('A','span_wind_equivalent','from calm at 10 s',wind_span.tailwind_at_10s_mps,f'{wind_span.tailwind_at_10s_mps:.1f}','m/s','finishing/wind_equivalents.csv','tailwind_at_10s_mps',f'delay_ms={round(span)}')
    record('A','usual_wind_gap','two heats of one round',usual,f'{usual:.2f}','m/s','wind/summary-b.json','verified_pairs_median_wind_difference_mps')
    record('A','reference_time','wind scale',reference_time,f'{reference_time:.2f}','s','finishing/wind_equivalents.csv','tailwind_at_10s_mps','column header','10 s reference encoded in column name')
    record('A','usual_gap_shading_boundary','tailwind relative to calm',float(wind_to_ms(usual)),'','ms','src/wind.py','coefficients.a;coefficients.cp;coefficients.b','w=usual_wind_gap','evaluate the published equation at the reference time')
    for tick in design['panel_a_shift_ticks_ms']:record('A','axis_tick','shift scale',tick,str(tick),'ms','data/figure_parameters.json','panel_a_shift_ticks_ms')
    for tick in design['panel_a_wind_ticks_mps']:record('A','axis_tick','wind scale',tick,f'{tick:+.1f}'if tick else'0','m/s','data/figure_parameters.json','panel_a_wind_ticks_mps',calculation='positions from src/wind.py; validated against wind_equivalents.csv')
    H=338.4
    fig=plt.figure(figsize=(6.5,H/72))
    heading(fig,'If the delay is in the signal, it is in the time')
    fig.text(.035,1-22/H,'The clock and the reaction time start from the same gun.',va='top',fontsize=8,color=GRAY)
    fig.text(.035,1-41/H,'A  A start line can be worth\nas much as wind.',fontsize=9.4,fontweight='bold',va='top',linespacing=1.1)
    fig.text(.53,1-41/H,'B  Two comparisons that reverse.',fontsize=9.4,fontweight='bold',va='top')
    a=fig.add_axes([.18,1-174.6/H,.29,86/H]);a.axvspan(float(wind_to_ms(usual)),0,color=LIGHT,zorder=0)
    a.barh(range(8),shifts.shift_ms,color=[BLUE if x<0 else ORANGE for x in shifts.shift_ms],height=.58,zorder=3)
    a.axvline(0,color=GRAY,lw=.6);a.set_yticks(range(8),[f'{r.year} '+('Olympics'if r.championship.startswith('OG')else'Worlds')for r in shifts.itertuples()])
    a.set_ylim(7.8,-.8);a.set_xlim(-45,45);a.set_xticks(design['panel_a_shift_ticks_ms']);a.set_xlabel('Fast \u2190 start-line shift (ms) \u2192 slow');clean(a)
    for i,r in enumerate(shifts.itertuples()):
        if r.championship in ['WCH2022','WCH2025']:a.annotate(f'{r.shift_ms:+.1f}',(r.shift_ms,i),xytext=(-3 if r.shift_ms<0 else 3,0),textcoords='offset points',ha='right'if r.shift_ms<0 else'left',va='center',fontsize=8,color=BLUE if r.shift_ms<0 else ORANGE)
    top=a.secondary_xaxis('top',functions=(ms_to_wind,wind_to_ms));top.set_xticks(design['panel_a_wind_ticks_mps'],[f'{x:+.1f}'if x else'0'for x in design['panel_a_wind_ticks_mps']]);top.set_xlabel('Equal to a wind of, in m/s',fontsize=8.2,labelpad=5);top.tick_params(length=0,pad=2,labelsize=8)
    a.text(5.5,1.7,f'{span:.0f} ms apart,\nabout {wind_span.tailwind_at_10s_mps:.1f} m/s\nfrom calm',fontsize=8,va='center')
    fig.text(.035,1-220/H,f'Usual wind gap between heats:\n{usual:.2f} m/s (shaded, at {reference_time:.2f} s)',fontsize=8,color=GRAY)
    # Two pairs of championship winners, not an adjustment from one run to another.
    bx=.53;printed_x=.80;removed_x=.93
    fig.text(printed_x,1-68/H,'Printed',fontsize=8,fontweight='bold',ha='center',va='top')
    fig.text(removed_x,1-68/H,'Start shift\nremoved',fontsize=8,fontweight='bold',ha='center',va='top')
    groups=[('W','OG2020','Women 100 m finals\nsame Tokyo stadium',1-68/H,[H-103,H-127],[10.61,10.61,10.62,10.58]),
            ('M','WCH2019','Men 100 m finals\nfastest winning time',1-155/H,[H-183,H-207],[9.76,9.77,9.76,9.74])]
    for sex,first,group,group_y,ys,expected in groups:
        row=pairs[(pairs.event=='100m')&(pairs.sex==sex)&(pairs.kind=='final_winner')&(pairs.championship_i==first)&(pairs.championship_j=='WCH2025')].iloc[0]
        assert [round(row[k]/1000,2)for k in ['time_i_ms','time_j_ms','adjusted_i_ms','adjusted_j_ms']]==expected
        fig.text(bx,group_y,group,fontsize=8,fontweight='bold',va='top',linespacing=1.1)
        for k,y in zip(['i','j'],ys):
            code=row['championship_'+k];year=int(calendar.loc[code,'calendar_year'])if code in calendar.index else int(code[-4:]);raw=row['time_'+k+'_ms']/1000;adjusted=row['adjusted_'+k+'_ms']/1000;shift=indexed.loc[code,'shift_ms'];precision=1 if code=='WCH2019'else 0
            fig.text(bx,y/H,f'{year} '+('Olympic Games'if code.startswith('OG')else'Worlds'),fontsize=8,color=BLUE if k=='i'else TEAL)
            fig.text(bx,(y-11)/H,f'start read {abs(shift):.{precision}f} ms '+('fast'if shift<0 else'slow'),fontsize=8,color=GRAY)
            fig.text(printed_x,y/H,f'{raw:.2f}',fontsize=8,ha='center',fontweight='bold'if row['time_'+k+'_ms']==min(row.time_i_ms,row.time_j_ms)else'normal',color=BLUE if k=='i'else TEAL)
            fig.text(removed_x,y/H,f'{adjusted:.2f}',fontsize=8,ha='center',fontweight='bold'if row['adjusted_'+k+'_ms']==min(row.adjusted_i_ms,row.adjusted_j_ms)else'normal',color=BLUE if k=='i'else TEAL)
            selector=f'event=100m;sex={sex};kind=final_winner;championship_i={first};championship_j=WCH2025'
            record('B','printed_winning_time',sex+' '+code,raw,f'{raw:.2f}','s',pair_source,'time_'+k+'_ms',selector,'divide ms by 1000')
            record('B','shift_removed_winning_time',sex+' '+code,adjusted,f'{adjusted:.2f}','s',pair_source,'adjusted_'+k+'_ms',selector,'divide ms by 1000')
            record('B','start_shift_annotation',sex+' '+code,shift,f'{abs(shift):.{precision}f}','ms',shift_source,'shift_ms',f'championship={code};line=100m_line','negative=fast; positive=slow')
            record('B','calendar_year',sex+' '+code,year,str(year),'year','data/starts.csv'if code in calendar.index else pair_source,'calendar_year'if code in calendar.index else'championship_'+k,selector)
    fig.text(.035,1-225/H,'C  Three lanes at Tokyo were worth 11 ms.',fontsize=9.4,fontweight='bold',va='top')
    fig.text(.985,1-225/H,'Winner changes',fontsize=8,fontweight='bold',ha='right',va='top')
    c=fig.add_axes([.40,1-273.6/H,.44,32/H]);margins=[];probabilities=[];labels=[]
    for row in cases.itertuples():
        candidate=finals[(finals.year==row.year)&(finals.championship==row.championship)&(finals.event==row.event)&(finals.sex==row.sex)].iloc[0]
        assert abs(candidate.probability_winner-row.probability_winner)<1e-12 and candidate.deterministic_winner==1
        is_photo=row.year==int(photo.year)and row.championship==photo.championship and row.event==photo.event and row.sex==photo.sex
        margin=float(photo.published_margin_ms)if is_photo else row.printed_margin_ms
        margins.append(margin);probabilities.append(candidate.probability_winner)
        label=f'{row.year} '+('Olympics'if row.championship=='OG'else'Worlds')+': '+('men'if row.sex=='M'else'women')+' '+('100 m hurdles'if row.event=='100mH'else'100 m');labels.append(label)
        entity=f'{row.year} {row.championship} {row.event} {row.sex}';selector=f'year={row.year};championship={row.championship};event={row.event};sex={row.sex}'
        record('C','winning_margin',entity,margin,f'{margin:g}'+(' (photo finish)'if is_photo else''),'ms','data/figure_parameters.json'if is_photo else'medals/per_final.csv','published_margin_ms'if is_photo else'printed_margin_ms',selector,'published photo finish replaces rounded printed tie'if is_photo else'')
        record('C','lane_difference',entity,row.lane_difference,str(row.lane_difference),'lanes','medals/per_final.csv','lane_difference',selector)
        record('C','lane_delay',entity,row.delay_difference_ms,f'{row.delay_difference_ms:.1f}','ms','medals/per_final.csv','delay_difference_ms',selector)
        record('C','lane_gradient',entity,row.gradient_ms,f'{row.gradient_ms:.1f}','ms/lane','medals/per_final.csv','gradient_ms',selector)
        record('C','winner_change_probability',entity,candidate.probability_winner,f'{100*candidate.probability_winner:.0f}%','probability','finishing/medal_candidate_finals.csv','probability_winner',selector,'multiply by 100 for percent')
        record('C','calendar_year',entity,row.year,str(row.year),'year','finishing/medal_candidate_finals.csv','year',selector)
    assert [round(p*100)for p in probabilities]==[63,100,63]
    delay=float(cases.delay_difference_ms.iloc[0]);c.barh(range(3),margins,color=BLUE,height=.48);c.axvline(delay,color=ORANGE,ls='--',lw=1)
    c.set_yticks(range(3),labels);c.set_ylim(2.6,-.6);c.set_xlim(0,13);c.set_xticks(design['panel_c_margin_ticks_ms']);c.set_xlabel('Winning margin (ms)');clean(c)
    for i,(margin,probability)in enumerate(zip(margins,probabilities)):
        c.annotate(f'{margin:g}'+(' (photo finish)'if i==1 else''),(margin,i),xytext=(3,0),textcoords='offset points',va='center',fontsize=8,color=BLUE)
        fig.text(.985,(1-(247.6+10*i)/H),f'{100*probability:.0f}%',ha='right',va='center',fontsize=8,fontweight='bold')
    fig.text(.40+.44*delay/13,1-226/H,f'{delay:.1f} ms',fontsize=8,color=ORANGE,ha='center',va='top')
    for tick in design['panel_c_margin_ticks_ms']:record('C','axis_tick','margin scale',tick,str(tick),'ms','data/figure_parameters.json','panel_c_margin_ticks_ms')
    footer=f'Replays that assume the measured shift is a delay in the start signal; they change no result.\nFinishing times at the Tokyo 100 m line rise {finish.b:.1f} ms per lane ({confidence:.0f}% interval {finish.lo:.1f} to {finish.hi:.1f}); readings rise {reaction["b"]:.1f}.'
    fig.text(.035,1-(303.5+17.04)/H,footer,fontsize=8,color=GRAY)
    for field,value in [('b',finish.b),('lo',finish.lo),('hi',finish.hi)]:record('Footer','finish_lane_slope_'+field,'Tokyo 2025, 100 m line',value,f'{value:.1f}','ms/lane','finishing/lane_fixed_effects.csv',field,'championship=WCH2025;line=100m_line;outcome=finish_ms;matched_reactions=True')
    record('Footer','reaction_lane_slope','Tokyo 2025, 100 m line',reaction['b'],f'{reaction["b"]:.1f}','ms/lane','finishing/reaction_sanity.json','b')
    record('Footer','confidence_level','finish interval',confidence,f'{confidence:.0f}','percent','data/figure_parameters.json','confidence_level_pct')
    pd.DataFrame(values).to_csv(OUT/'figures/figure_times_values.csv',index=False,lineterminator='\n')
    save(fig,'figure_times')
if __name__=='__main__':main()
