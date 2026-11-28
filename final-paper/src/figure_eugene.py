"""Preserve the approved Eugene panel at its existing physical scale."""
from figure_af_style import *
def draw_eugene(fig,height):
    paths=pd.read_csv(OUT/'comparison/eugene_step_paths.csv')
    cases=pd.read_csv(OUT/'figure_inputs/eugene-four-points.csv')
    release_paths=pd.read_csv(OUT/'figure_inputs/release-label-paths.csv')
    release_paths=release_paths[release_paths['order']=='release']
    decisions=cases
    assert cases.rt_ms.tolist()==[96,95,93,99]
    assert cases.limit_ms.tolist()==[100,81,81,85]
    live=fig.add_axes([.10,46.8/height,.88,129.6/height])
    for line,col,name,text_xy in [('straight100',BLUE,'100 m line',(510,81)),('straight110H',PURPLE,'110 m hurdles line',(355,89))]:
        g=paths[paths.line==line]
        live.step(g.start_boundary,g.limit_ms,where='post',lw=1.3,color=col)
        own=decisions[decisions.line==line]
        for row in own.itertuples():
            idx=np.searchsorted(g.start_boundary.to_numpy(),row.start_order,side='right')-1
            assert float(g.limit_ms.iloc[idx])==row.limit_ms
        first_change=g[g.limit_ms!=100].iloc[0]
        boundary=float(first_change.start_boundary)
        date='15 July'if line=='straight100'else'16 July'
        live.axvline(boundary,color=col,lw=.6,ls=':',alpha=.6)
        live.plot(boundary,float(first_change.limit_ms),'s',ms=3,color=col)
        # Keep the approved date-label positions while the alarm line moves.
        old_line=release_paths[release_paths.line==line]
        label_boundary={'straight100':50.5,'straight110H':157.5}[line] # Approved annotation positions only; not replay inputs.
        live.text(label_boundary,104,date+' alarm',ha='center',fontsize=9,color=col,bbox={'facecolor':'white','edgecolor':'none','pad':.25})
        live.annotate(name,(float(g.start_boundary.iloc[-1]),float(g.limit_ms.iloc[-1])),xytext=text_xy,fontsize=9,color=col,arrowprops={'arrowstyle':'-','color':col,'lw':.6})
    for row,offset in zip(cases.itertuples(),[(-7,-13),(-3,8),(-10,-15),(5,4)]):
        flagged=row.outcome=='timing flag';col=ORANGE if flagged else(BLUE if row.line=='straight100'else PURPLE)
        live.plot(row.start_order,row.rt_ms,'x'if flagged else('o'if row.line=='straight100'else '^'),color=col,ms=5,mew=1,markerfacecolor='white')
        live.annotate(f'{row.rt_ms:.0f}',(row.start_order,row.rt_ms),xytext=offset,textcoords='offset points',fontsize=9,color=col)
    live.text(.98,.90,'17 July: three not flagged',transform=live.transAxes,ha='right',fontsize=9,color=INK)
    live.text(.98,.78,'15 July: 96 flagged',transform=live.transAxes,ha='right',fontsize=9,color=ORANGE)
    live.set_xlim(0,600);live.set_ylim(78,108);live.set_xticks([0,100,200,300,400,500]);live.set_yticks([80,90,100])
    live.set_xlabel('Eugene starts in order');live.set_ylabel('Limit or reading (ms)');clean(live,'y')
    live.set_title('B  Eugene 2022: limits in force, start by start',loc='left',fontsize=9.4,pad=6)
    shown=paths.copy();shown.insert(0,'order','timetable');table(shown,'fig10_timetable_paths-v01.csv')
    shown=cases[['line','start_id','rt_ms','start_order','limit_ms','outcome','date']].copy();shown.insert(0,'order','timetable');table(shown,'fig10_timetable_four_points-v01.csv')
    return live
