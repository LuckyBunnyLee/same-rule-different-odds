"""Signed outdoor start-line shifts and finishing-time replays from rebuilt outputs."""
from figure_style import *
W,H=468.,352.8

def draw(medals,shifts,pairs,coeff,cases,photo):
    fig=plt.figure(figsize=(W/72,H/72))
    def text(x,y,value,**kw):
        kw.setdefault('fontsize',8);kw.setdefault('va','top')
        return fig.text(x/W,1-y/H,value,**kw)
    text(16.38,4.6,'If the delay is in the signal, it is in the time.',fontsize=11.2,fontweight='bold')
    text(16.38,22,'The clock and the reaction time start from the same gun.',color=GRAY)
    text(16.38,35,'A  A start line can be worth\nmore than a medal.',fontsize=9.4,fontweight='bold',linespacing=1.1)
    text(248,41,'B  Same time on the clock,\na different race.',fontsize=9.4,fontweight='bold',linespacing=1.1)
    # A: fixed small vertical offsets distinguish three start lines in each row.
    a=fig.add_axes([84.24/W,1-173/H,135.72/W,71/H])
    a.set_xlim(-32,32);a.set_ylim(7.8,-.8)
    a.axvspan(-5,5,color=LIGHT,zorder=0)
    for ms in [-20,20]:a.axvline(ms,color=GRAY,lw=.55,ls=(0,(3,3)),zorder=1)
    championships=list(shifts.sort_values('calendar_year').championship.drop_duplicates())
    assert len(championships)==8
    names=[]
    for code in championships:
        year=int(shifts[shifts.championship==code].calendar_year.iloc[0])
        names.append(f'{year} '+('Olympics'if code.startswith('OG')else'Worlds'))
    a.set_yticks(range(8),names);a.set_xticks([-30,-20,-10,0,10,20,30])
    a.set_xlabel('Fast \u2190 start-line shift (ms) \u2192 slow',fontsize=8.2,labelpad=3)
    a.tick_params(length=0,pad=2,labelsize=8)
    a.spines['left'].set_visible(False)
    for row in range(8):a.axhline(row,color=LIGHT,lw=.35,zorder=0)
    style={'100m_line':('o',-.32,2.6*2**.5),'110mH_line':('^',0,2.8*2**.5),'200m_line':('s',.32,2.6*2**.5)}
    # Layout-only offsets provide clearance for the enlarged symbols.
    clearance_offsets={('WCH2015','100m_line'):-.48,('WCH2023','100m_line'):-.48,('WCH2023','110mH_line'):-.12,('WCH2023','200m_line'):.48,('OG2024','100m_line'):0,('OG2024','200m_line'):.48}
    for r in shifts.itertuples():
        marker,offset,size=style[r.line];row=championships.index(r.championship)
        offset=clearance_offsets.get((r.championship,r.line),offset)
        color=GRAY if abs(r.shift_ms)<=5 else BLUE if r.shift_ms<0 else ORANGE
        a.plot(r.shift_ms,row+offset,marker=marker,ms=size,mfc=color,mec='white',mew=.15,ls='',zorder=3)
        if r.championship in ['WCH2022','WCH2025']and r.line=='100m_line':
            a.annotate(f'{r.shift_ms:+.0f}',(r.shift_ms,row+offset),xytext=(-3 if r.shift_ms<0 else 3,0),textcoords='offset points',ha='right'if r.shift_ms<0 else'left',va='center',fontsize=8,color=color)
    axis_scale=round(js('finishing_speeds/summary.json')['M']['speed_mps']*.1,2)
    top=a.secondary_xaxis('top',functions=(lambda x:axis_scale*x,lambda x:x/axis_scale))
    top.set_xticks([-30,-20,-10,0,10,20,30],['30','20','10','0','10','20','30'])
    top.tick_params(length=0,pad=2,labelsize=8)
    text(120,79,"cm at the finish, men's 100 m",fontsize=8.2)
    text(16.38,69,'20 ms: a medal was decided by this\nor less in 20 of 31 finals.',linespacing=1.05)
    text(173,58,'within 5 ms',color=GRAY,bbox={'fc':LIGHT,'ec':'none','pad':.8})
    for marker,xp,label,tx in [('o',22,'100 m',28),('^',78,'110 m hurdles',84),('s',165,'200 m',171)]:
        fig.add_artist(plt.Line2D([xp/W],[1-203/H],marker=marker,ms=3.2*2**.5,mfc=INK,mec=INK,lw=0,transform=fig.transFigure))
        text(tx,198.5,label)
    text(16.38,210,'11 of 24 start lines read more than 5 ms\nfrom the other championships, 7 more than 10 ms.',color=GRAY,linespacing=1.05)
    # Hollow points are the printed times; solid points remove the saved shift.
    fig.add_artist(plt.Line2D([258/W],[1-74/H],marker='o',mfc='white',mec=INK,ms=4,lw=0,transform=fig.transFigure))
    text(266,69,'Printed')
    fig.add_artist(plt.Line2D([325/W],[1-74/H],marker='o',color=INK,ms=3,lw=0,transform=fig.transFigure))
    text(333,69,'Start shift removed')
    for sex,first,top_y,rows_y,bottom,limits,ticks,header,gap in [
        ('W','OG2020',84,[104,125],130,(10.5755,10.6235),[10.58,10.61,10.62],'Women 100 m finals · same Tokyo stadium','0.04 s, about 40 cm'),
        ('M','WCH2019',162,[182,203],208,(9.735,9.78),[9.74,9.76,9.77],'Men 100 m finals','Order reverses: 0.02 s, about 22 cm')]:
        text(248,top_y,header,fontweight='bold')
        row=pairs[(pairs.event=='100m')&(pairs.sex==sex)&(pairs.kind=='final_winner')&(pairs.championship_i==first)&(pairs.championship_j=='WCH2025')].iloc[0]
        expected=[10.61,10.61,10.62,10.58]if sex=='W'else[9.76,9.77,9.76,9.74]
        assert [round(row[k]/1000,2)for k in ['time_i_ms','time_j_ms','adjusted_i_ms','adjusted_j_ms']]==expected
        axis=fig.add_axes([337/W,1-bottom/H,120/W,35/H])
        axis.set_xlim(*limits);axis.set_ylim(-5/21,30/21);axis.set_yticks([])
        axis.set_xticks(ticks,[f'{t:.2f}'for t in ticks]);axis.tick_params(length=0,pad=2,labelsize=8)
        axis.spines['left'].set_visible(False);axis.spines['bottom'].set_bounds(ticks[0],ticks[-1])
        for k,y,row_y,color in [('i',1,rows_y[0],BLUE),('j',0,rows_y[1],TEAL)]:
            raw=row['time_'+k+'_ms']/1000;removed=row['adjusted_'+k+'_ms']/1000
            # Direct connectors replace the old table.
            axis.plot([raw,removed],[y,y],color=color,lw=1.3,zorder=2)
            axis.plot(raw,y,'o',ms=5,mfc='white',mec=color,mew=1,zorder=4)
            axis.plot(removed,y,'o',ms=3,mfc=color,mec=color,zorder=5)
            name=('2021 Olympic Games'if first=='OG2020'else'2019 Worlds')if k=='i'else'2025 Worlds'
            shift=('10 ms fast'if first=='OG2020'else'0.6 ms fast')if k=='i'else'30 ms slow'
            text(248,row_y-7.4,name,color=color)
            text(248,row_y+3.6,'start read '+shift,color=GRAY)
        text(248,bottom+14,gap,fontweight='bold')
    text(16.38,238,'C  Three lanes at Tokyo were worth 11 ms: enough to change three winners.',fontsize=9.4,fontweight='bold')
    text(461,250,'Winner changes',ha='right',fontweight='bold')
    finals=csv('finishing/medal_candidate_finals.csv')
    c=fig.add_axes([.40,1-290.6/H,.44,32/H]);margins=[];probs=[];labels=[]
    for r in cases.itertuples():
        candidate=finals[(finals.year==r.year)&(finals.championship==r.championship)&(finals.event==r.event)&(finals.sex==r.sex)].iloc[0]
        margins.append(float(photo.published_margin_ms)if r.year==int(photo.year)and r.championship==photo.championship and r.event==photo.event and r.sex==photo.sex else round(r.printed_margin_ms))
        probs.append(candidate.probability_winner)
        labels.append(f'{r.year} '+('Olympics'if r.championship=='OG'else'Worlds')+': '+('men'if r.sex=='M'else'women')+' '+('100 m hurdles'if r.event=='100mH'else'100 m'))
    assert margins==[10,5,10] and [round(p*100)for p in probs]==[63,100,63]
    delay=float(cases.delay_difference_ms.iloc[0]);assert round(delay,1)==11.4
    c.barh(range(3),margins,color=BLUE,height=.48);c.axvline(delay,color=ORANGE,ls='--',lw=1)
    c.set_yticks(range(3),labels);c.set_ylim(2.6,-.6);c.set_xlim(0,13);c.set_xticks([0,5,10]);c.set_xlabel('Winning margin (ms)');clean(c)
    for i,(margin,prob)in enumerate(zip(margins,probs)):
        c.annotate(f'{margin:g}'+(' (photo finish)'if i==1 else''),(margin,i),xytext=(3,0),textcoords='offset points',va='center',fontsize=8,color=BLUE)
        text(461,264.6+10*i,f'{100*prob:.0f}%',ha='right',va='center',fontweight='bold')
    text((.40+.44*delay/13)*W,250,f'{delay:.1f} ms',color=ORANGE,ha='center')
    finish=csv('finishing/lane_fixed_effects.csv')
    finish=finish[(finish.championship=='WCH2025')&(finish.line=='100m_line')&(finish.outcome=='finish_ms')&finish.matched_reactions].iloc[0]
    reaction=js('finishing/reaction_sanity.json')
    text(16.38,318.5,f'Replays that assume the measured shift is a delay in the start signal; they change no result.\nFinishing times at the Tokyo 100 m line rise {finish.b:.1f} ms per lane (95% interval {finish.lo:.1f} to {finish.hi:.1f}); readings rise {reaction["b"]:.1f}.',color=GRAY)
    save(fig,'figure_times')

def main():
    medals=csv('medal_margins/finals.csv');shifts=csv('line_shifts/outdoor24.csv')
    assert len(medals)==31 and sum(medals.minimum_medal_margin_ms<=20)==20
    assert len(shifts)==24 and sum(shifts.shift_ms.abs()>5)==11 and sum(shifts.shift_ms.abs()>10)==7
    pairs=csv('finishing/championship_time_replay_pairs.csv');wind=csv('finishing/wind_equivalents.csv')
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
    all_shifts=shifts.copy();shifts=shifts[shifts.line.eq('100m_line')].copy()
    shifts['year']=shifts.championship.map(lambda c:int(calendar.loc[c,'calendar_year'])if c in calendar.index else int(c[-4:]))
    shifts=shifts.sort_values('year');assert len(shifts)==8
    indexed=shifts.set_index('championship');span=indexed.loc['WCH2025','shift_ms']-indexed.loc['WCH2022','shift_ms']
    assert [round(indexed.loc[c,'shift_ms'],1)for c in ['WCH2022','WCH2025','WCH2019','OG2020']]==[-21.4,29.8,-.6,-10.4]
    draw(medals,all_shifts,pairs,coeff,cases,photo)
    from figure_times_values import export
    export(all_shifts,pairs,cases,photo,finish,reaction,confidence)
if __name__=='__main__':main()
