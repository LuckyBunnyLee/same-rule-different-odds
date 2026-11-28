"""Figure 8: citation order, separated reading labels and compact times label."""
from figure_af_style import *
W,H=468.,410.4
BASE=OUT/'figure_inputs'
RULES=[('current','Current rule',INK,'-'),('day_25_10','Fix 1, limit moved',ORANGE,'--'),
 ('review_25_10','Fix 1, review only',TEAL,'-.'),('alarm_test_25_10','Fix 1, then a signal test',PURPLE,':')]

def main():
    calls=pd.read_csv(BASE/'figure10-call-curve-v01.csv')
    limits=pd.read_csv(BASE/'call-thresholds-v01.csv');limits['source_csv_row']=np.arange(len(limits))+2
    rules=pd.read_csv(BASE/'figure10-rule-curves-v01.csv')
    times=pd.read_csv(BASE/'medal-shares-v01.csv');times['source_csv_row']=np.arange(len(times))+2
    cross=pd.read_csv(BASE/'figure10-crossing-v01.csv').iloc[0]
    photos=pd.read_csv(BASE/'photo-thresholds-v01.csv');photo=photos[photos.parent_lane_slope_ms.eq(3.8)].iloc[0]
    fig=plt.figure(figsize=(6.5,H/72))
    def text(x,y,value,**kw):
        kw.setdefault('fontsize',8);kw.setdefault('va','top')
        return fig.text(x/W,1-y/H,value,**kw)
    text(16.38,4.6,'What holds whatever the cause',fontsize=11.2,fontweight='bold')
    text(53.82,37,'A  The calls',fontsize=9.4,fontweight='bold')
    text(285.48,37,'B  The rules',fontsize=9.4,fontweight='bold')
    text(53.82,55,'A flag stands above its marked share.',color=GRAY)
    a=fig.add_axes([.115,1-222/H,.365,132/H])
    b=fig.add_axes([.61,1-222/H,.37,132/H])
    a.plot(calls.rho,calls.eugene_legitimate_flagged_above_strict_per1000,color=BLUE,lw=1.4)
    typical=float(calls.typical_current_all_under100_per1000.iloc[0])
    a.axhline(typical,color=GRAY,lw=.8,ls='--')
    a.text(.025,1.15,'a typical championship,\nall readings under 0.100 s',fontsize=8,color=GRAY,va='bottom',linespacing=1.05)
    allen=limits[limits.reading_ms.eq(99)].iloc[0]
    a.axvspan(allen.rho_star_low,allen.rho_star_high,color=ORANGE,alpha=.15,lw=0)
    for r in limits.sort_values('rho_star').itertuples():
        a.axvline(r.rho_star,color=GRAY,lw=.6,ls=':')
        label=f'{r.reading_ms/1000:.3f} s'if r.reading_ms!=99 else'Devon Allen,\n0.099 s'
        label_height=10.5 if r.reading_ms==96 else 14.5
        a.text(r.rho_star-.006,label_height,label,rotation=90,fontsize=8,va='top',ha='right',linespacing=1.0)
    a.set_xlim(0,1);a.set_ylim(0,15);a.set_xticks([0,.5,1]);a.set_yticks([0,5,10,15],['','5','10','15'])
    a.set_ylabel('Legitimate starts flagged\nabove the strict limit, per 1,000',fontsize=8.2,labelpad=3)
    for ax in [a,b]:ax.set_xlabel('Share of the shift that is a true\nchange in response (ρ)',fontsize=8.2,labelpad=3);clean(ax,'y')
    for i,(key,label,col,ls)in enumerate(RULES):
        g=rules[rules.rule.eq(key)].sort_values('rho');b.plot(g.rho,g.errors_per_championship,color=col,ls=ls,lw=1.2)
        x=285.48;y=53+9.5*i
        fig.add_artist(plt.Line2D([x/W,(x+14)/W],[1-(y+3)/H]*2,color=col,ls=ls,lw=1.2,transform=fig.transFigure))
        text(x+18,y,label,color=col)
    crossing=float(cross.stops_helping_interpolated)
    day=rules[rules.rule.eq('day_25_10')].sort_values('rho')
    cy=float(np.interp(crossing,day.rho,day.errors_per_championship))
    b.plot(crossing,cy,'D',ms=3.5,color=ORANGE,zorder=5)
    b.annotate(f'{crossing:.2f}',(crossing,cy),xytext=(-2,17),textcoords='offset points',fontsize=8,ha='right',color=ORANGE,
      arrowprops={'arrowstyle':'-','color':ORANGE,'lw':.6})
    b.set_xlim(0,1);b.set_ylim(0,1);b.set_xticks([0,.5,1]);b.set_yticks([0,.5,1],['','0.5','1.0'])
    b.set_ylabel('Errors per championship',fontsize=8.2,labelpad=3)
    text(53.82,265,'C  The times',fontsize=9.4,fontweight='bold')
    c=fig.add_axes([.115,1-363/H,.865,84/H])
    for slope,col,ls,lw in [(2.5,GRAY,'--',1),(3.8,BLUE,'-',1.6),(5.2,ORANGE,':',1)]:
        g=times[times.parent_lane_slope_ms.eq(slope)].sort_values('share_in_times')
        c.plot(g.share_in_times,g.expected_new_winners,color=col,ls=ls,lw=lw,label=f'{slope:.1f} ms per lane')
    share=float(photo.strict_flip_boundary_share)
    central=times[times.parent_lane_slope_ms.eq(3.8)].sort_values('share_in_times')
    expectation=float(np.interp(share,central.share_in_times,central.expected_new_winners))
    c.plot(share,expectation,'o',ms=3.5,color=BLUE)
    c.annotate(f'Olympic 0.005 s final\nchanges above {share:.2f}',(share,expectation),xytext=(.60,.08),textcoords='data',fontsize=8,color=BLUE,
      arrowprops={'arrowstyle':'-','color':BLUE,'lw':.6})
    c.set_xlim(0,1);c.set_ylim(0,3.2);c.set_xticks([0,.25,.5,.75,1]);c.set_yticks([0,1,2,3],['','1','2','3'])
    c.set_xlabel('Share of the lane delay that is in the finishing times (τ)',fontsize=8.2,labelpad=3)
    c.set_ylabel('Expected finals with\na new winner, of 31',fontsize=8.2,labelpad=3);clean(c,'y')
    c.legend(loc='upper left',frameon=False,fontsize=8,handlelength=1.7,labelspacing=.25,borderpad=0)
    table(calls,'fig08_calls-values-v01.csv');table(limits,'fig08_call_thresholds-v01.csv')
    table(rules,'fig08_rules-values-v01.csv')
    shown=times[['parent_lane_slope_ms','share_in_times','effective_lane_slope_ms','expected_new_winners','probability_at_least_one_new_winner','source_csv_row']].rename(columns={'share_in_times':'tau'})
    table(shown,'fig08_times-values-v01.csv')
    table(pd.DataFrame([dict(annotation='rule_crossing',x=crossing,y=cy,source_file='crossings-v01.csv',source_csv_row=int(cross.source_csv_row)),
      dict(annotation='Olympic_photo_margin_boundary',x=share,y=expectation,source_file='photo-thresholds-v01.csv',source_csv_row=3),
      dict(annotation='typical_current_reference',y=typical,source_file='figure10-call-curve-v01.csv',source_csv_row=2)]),'fig08_annotations-values-v01.csv')
    save(fig,'figure_attribution')

if __name__=='__main__':main()
