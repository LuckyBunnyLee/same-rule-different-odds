"""Framework: systematic search, calls both ways, and finishing times/medals."""
from figure_style import *
from matplotlib.patches import Rectangle,FancyArrowPatch

def main():
    raw=pd.read_csv(ROOT/'data/starts.csv',keep_default_na=False)
    model=js('model/model.json')
    force=csv('model/force_trace_medians_and_intervals.csv')
    marks=pd.read_csv(ROOT/'data/wind/marks.csv')
    outdoor_championships=marks[marks.comp.isin(['WCH','OG'])].groupby(['comp','year']).ngroups
    fig=plt.figure(figsize=(6.5,2.85));heading(fig,'How the analyses fit together')
    ax=fig.add_axes([0,0,1,1]);ax.set_xlim(0,468);ax.set_ylim(0,205.2);ax.axis('off')
    columns=[(15,112,'Inputs'),(137,94,'The\nmeasurement'),(241,102,'What the\noffsets move'),(353,100,'Five fixes tested')]
    for x,w,title in columns:ax.text(x,184,title,fontsize=9.4,fontweight='bold',va='top',linespacing=1.05)
    for x,y,w,h in [(15,22,112,131),(137,93,94,60),(241,22,102,131),(353,22,100,131)]:
        ax.add_patch(Rectangle((x,y),w,h,facecolor='white',edgecolor=GRAY,lw=.6))
    def text(x,y,value,bold=False):ax.text(x,y,value,fontsize=8,va='baseline',fontweight='bold'if bold else'normal')
    for y,value,bold in [(146,'Official results',True),(137,f"{model['n']:,} legal starts",False),(128,f"{raw.ruling.eq('FS').sum()} false starts",False),
                         (119,f"{raw.championship.nunique()} championships",False),(110,'1999\u20132025',False),
                         (98,'Start records',True),(89,'Force traces, hold times',False),(80,f"{len(force)} championships",False),
                         (68,'Finishing times and wind',False),(59,f"{outdoor_championships} championships",False),
                         (47,'Published studies',True),(38,'(systematic search)',False)]:text(20,y,value,bold)
    for y,value,bold in [(146,'Championship',True),(137,'offsets (Eq. 1)',True),
                         (119,'Checked by the same',False),(110,'athletes at two',False),(101,'championships',False)]:text(142,y,value,bold)
    for y,value in [(146,'Human limit (Eq. 2)'),(128,'Odds under one rule'),(119,'(Eq. 3)'),
                    (101,'Published comparisons'),(83,'Calls, in both directions'),
                    (65,'Finishing times'),(56,'and medals (Eq. 9)'),
                    (38,'Where the shift arises:'),(29,'Start lines and lanes')]:text(246,y,value)
    # Five two-line entries: 27 pt between starts, 9 pt within each entry.
    entries=[('1  Day-one rule,','replayed (Eq. 5)'),
             ('2  Guard band','(Eq. 4)'),
             ('3  Signal test','at the blocks'),
             ('4  Wind-adjusted','qualifying (Eq. 6 to 8)'),
             ('5  Check for','researchers')]
    for i,lines in enumerate(entries):
        first=146-27*i
        for j,value in enumerate(lines):text(358,first-9*j,value)
    def arrow(points,color=BLUE):
        for a,b in zip(points[:-2],points[1:-1]):ax.plot([a[0],b[0]],[a[1],b[1]],color=color,lw=.7)
        ax.add_patch(FancyArrowPatch(points[-2],points[-1],arrowstyle='->',mutation_scale=5,lw=.7,color=color,shrinkA=0,shrinkB=0))
    arrow([(127,133),(137,133)]);arrow([(231,133),(241,133)]);arrow([(343,133),(353,133)])
    arrow([(127,90),(132,90),(235,90),(235,34),(241,34)],GRAY)
    arrow([(127,63),(132,63),(132,15),(348,15),(348,69),(353,69)],GRAY)
    save(fig,'figure_framework')
if __name__=='__main__':main()
