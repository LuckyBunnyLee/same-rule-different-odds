from figure_style import *
from matplotlib.lines import Line2D

def main():
    base = 'literature/'
    d = csv(base + 'contrasts/contrasts.csv').set_index('case_id')
    new = 'literature/'
    p = csv(new + 'placebos/design_summary.csv')
    floor = csv(new + 'noise_curve.csv')
    fig = plt.figure(figsize=(6.5, 4.8))
    heading(fig, 'The championship check changes some findings')
    a = fig.add_axes([0.17, 0.58, 0.29, 0.25])
    b = fig.add_axes([0.69, 0.58, 0.29, 0.25])
    selections = [(a, [('hold_registered', 'Hold: four meets'), ('hold_including_WIC2025', 'Hold: five meets'), ('rt_finish_M', 'Finish: men'), ('rt_finish_W', 'Finish: women')]), (b, [('sex_modern', 'Women − men'), ('round_F_vs_R1', 'Final − heat'), ('round_SF_vs_R1', 'Semifinal − heat'), ('event_200m_vs_100m', '200 m − 100 m'), ('lane_outer5to8_vs_inner1to4', 'Outer − inner'), ('event_hurdles_vs_flat', 'Hurdles − flat')])]
    for ax, items in selections:
        for i, (key, name) in enumerate(items):
            r = d.loc[key]
            for which, col, mark, shift in [('pooled', BLUE, 'o', -0.13), ('within', TEAL, 'D', 0.13)]:
                v = r[which + '_estimate']
                ax.errorbar(v, i + shift, xerr=[[v - r[which + '_lo95']], [r[which + '_hi95'] - v]], fmt=mark, color=col, ms=3, capsize=1.5, lw=0.8)
        ax.axvline(0, color=GRAY, ls='--', lw=0.6)
        ax.set_yticks(range(len(items)), [x[1] for x in items])
        ax.set_ylim(len(items) - 0.5, -0.5)
        clean(ax)
    a.set_xlim(-0.08, 0.44)
    a.set_xticks([0, 0.2, 0.4])
    a.set_xlabel('Correlation (r)')
    panel(a, 'A', 'The hold link weakens')
    b.set_xlim(-10, 11)
    b.set_xticks([-10, 0, 10])
    b.set_xlabel('Reaction gap (ms)')
    panel(b, 'B', 'Other patterns remain')
    fig.legend(handles=[Line2D([], [], marker='o', ls='', color=BLUE, label='Pooled'), Line2D([], [], marker='D', ls='', color=TEAL, label='Championship check')], loc='upper left', bbox_to_anchor=(0.17, 0.945), frameon=False, ncol=2, fontsize=8, markerscale=0.5, borderpad=0)
    fig.text(0.035, 0.445, 'C  Made-up labels produce findings; more meets lower the noise', fontsize=9.4, fontweight='bold')
    left = fig.add_axes([0.17, 0.16, 0.29, 0.22])
    right = fig.add_axes([0.69, 0.16, 0.29, 0.22])
    left.barh(range(6), 100 * p.share_p_welch_lt_05, color=BLUE, height=0.5)
    for i, r in enumerate(p.itertuples()):
        left.text(100 * r.share_p_welch_lt_05 + 1, i, f'{100 * r.share_p_welch_lt_05:.0f}%', va='center', fontsize=8)
    left.set_yticks(range(6), [x.replace('v', ' vs ') for x in p.design])
    left.set_ylim(5.5, -0.5)
    left.set_xlim(0, 100)
    left.set_xticks([0, 50, 100], ['0%', '50%', '100%'])
    left.set_xlabel('Tests with p < .05')
    left.set_ylabel('Made-up groups')
    clean(left)
    right.fill_between(floor.balanced_equivalent_n_per_group, floor.F95_sd_ci_low_ms, floor.F95_sd_ci_high_ms, color=ORANGE, alpha=0.15)
    right.plot(floor.balanced_equivalent_n_per_group, floor.F95_ms, color=ORANGE, lw=1.2)
    for k, offset in [(1, (4, 3)), (9, (-28, 5))]:
        r = floor.iloc[(floor.balanced_equivalent_n_per_group - k).abs().argmin()]
        right.plot(k, r.F95_ms, 'o', color=ORANGE, ms=3)
        right.annotate(f'{r.F95_ms:.0f} ms', (k, r.F95_ms), xytext=offset, textcoords='offset points', fontsize=8, color=ORANGE)
    right.set_xlim(0.7, 10)
    right.set_ylim(0, 40)
    right.set_xticks([1, 4, 9])
    right.set_yticks([0, 20, 40])
    right.set_xlabel('Meets per group')
    right.set_ylabel('95% noise half-width (ms)')
    clean(right, 'both')
    save(fig, 'figure_03')
if __name__ == '__main__':
    main()
