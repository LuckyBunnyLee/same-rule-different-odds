"""Figure 10: Fix 3 uses the same normal-error signal-test model as Fix 1."""
from figure_af_style import *
from figure_eugene import draw_eugene
from matplotlib.lines import Line2D
W,H=468.,446.4
BASE=OUT/'figure_inputs'
STYLES={'current':(INK,'o','-'),'day_25_10':(ORANGE,'D','-'),
 'review_25_10':(TEAL,'s','--'),'alarm_test_25_10':(PURPLE,'^','-.'),
 'installation':(BLUE,'v',':'),'ceiling_paper':(GRAY,'P','-')}

def main():
    points=pd.read_csv(BASE/'rule-points-v01.csv')
    guard=pd.read_csv(BASE/'figure9-guard-curve-v01.csv')
    paper=pd.read_csv(BASE/'figure9-paper-guard-v01.csv').iloc[0]
    curve=pd.read_csv(BASE/'single-limit-curve-v01.csv')
    marks=pd.read_csv(BASE/'new-marks-v01.csv')
    edge=pd.read_csv(BASE/'offscale-arrow-v01.csv').iloc[0]
    proposed94=marks[marks.fixed_limit_ms.eq(94)].iloc[0]
    proposed115=marks[marks.fixed_limit_ms.eq(115)].iloc[0]
    fig=plt.figure(figsize=(6.5,H/72))
    def text(x,y,value,**kw):
        kw.setdefault('fontsize',8);kw.setdefault('va','top')
        return fig.text(x/W,1-y/H,value,**kw)
    text(16.38,4.6,'Three ways to act on an alarm lower both errors',fontsize=11.2,fontweight='bold')
    text(16.38,24,'Same nine championships with athlete histories, 2017-2025',color=GRAY)
    text(46.8,42,'A  The rules on both errors',fontsize=9.4,fontweight='bold')
    text(46.8,57,'Reviews per championship; filled: every review settled; open: none settled',color=GRAY)
    ax=fig.add_axes([.10,1-224/H,.88,152/H])
    ax.plot(curve.W,curve.M_pct,'o-',color=GRAY,lw=1,ms=1.5)
    for rule in STYLES:
        g=points[points.rule.eq(rule)].sort_values('all_reviews_settled',ascending=False)
        col,marker,ls=STYLES[rule]
        if rule not in ['current','ceiling_paper']:
            ax.plot(g.W,g.M_pct,color=col,ls=ls,lw=.9)
        for r in g.itertuples():
            if rule in ['current','ceiling_paper']and not r.all_reviews_settled:continue
            size=4 if r.all_reviews_settled else(8 if rule=='installation'else 6)
            ax.plot(r.W,r.M_pct,marker,ms=size,color=col,mew=.9,
              mfc=col if r.all_reviews_settled else'none',zorder=5 if r.all_reviews_settled else 6,clip_on=False)
    ax.plot(paper.W,paper.M_pct,'*',ms=7,color=INK,zorder=8)
    ax.plot(proposed94.W,proposed94.M_pct,'*',ms=7,color=INK,zorder=8)
    ax.annotate('',xy=(edge.x,edge.y_pct),xytext=(edge.arrow_from_x,edge.y_pct),
      arrowprops={'arrowstyle':'-|>','lw':.8,'color':GRAY,'shrinkA':0,'shrinkB':0},annotation_clip=False)
    text(458.64,214,f'115 ms limit: {proposed115.W:.1f} wrong flags, {proposed115.M_pct:.1f}% pass',ha='right',color=GRAY)
    text(65.5,74,'One limit for every championship,\n70 to 120 ms.',color=GRAY,linespacing=1.05)
    ax.set_xlim(0,.95);ax.set_ylim(0,100);ax.set_xticks([0,.3,.6,.9]);ax.set_yticks([0,50,100],['','50','100'])
    ax.set_xlabel('Legitimate starts flagged per championship (wrong flags)',labelpad=3)
    ax.set_ylabel('Early starts\nthat pass (%)',labelpad=3);clean(ax,'y')
    text(85,119,'Lower and further left\nis better.',color=GRAY,linespacing=1.05)
    def leader(label,xy,x,y,ha='left',col=INK,connection='arc3'):
        return ax.annotate(label,xy,xytext=(x/W,1-y/H),textcoords=fig.transFigure,
          fontsize=8,va='top',ha=ha,color=col,linespacing=1.05,
          arrowprops={'arrowstyle':'-','color':col,'lw':.6,'connectionstyle':connection})
    leader('85 ms limit (15 ms guard band)\n0.03, 65%; 0 reviews',(paper.W,paper.M_pct),65.5,94,col=GRAY)
    leader(f'94 ms limit\n{proposed94.W:.2f}, {proposed94.M_pct:.0f}%',(proposed94.W,proposed94.M_pct),60,162,col=GRAY)
    r=points[points.rule.eq('current')&points.all_reviews_settled.eq(1)].iloc[0]
    leader('Current rule\n0 reviews',(r.W,r.M_pct),458.64,45,ha='right',connection='angle,angleA=-90,angleB=0,rad=0')
    r=points[points.rule.eq('installation')&points.all_reviews_settled.eq(1)].iloc[0]
    leader('Fix 3, signal test\nbefore the meet\n0.3 reviews',(r.W,r.M_pct),60,181,col=BLUE)
    r=points[points.rule.eq('ceiling_paper')&points.all_reviews_settled.eq(1)].iloc[0]
    leader('Ceiling: every\noffset known',(r.W,r.M_pct),150,151,col=GRAY)
    zoom=fig.add_axes([.46,1-171/H,.48,64/H],facecolor='white',zorder=10)
    for rule in ['day_25_10','review_25_10','alarm_test_25_10']:
        g=points[points.rule.eq(rule)].sort_values('all_reviews_settled',ascending=False)
        col,marker,ls=STYLES[rule];zoom.plot(g.W,g.M_pct,color=col,lw=.9,ls=ls)
        for r in g.itertuples():zoom.plot(r.W,r.M_pct,marker,ms=4,color=col,mew=.9,mfc=col if r.all_reviews_settled else'white',zorder=5)
    zoom.set_xlim(.325,.49);zoom.set_ylim(8.2,12.2);zoom.set_xticks([.35,.40,.45]);zoom.set_yticks([9,10,11,12])
    zoom.tick_params(axis='x',labeltop=True,labelbottom=False,top=True,bottom=False,length=0,pad=2)
    zoom.tick_params(axis='y',length=0,pad=2);zoom.grid(axis='y',color=LIGHT,lw=.5);zoom.set_axisbelow(True)
    for spine in zoom.spines.values():spine.set_visible(True)
    for rule,label,x,y,ha in [
      ('alarm_test_25_10','Fix 1, then a signal test\n0.1 reviews',215.28,75,'left'),
      ('review_25_10','Fix 1, review only\n1.1 reviews',220,118,'left'),
      ('day_25_10','Fix 1, limit moved\n0.6 reviews',430.56,176,'right')]:
        r=points[points.rule.eq(rule)&points.all_reviews_settled.eq(1)].iloc[0]
        col=STYLES[rule][0]
        zoom.annotate(label,(r.W,r.M_pct),xytext=(x/W,1-y/H),textcoords=fig.transFigure,
          ha=ha,va='top',fontsize=8,color=col,linespacing=1.05,
          arrowprops={'arrowstyle':'-','color':col,'lw':.6},annotation_clip=False)
    draw_eugene(fig,H)
    table(points,'fig10_rule_points-v01.csv');table(guard,'fig10_guard_curve-v01.csv')
    table(pd.DataFrame([paper]),'fig10_guard_highlight-v01.csv')
    table(curve,'fig10_single_limit_curve-v01.csv');table(marks,'fig10_fixed_limit_marks-v01.csv')
    table(pd.DataFrame([edge]),'fig10_offscale_arrow-v01.csv')
    save(fig,'figure_07')

if __name__=='__main__':main()
