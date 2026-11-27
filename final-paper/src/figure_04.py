from figure_style import *
from matplotlib.lines import Line2D

def main():
    base = 'impact/'
    records = csv(base + 'tables/false_start_records.csv')
    moved = csv(base + 'tables/translated_cases.csv')
    d = csv('impact/tables/predicted_recorded_counts.csv')
    d = d[(d.band == '90-99') & (d.championship.str[-4:].astype(int) >= 2010)].sort_values('expected', ascending=False)
    codes = ['WCH2011', 'WCH2013', 'WCH2015', 'WCH2017', 'WCH2019', 'OG2020', 'WCH2022', 'WCH2023', 'OG2024', 'WIC2024', 'WCH2025', 'WIC2025']
    fig = plt.figure(figsize=(6.5, 3.8))
    heading(fig, 'All four close calls came at Eugene')
    a = fig.add_axes([0.15, 0.24, 0.37, 0.57])
    b = fig.add_axes([0.77, 0.24, 0.21, 0.57])
    for i, code in enumerate(codes):
        z = records[(records.championship == code) & records.rt_ms.notna()].sort_values('rt_ms')
        shifts = np.linspace(-0.25, 0.25, len(z)) if len(z) > 1 else [0]
        for shift, r in zip(shifts, z.itertuples()):
            a.scatter(r.rt_ms, i + shift, s=13, color=ORANGE if r.record_group == '93_99' else BLUE, zorder=3)
    for shift, r in zip(np.linspace(-0.25, 0.25, 4), moved.sort_values('average_setting_ms').itertuples()):
        a.scatter(r.average_setting_ms, 12 + shift, s=14, facecolor='white', edgecolor=ORANGE, lw=0.9, zorder=3)
    a.axvline(0, color=GRAY, ls=':', lw=0.7)
    a.axvline(100, color=ORANGE, ls='--', lw=0.8)
    a.set_yticks(range(13), [label(x) for x in codes] + ['Same four at\naverage meet'])
    a.set_ylim(12.8, -0.7)
    a.set_xlim(-405, 185)
    a.set_xticks([-400, -200, 0, 100])
    a.set_xlabel('Recorded reaction (ms)')
    clean(a)
    panel(a, 'A', 'Every recorded call', pad=8)
    a.text(0.99, 1.015, '100 ms rule', transform=a.transAxes, ha='right', fontsize=8, color=ORANGE)
    a.annotate('111–117 ms', (114, 12), xytext=(-350, 12), va='center', fontsize=8, color=ORANGE, arrowprops={'arrowstyle': '-', 'color': ORANGE, 'lw': 0.6})
    b.hlines(range(12), d.poisson_low, d.poisson_high, color='#B8C3CA', lw=1.2)
    b.scatter(d.expected, range(12), s=13, color=BLUE, zorder=3)
    b.scatter(d.recorded, range(12), s=19, marker='x', color=ORANGE, lw=1, zorder=4)
    b.set_yticks(range(12), [label(x) for x in d.championship])
    b.set_ylim(11.7, -0.7)
    b.set_xlim(-0.2, 10.5)
    b.set_xticks([0, 5, 10])
    b.set_xlabel('Near-limit readings')
    clean(b)
    panel(b, 'B', 'Model and record', pad=8)
    fig.text(0.55, 0.91, '12 championships since 2010', fontsize=8, color=GRAY)
    fig.text(0.15, 0.13, 'Eugene: 5.1 expected, 4 recorded', fontsize=8)
    fig.text(0.15, 0.087, 'Other eleven: 1.8 expected, 0 recorded', fontsize=8)
    fig.legend(handles=[Line2D([], [], marker='o', ls='', color=BLUE, ms=3, label='Expected'), Line2D([], [], marker='x', ls='', color=ORANGE, ms=4, label='Recorded')], loc='lower right', bbox_to_anchor=(0.99, 0.075), ncol=2, frameon=False, fontsize=8, columnspacing=0.5, handletextpad=0.2, handlelength=0.8, borderpad=0)
    save(fig, 'figure_04')
if __name__ == '__main__':
    main()
