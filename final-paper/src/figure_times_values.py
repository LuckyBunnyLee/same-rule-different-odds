"""Numerical provenance for every number in the finishing-time figure."""
from figure_style import *
def export(shifts,pairs,cases,photo,finish,reaction,confidence):
    rows=[]
    def add(panel,q,entity,value,shown,unit,source,column,selector='',calc=''):
        rows.append(dict(panel=panel,quantity=q,entity=entity,value=value,displayed=shown,unit=unit,source_file=source,source_column=column,source_row=selector,calculation=calc))
    for sex,first in [('W','OG2020'),('M','WCH2019')]:
        z=pairs[pairs.event.eq('100m')&pairs.sex.eq(sex)&pairs.kind.eq('final_winner')&pairs.championship_i.eq(first)&pairs.championship_j.eq('WCH2025')].iloc[0]
        for k in ['i','j']:
            code=z['championship_'+k];entity=sex+' '+code;year=2021 if code=='OG2020'else int(code[-4:]);shift=float(shifts[shifts.championship.eq(code)&shifts.line.eq('100m_line')].shift_ms.iloc[0]);precision=1 if code=='WCH2019'else 0
            for q,col in [('printed_winning_time','time_'+k+'_ms'),('shift_removed_winning_time','adjusted_'+k+'_ms')]:add('B',q,entity,z[col]/1000,f'{z[col]/1000:.2f}','s','finishing/championship_time_replay_pairs.csv',col,'sex='+sex+';championship_'+k+'='+code,'divide ms by 1000')
            add('B','start_shift_annotation',entity,shift,f'{abs(shift):.{precision}f}','ms','line_shifts/outdoor24.csv','shift_ms','championship='+code+';line=100m_line')
            add('B','calendar_year',entity,year,str(year),'year','data/starts.csv','date')
    finals=csv('finishing/medal_candidate_finals.csv')
    for r in cases.itertuples():
        z=finals[finals.year.eq(r.year)&finals.championship.eq(r.championship)&finals.event.eq(r.event)&finals.sex.eq(r.sex)].iloc[0];is_photo=r.year==int(photo.year)and r.championship==photo.championship and r.event==photo.event and r.sex==photo.sex
        margin=float(photo.published_margin_ms)if is_photo else r.printed_margin_ms;entity=f'{r.year} {r.championship} {r.event} {r.sex}'
        for q,v,shown,unit in [('winning_margin',margin,f'{margin:g}'+(' (photo finish)'if is_photo else''),'ms'),('lane_difference',r.lane_difference,f'{r.lane_difference:g}','lanes'),('lane_delay',r.delay_difference_ms,f'{r.delay_difference_ms:.1f}','ms'),('lane_gradient',r.gradient_ms,f'{r.gradient_ms:.1f}','ms/lane'),('winner_change_probability',z.probability_winner,f'{100*z.probability_winner:.0f}%','probability'),('calendar_year',r.year,str(r.year),'year')]:
            source,column,calc={
                'winning_margin':('data/figure_parameters.json','photo_finish.published_margin_ms','external photo-finish margin')if is_photo else('data/wind/marks.csv','result','1000 times the printed time difference between the winner and the lane-adjusted winner'),
                'lane_difference':('data/wind/marks.csv','lane','winner lane minus lane-adjusted winner lane'),
                'lane_delay':('data/wind/marks.csv','lane','lane difference times the declared 3.8 ms/lane scenario'),
                'lane_gradient':('src/medals.py','SLOPES','declared central scenario 3.8 ms/lane'),
                'winner_change_probability':('finishing/medal_candidate_finals.csv','probability_winner','multiply by 100 for displayed percent'),
                'calendar_year':('finishing/medal_candidate_finals.csv','year','calendar year')
            }[q]
            add('C',q,entity,v,shown,unit,source,column,calc=calc,selector='year='+str(r.year)+';event='+r.event+';sex='+r.sex)
    for v in [0,5,10]:add('C','axis_tick','margin scale',v,str(v),'ms','data/figure_parameters.json','panel_c_margin_ticks_ms')
    for key in ['b','lo','hi']:add('Footer','finish_lane_slope_'+key,'Tokyo 2025, 100 m line',finish[key],f'{finish[key]:.1f}','ms/lane','finishing/lane_fixed_effects.csv',key,'WCH2025;100m_line;finish_ms;matched_reactions=True')
    add('Footer','reaction_lane_slope','Tokyo 2025, 100 m line',reaction['b'],f'{reaction["b"]:.1f}','ms/lane','finishing/reaction_sanity.json','b')
    add('Footer','confidence_level','finish interval',confidence,f'{confidence:.0f}','percent','data/figure_parameters.json','confidence_level_pct')
    for sex,first,label in [('W','OG2020','women'),('M','WCH2019','men')]:
        z=pairs[pairs.event.eq('100m')&pairs.sex.eq(sex)&pairs.kind.eq('final_winner')&pairs.championship_i.eq(first)&pairs.championship_j.eq('WCH2025')].iloc[0]
        gap=round(abs(z.adjusted_i_ms-z.adjusted_j_ms)/1000,2)
        for entity,v,unit in [(label+' shift-removed gap',gap,'s'),(label+' distance equivalent',gap*js('finishing_speeds/summary.json')[sex]['speed_mps']*100,'cm')]:add('B','brief_annotation',entity,v,f'{round(v):g}'if unit=='cm'else f'{v:g}',unit,'finishing/championship_time_replay_pairs.csv','adjusted_i_ms;adjusted_j_ms','sex='+sex+';championship_i='+first+';championship_j=WCH2025','difference rounded to .01 s; convert at declared 10 m/s')
    add('C','brief_annotation','rounded lane delay',round(float(cases.delay_difference_ms.iloc[0])),str(round(float(cases.delay_difference_ms.iloc[0]))),'ms','data/wind/marks.csv','lane',calc='rounded lane difference times the 3.8 ms/lane scenario')
    add('C','brief_annotation','finals whose winner can change',len(cases),'three','count','medals/per_final.csv','det_winner','g_ms=3.8','count deterministic winner changes')
    for entity,ticks in [('women',[10.58,10.61,10.62]),('men',[9.74,9.76,9.77])]:
        for v in ticks:add('B','time_axis_tick',entity,v,f'{v:.2f}','s','src/figure_times.py','ticks')
    source='line_shifts/outdoor24.csv'
    for r in shifts.itertuples():add('A','start_line_shift',r.championship+' '+r.line,r.shift_ms,f'{r.shift_ms:+.0f}'if r.championship in ['WCH2022','WCH2025']and r.line=='100m_line'else'','ms',source,'shift_ms','championship='+r.championship+';line='+r.line,'signed full precision; fixed vertical separation by line')
    for code,g in shifts.sort_values('calendar_year').groupby('championship',sort=False):
        year=int(g.calendar_year.iloc[0]);add('A','championship_calendar_year',code,year,str(year),'year',source,'calendar_year','championship='+code)
    for line,distance,label in [('100m_line',100,'100 m'),('110mH_line',110,'110 m hurdles'),('200m_line',200,'200 m')]:add('A','marker_key',line,distance,label,'m',source,'line','line='+line)
    for q,v in [('outdoor_lines',len(shifts)),('strict_count_gt_5',sum(shifts.shift_ms.abs()>5)),('strict_count_gt_10',sum(shifts.shift_ms.abs()>10))]:add('A',q,q,int(v),str(v),'count',source,'shift_ms','strict absolute point threshold before rounding')
    for v in [-30,-20,-10,0,10,20,30]:
        add('A','signed_axis_tick',str(v)+' ms',v,str(v),'ms','src/figure_times.py','signed_axis_ticks')
        add('A','distance_axis_tick',str(v)+' cm',abs(v),str(abs(v)),'cm','src/figure_times.py','distance_axis_ticks',calc='signed centimetre tick at cm / plotted cm-per-ms scale')
    for q,values,shown in [('axis_bound',[-32,32],''),('neutral_band_edge',[-5,5],'within 5 ms'),('medal_reference_line',[-20,20],'20 ms'),('strict_count_threshold',[5,10],None)]:
        for v in values:add('A',q,str(v),v,str(v)if shown is None else shown,'ms','src/figure_times.py',q)
    medals=csv('medal_margins/finals.csv');count=int(sum(medals.minimum_medal_margin_ms<=20))
    for entity,v in [('finals',len(medals)),('finals with a medal margin <=20 ms',count)]:add('A','medal_annotation',entity,v,str(v),'count','medal_margins/finals.csv','minimum_medal_margin_ms')
    speed=js('finishing_speeds/summary.json');men=round(speed['M']['speed_mps'],2);women=round(speed['W']['speed_mps'],2);scale=round(men*.1,2)
    for panel,q,value,unit in [('B','speed_men_last10_mps',men,'m/s'),('B','speed_women_last10_mps',women,'m/s'),('A','cm_per_ms_men',men*.1,'cm/ms'),('B','cm_per_ms_women',women*.1,'cm/ms'),('A','cm_per_ms_axis_men',scale,'cm/ms')]:add(panel,q,q,value,f'{value:g}',unit,'finishing_speeds/summary.json','speed_mps','M or W','published split arithmetic, with explicit axis rounding')
    for cm in [-30,-20,-10,0,10,20,30]:add('A','distance_axis_position_ms',str(cm)+' cm',cm/scale,f'{cm/scale:.2f}','ms','finishing_speeds/summary.json','speed_mps','M','signed centimetre tick divided by plotted cm/ms')
    assert len(rows)==128
    pd.DataFrame(rows).to_csv(output_root()/'figure_times_values.csv',index=False,lineterminator='\n')
