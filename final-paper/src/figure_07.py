"""Figure 9: compare the same nine championships; enlarge the saved Eugene paths."""
from figure_style import *
import hashlib

def main():
    scoreboard=csv('comparison/model_scoreboard.csv').set_index('policy')
    rows=[]
    for policy in ['current','day_one','guard','installation','calibration']:
        r=scoreboard.loc[policy]
        row=dict(policy=policy,wrong=round(r.wrong_all_reviews,2),early=round(r.early_all_reviews_pct),reviews=round(r.reviews,1))
        if policy=='day_one':row.update(wrong_upper=round(r.wrong_no_reviews,2),early_upper=round(r.early_no_reviews_pct))
        if policy=='installation':row.update(wrong_unsettled=round(r.wrong_no_reviews,2))
        rows.append(row)
    assert len(rows)==5 and scoreboard.championships.eq(9).all()
    paths=pd.read_csv(OUT/'comparison/eugene_step_paths.csv')
    decisions=pd.read_csv(OUT/'comparison/eugene_decisions.csv')
    alarms=pd.read_csv(OUT/'prospective/alarms.csv')
    ordered=decisions.drop_duplicates('race_id').timetable_no.to_numpy();assert np.all(np.diff(ordered)>0)
    cases=decisions[decisions.ruling=='FS'].sort_values('start_order')
    assert cases.rt_ms.tolist()==[96,95,93,99] and cases.limit_ms.tolist()==[100,81,81,85]
    assert cases.outcome.tolist()==['timing flag']+['no timing flag']*3
    fig=plt.figure(figsize=(6.5,5.0))
    fig.text(.035,.987,'Replayed start by start, the day-one rule clears three of the four Eugene readings',va='top',fontsize=9.4,fontweight='bold')
    fig.text(.035,.935,'Same nine championships with athlete histories, 2017\u20132025',va='top',fontsize=8,color=GRAY)
    policy=fig.add_axes([.035,.55,.28,.24]);policy.axis('off');policy.set_ylim(4.5,-.5)
    policy.set_title('Rule',loc='left',fontsize=9.4,pad=6)
    labels=['Current rule','1  Day-one rule\n(replayed start by start)',
            '2  Guard band\n(flag only under 85 ms)',
            '3  Signal test at the blocks,\nwith review',
            'Ceiling: every offset known\nin advance (not a rule)']
    colors=[BLUE,'#CC79A7',ORANGE,PURPLE,TEAL]
    for i,label in enumerate(labels):
        rows[i]['label']=label.replace('\n',' ')
        policy.text(0,i,label,va='center',fontsize=8,linespacing=1.0)
    wrong=fig.add_axes([.34,.55,.26,.24]);early=fig.add_axes([.66,.55,.15,.24])
    for ax,key,title,lim in [(wrong,'wrong','Wrong flags\nper championship',1.2),(early,'early','Early starts\npassing (%)',80)]:
        for i,row in enumerate(rows):
            value=row[key];ax.plot(value,i,'D'if i==1 else 'o',color=colors[i],ms=3.5,zorder=3)
            text=f'{value:.2f}'if key=='wrong'else f'{value:.0f}'
            upper=row.get(key+'_upper')
            if upper is not None:
                ax.errorbar(value,i,xerr=[[0],[upper-value]],fmt='none',ecolor=colors[i],elinewidth=.7,capsize=2,zorder=2)
                ax.annotate(text,(value,i),xytext=(-3,0),textcoords='offset points',ha='right',va='center',fontsize=8)
                ax.annotate(f'{upper:.2f}'if key=='wrong'else f'{upper:.0f}',(upper,i),xytext=(3,0),textcoords='offset points',va='center',fontsize=8)
            else:ax.annotate(text,(value,i),xytext=(3,0),textcoords='offset points',va='center',fontsize=8)
        ax.set_ylim(4.5,-.5);ax.set_xlim(-.04*lim,lim);ax.set_yticks([]);ax.set_xticks([])
        ax.spines['bottom'].set_visible(False);ax.spines['left'].set_visible(False)
        ax.set_title(title,loc='left',fontsize=9.4,pad=6)
    wrong.text(.30,3,'0.87 if no review\nis settled',transform=wrong.get_yaxis_transform(),va='center',fontsize=8,color=GRAY,linespacing=1.0)
    reviews=fig.add_axes([.84,.55,.14,.24]);reviews.axis('off');reviews.set_ylim(4.5,-.5)
    reviews.set_title('Reviews per\nchampionship',fontsize=9.4,pad=6)
    for i,row in enumerate(rows):reviews.text(.5,i,f'{row["reviews"]:g}',ha='center',va='center',fontsize=8)
    # The plotting areas divide 40:60 between the comparison and Eugene.
    live=fig.add_axes([.10,.13,.88,.36])
    for line,col,name,text_xy in [('straight100',BLUE,'100 m line',(510,81)),('straight110H',PURPLE,'110 m hurdles line',(355,89))]:
        g=paths[paths.line==line]
        live.step(g.start_boundary,g.limit_ms,where='post',lw=1.3,color=col)
        own=decisions[decisions.line==line]
        for row in own.itertuples():
            idx=np.searchsorted(g.start_boundary.to_numpy(),row.start_order,side='right')-1
            assert float(g.limit_ms.iloc[idx])==row.limit_ms
        alarm=alarms[(alarms.championship=='WCH2022')&(alarms.version=='L')&(alarms.scope==line)].iloc[0]
        boundary=float(alarm.starts_processed)+.5
        date='15 July'if line=='straight100'else '16 July'
        assert alarm.alarm_date==('2022-07-15'if line=='straight100'else '2022-07-16')
        live.axvline(boundary,color=col,lw=.6,ls=':',alpha=.6)
        live.plot(boundary,84 if line=='straight100'else 88,'s',ms=3,color=col)
        live.text(boundary,104,date+' alarm',ha='right'if line=='straight100'else'left',fontsize=9,color=col,bbox={'facecolor':'white','edgecolor':'none','pad':.25})
        live.annotate(name,(float(g.start_boundary.iloc[-1]),float(g.limit_ms.iloc[-1])),xytext=text_xy,fontsize=9,color=col,arrowprops={'arrowstyle':'-','color':col,'lw':.6})
    for row,offset in zip(cases.itertuples(),[(-7,-13),(-3,8),(-10,-15),(5,4)]):
        flagged=row.outcome=='timing flag';col=ORANGE if flagged else(BLUE if row.line=='straight100'else PURPLE)
        live.plot(row.start_order,row.rt_ms,'x'if flagged else('o'if row.line=='straight100'else '^'),color=col,ms=5,mew=1,markerfacecolor='white')
        live.annotate(f'{row.rt_ms:.0f}',(row.start_order,row.rt_ms),xytext=offset,textcoords='offset points',fontsize=9,color=col)
    live.text(.98,.90,'17 July: three not flagged',transform=live.transAxes,ha='right',fontsize=9,color=INK)
    live.text(.98,.78,'15 July: 96 flagged',transform=live.transAxes,ha='right',fontsize=9,color=ORANGE)
    live.set_xlim(0,600);live.set_ylim(78,108);live.set_xticks([0,100,200,300,400,500]);live.set_yticks([80,90,100])
    live.set_xlabel('Eugene starts in timetable order');live.set_ylabel('Limit or reading (ms)');clean(live,'y')
    live.set_title('Eugene 2022: limits in force, start by start',loc='left',fontsize=9.4,pad=6)
    pd.DataFrame(rows).to_csv(OUT/'comparison/figure_values.csv',index=False,lineterminator='\n')
    save(fig,'figure_07')
if __name__=='__main__':main()
