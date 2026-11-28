"""Compact layout applied to this run's original plot artists and data."""
import numpy as np
TARGETS={1: 395, 2: 180, 3: 200, 4: 285, 5: 235, 6: 270, 7: 305, 8: 335, 9: 335, 10: 370}
ORIGINAL_SCRIPTS={1: 'fig01_print_v02.py', 2: 'fig02_framework_v06.py', 3: 'fig02_print_v01.py', 4: 'fig03_print_v01.py', 5: 'fig04_print_v02.py', 6: 'fig05_print_v02.py', 7: 'fig07_times_v14.py', 8: 'fig08_attribution_release_v01.py', 9: 'fig08_wind_release_v06.py', 10: 'fig10_fixes_release_v04.py'}
NUMBERS={'figure_01': 1, 'figure_framework': 2, 'figure_02': 3, 'figure_03': 4, 'figure_04': 5, 'figure_05': 6, 'figure_times': 7, 'figure_attribution': 8, 'figure_06': 9, 'figure_07': 10}

def compact(fig,n):
    old_h=float(fig.get_size_inches()[1]*72);h=TARGETS[n]
    # Store physical text locations before changing the canvas.
    loc={id(t):(t.get_position()[0]*468,(1-t.get_position()[1])*old_h)for t in fig.texts}
    fig.set_size_inches(6.5,h/72,forward=True)
    for t in list(fig.texts):
        if t.get_text().startswith('Source:'):t.remove()
    def axes(i,top,height,x=None,w=None):
        ax=fig.axes[i];left,bottom,width,hh=ax.get_position().bounds
        ax.set_position([left if x is None else x/468,1-(top+height)/h,width if w is None else w/468,height/h])
    def move(t,y,x=None):
        old_x=loc[id(t)][0];t.set_position(((old_x if x is None else x)/468,1-y/h))
    def find(prefix):return next(t for t in fig.texts if t.get_text().startswith(prefix))
    def put(prefix,y,x=None):move(find(prefix),y,x)
    # Preserve the one-line title at its original point size and top position.
    for t in fig.texts:move(t,loc[id(t)][1])
    if n==1:
        axes(0,40,108);axes(1,34,146);axes(2,237,100);axes(3,218,146)
        put('94: Fiore',207,16.38);put('48-fold:',375)
        fig.axes[0].get_legend().set_bbox_to_anchor((0,-.30))
        fig.legends[0].set_loc('lower left');fig.legends[0].set_bbox_to_anchor((.035,1-391/h))
    elif n==2:
        axes(0,0,h)
    elif n==3:
        axes(0,34,118);axes(1,34,118)
        put('Shading:',192)
    elif n==4:
        axes(0,57,79);axes(1,57,79);axes(2,190,59);axes(3,190,59)
        put('C  Made-up',168)
        fig.axes[3].set_ylabel('95% noise\nhalf-width (ms)')
        fig.legends[0].set_bbox_to_anchor((.17,1-23/h))
    elif n==5:
        axes(0,42,148);axes(1,42,148)
        put('12 championships',18)
        put('Eugene: 5.1',218);put('Other eleven:',230)
        fig.legends[0].set_bbox_to_anchor((.99,1-231/h))
    elif n==6:
        axes(0,56,76);axes(1,56,76);axes(2,189,51);axes(3,189,51)
        put('C  Push onset',169)
        handles,names=fig.axes[1].get_legend_handles_labels()
        fig.axes[1].get_legend().remove()
        fig.legend(handles,names,frameon=False,ncol=3,loc='upper left',bbox_to_anchor=(.14,1-154/h),
          fontsize=8,borderpad=0,borderaxespad=0,handlelength=1.2,handletextpad=.3,columnspacing=.9)
    elif n==7:
        find('The clock and the reaction').remove()
        axes(0,83,68);axes(1,75,35);axes(2,150,35);axes(3,238.6,32)
        for t in list(fig.texts):
            s=t.get_text();x,y=loc[id(t)]
            if s.startswith('A  A start'):move(t,25)
            elif s.startswith('B  Same time'):move(t,25)
            elif s.startswith('20 ms:'):move(t,53)
            elif s.startswith('cm at the'):move(t,65)
            elif s=='within 5 ms':move(t,48)
            elif s in ['100 m','110 m hurdles','200 m']:move(t,183.5)
            elif s.startswith('11 of 24'):move(t,197)
            elif s in ['Printed','Start shift removed']:move(t,50)
            elif s.startswith('Women 100 m'):move(t,64)
            elif s.startswith('Men 100 m'):move(t,139)
            elif s.startswith('2021 Olympic Games'):move(t,76.6)
            elif s.startswith('2019 Worlds'):move(t,151.6)
            elif s=='2025 Worlds':move(t,97.6 if y<150 else 172.6)
            elif s.startswith('start read'):
                move(t,y-20 if y<150 else y-23)
            elif s=='0.04 s, about 40 cm':move(t,124)
            elif s.startswith('Order reverses:'):move(t,199)
            elif s.startswith('C  Three lanes'):move(t,218)
            elif s=='Winner changes'or s.endswith(' ms')and y==250:move(t,230)
            elif s.endswith('%')and y>250:move(t,y-20)
            elif s.startswith('Replays hold'):move(t,303)
        # Move layout-only figure markers, retaining marker sizes and styles.
        for a in fig.artists:
            if not hasattr(a,'get_ydata'):continue
            y=np.asarray(a.get_ydata(),dtype=float);physical=(1-y)*old_h
            new=np.where(physical>190,physical-15,physical-19)
            a.set_ydata(1-new/h)
    elif n==8:
        axes(0,77,102);axes(1,77,102);axes(2,244,62)
        put('A  The calls',25);put('B  The rules',25);put('A flag stands',42);put('C  The times',226)
        for t in fig.texts:
            if t.get_text()in ['Current rule','Fix 1, limit moved','Fix 1, review only','Fix 1, then a signal test']:
                move(t,loc[id(t)][1]-13)
        for a in fig.artists:
            if hasattr(a,'get_ydata'):a.set_ydata(1-((1-np.asarray(a.get_ydata()))*old_h-13)/h)
    elif n==9:
        find('The same rule acts').remove()
        next(t for t in fig.axes[2].texts if t.get_text()=='12-point drop').set_position((2.030,1126))
        axes(0,83,62);axes(1,232,54);axes(2,232,54)
        for t in list(fig.texts):
            s=t.get_text();x,y=loc[id(t)]
            if y>30 and y<190:move(t,y-13)
            elif s.startswith('All four events:'):move(t,179)
            elif s.startswith('C  Places')or s.startswith('D  The same'):move(t,196)
            elif y>=364:move(t,312)
        for a in fig.artists:
            if hasattr(a,'get_ydata'):a.set_ydata(1-((1-np.asarray(a.get_ydata()))*old_h-13)/h)
    elif n==10:
        find('Same nine championships').remove()
        axes(0,55,132);axes(1,90,54);axes(2,231,106)
        for prefix,y in [('A  The rules',25),('Reviews per',40),('One limit',57),('Lower and',99),('115 ms limit:',180)]:put(prefix,y)
        # Figure-coordinate annotation text positions change, data anchors do not.
        for t in fig.axes[0].texts+fig.axes[1].texts:
            s=t.get_text()
            ys={'85 ms':76,'94 ms':132,'Current rule':28,'Fix 3':153,'Ceiling:':124,
              'Fix 1, then':59,'Fix 1, review':101,'Fix 1, limit':147}
            for prefix,y in ys.items():
                if s.startswith(prefix):t.set_position(((56/468 if s.startswith('Fix 3')else t.get_position()[0]),1-y/h));break
    fig.canvas.draw();return fig

def prepare(fig,stem):
    number=NUMBERS[stem]
    fig=compact(fig,number)
    if number==7:
        note=next(t for t in fig.texts if t.get_text().startswith('20 ms:'))
        note.set_text('20 ms or less decided a medal in 20 of 31 finals')
        note.set_position((16.38/468,1-53/305))
        tag=next(t for t in fig.texts if t.get_text()=='within 5 ms')
        tag.set_position((144.2/468,1-106/305));tag.set_rotation(90)
        tag.set_ha('center');tag.set_va('center');tag.set_bbox(None)
    fig.canvas.draw()
    return fig,number
