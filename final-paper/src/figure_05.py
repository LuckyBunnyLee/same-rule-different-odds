from figure_style import *

def main():
    diffs = csv('lanes/start_line_comparison.csv')
    profiles = csv('lanes/lane_profiles.csv')
    pars = csv('lanes/source_parameters.csv')
    force = csv('model/force_trace_medians_and_intervals.csv')
    fig = plt.figure(figsize=(6.5, 4.4))
    heading(fig, 'Tokyo was slow on the home straight and slower outward')
    a = fig.add_axes([0.14, 0.53, 0.26, 0.29])
    b = fig.add_axes([0.6, 0.53, 0.38, 0.29])
    on = fig.add_axes([0.14, 0.15, 0.3, 0.23])
    det = fig.add_axes([0.68, 0.15, 0.3, 0.23])
    lines = ['100m_line', '110mH_line', '200m_stagger']
    for champ, col, mark, shift in [('WCH2025', ORANGE, 'o', -0.12), ('WCH2022', BLUE, 's', 0.12)]:
        z = diffs[diffs.championship == champ].set_index('line').reindex(lines)
        a.scatter(z.difference_ms, np.arange(3) + shift, s=16, color=col, marker=mark, label=label(champ))
        for i, r in enumerate(z.itertuples()):
            text = f'{r.difference_ms:+.1f}' if r.Index == '200m_stagger' else f'{r.difference_ms:+.0f}'
            a.annotate(text, (r.difference_ms, i + shift), xytext=(4 if r.difference_ms > 0 else -4, 0), textcoords='offset points', ha='left' if r.difference_ms > 0 else 'right', va='center', fontsize=8, color=col, fontweight='bold')
    a.axvline(0, color=GRAY, ls='--', lw=0.7)
    a.set_yticks(range(3), ['100 m', '110 mH', '200 m'])
    a.set_ylim(2.6, -0.6)
    a.set_xlim(-34, 45)
    a.set_xticks([-20, 0, 40])
    a.set_xlabel('Gap from other meets (ms)')
    clean(a)
    panel(a, 'A', 'The home straight\naccounts for the delay', pad=8)
    for code, col, mark in [('WCH2025', ORANGE, 'o'), ('WCH2022', BLUE, 's')]:
        z = profiles[(profiles.champ == code) & (profiles.line == '100m_line') & (profiles.metric == 'race_adjusted')]
        b.errorbar(z.lane, z['mean'], yerr=[z['mean'] - z.lo, z.hi - z['mean']], fmt=mark + '-', color=col, ms=3, capsize=1.5, lw=0.8, label=label(code))
    raw = profiles[(profiles.champ == 'WCH2025') & (profiles.line == '100m_line') & (profiles.metric == 'rt_ms')].sort_values('lane')
    source = pars[pars.model == 'source'].set_index('parameter').estimate
    lane = np.linspace(1, 9, 401)
    s = source['lateral_m']
    z = source['perpendicular_m']
    travel = 1000 * np.hypot((lane - 0.5) * 1.22 - s, z) / 343
    at = 1000 * np.hypot((raw.lane - 0.5) * 1.22 - s, z) / 343
    curve = np.average(raw['mean'], weights=raw.n) + travel - np.average(at, weights=raw.n)
    b.plot(lane, curve, '--', color=GRAY, lw=1, label='Sound-arrival fit')
    b.set_xlim(0.7, 9.3)
    b.set_ylim(120, 225)
    b.set_xticks([1, 3, 5, 7, 9])
    b.set_yticks([120, 160, 200])
    b.set_xlabel('Lane, inner to outer')
    b.set_ylabel('Reaction (ms)')
    clean(b, 'y')
    panel(b, 'B', 'Tokyo rises outward;\nEugene stays flat', pad=8)
    b.legend(frameon=False, loc='upper left', fontsize=8, borderpad=0, handlelength=1.2, labelspacing=0.15)
    fig.text(0.035, 0.435, 'C  Push onset shifts; detection stays at the same point', fontsize=9.4, fontweight='bold')
    for ax, value, lo, hi, col in [(on, 'push_onset_median_ms', 'push_onset_low_ms', 'push_onset_high_ms', BLUE), (det, 'detection_position_median_ms', 'detection_position_low_ms', 'detection_position_high_ms', TEAL)]:
        ax.errorbar(force[value], range(5), xerr=[force[value] - force[lo], force[hi] - force[value]], fmt='o', color=col, ms=3, capsize=1.5, lw=0.8)
        ax.set_yticks(range(5), [label(x) for x in force.championship])
        ax.set_ylim(4.6, -0.6)
        clean(ax)
    on.set_xlim(132, 184)
    on.set_xticks([140, 160, 180])
    on.set_xlabel('Push onset after gun (ms)')
    det.set_xlim(-6.5, -1.5)
    det.set_xticks([-6, -4, -2])
    det.set_xlabel('Detection relative to onset (ms)')
    save(fig, 'figure_05')
if __name__ == '__main__':
    main()
