import csv
import hashlib
import json
import os
import sys
from collections import defaultdict
SCRIPT_DIR = os.path.join(os.environ['REPRO_OUTPUT_DIR'], 'checks', 'wind')
os.makedirs(SCRIPT_DIR, exist_ok=True)
os.environ['TEMP'] = os.path.join(SCRIPT_DIR, 'tmp')
os.environ['TMP'] = os.path.join(SCRIPT_DIR, 'tmp')
os.environ['TMPDIR'] = os.path.join(SCRIPT_DIR, 'tmp')
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

def moinat_100m(P, w):
    return P - 0.0449 * w + 0.009459 * P * w - 0.0042 * w ** 2

def file_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

def load_marks(path):
    rows = []
    with open(path, encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows

def main():
    marks_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'wind', 'marks.csv')
    marks_path = os.path.normpath(marks_path)
    marks_hash = file_hash(marks_path)
    print(f'marks.csv sha256: {marks_hash}')
    all_marks = load_marks(marks_path)
    m100 = []
    for r in all_marks:
        if r['event'] == '100m' and r['status'] == 'OK' and (r['round'] not in ('PR', 'RP', 'F')) and (r['wind'] != ''):
            r['result_f'] = float(r['result'])
            r['wind_f'] = float(r['wind'])
            r['place_i'] = int(r['place']) if r['place'] else 999
            r['heat_i'] = int(r['heat'])
            m100.append(r)
    groups = defaultdict(list)
    for r in m100:
        key = (r['comp'], r['year'], r['sex'], r['round'])
        groups[key].append(r)
    all_changes = []
    reproduction_issues = []
    round_group_count = 0
    total_q_places = 0
    for key in sorted(groups.keys()):
        g = groups[key]
        comp, year, sex, rd = key
        rg_label = f'{comp}{year}-{sex}-{rd}'
        recorded_Q = [r for r in g if r['qual'] == 'Q']
        recorded_q = [r for r in g if r['qual'] == 'q']
        n_q = len(recorded_q)
        if n_q == 0:
            continue
        round_group_count += 1
        total_q_places += n_q
        pool = [r for r in g if r['qual'] != 'Q']
        pool_sorted_raw = sorted(pool, key=lambda x: (x['result_f'], x['heat_i'], x['place_i']))
        my_raw_q_ids = set((r['mark_id'] for r in pool_sorted_raw[:n_q]))
        recorded_q_ids = set((r['mark_id'] for r in recorded_q))
        if my_raw_q_ids != recorded_q_ids:
            reproduction_issues.append({'round_group': rg_label, 'my_q': sorted(my_raw_q_ids), 'recorded_q': sorted(recorded_q_ids), 'extra_mine': sorted(my_raw_q_ids - recorded_q_ids), 'missing_mine': sorted(recorded_q_ids - my_raw_q_ids)})
        for r in pool:
            r['adj_time'] = moinat_100m(r['result_f'], r['wind_f'])
        pool_sorted_adj = sorted(pool, key=lambda x: (x['adj_time'], x['result_f'], x['heat_i'], x['place_i']))
        my_adj_q_ids = set((r['mark_id'] for r in pool_sorted_adj[:n_q]))
        gained = my_adj_q_ids - recorded_q_ids
        lost = recorded_q_ids - my_adj_q_ids
        if gained or lost:
            pool_by_id = {r['mark_id']: r for r in pool}
            for g_id in sorted(gained):
                rg = pool_by_id[g_id]
                for l_id in sorted(lost):
                    rl = pool_by_id[l_id]
                    all_changes.append({'round_group': rg_label, 'comp': comp, 'year': year, 'sex': sex, 'round': rd, 'gained_id': g_id, 'gained_athlete': rg['athlete_id'], 'gained_raw_time': rg['result_f'], 'gained_wind': rg['wind_f'], 'gained_adj_time': rg['adj_time'], 'gained_heat': rg['heat_i'], 'lost_id': l_id, 'lost_athlete': rl['athlete_id'], 'lost_raw_time': rl['result_f'], 'lost_wind': rl['wind_f'], 'lost_adj_time': rl['adj_time'], 'lost_heat': rl['heat_i'], 'is_sf_to_f': rd == 'SF'})
                    lost = lost - {l_id}
                    break
    print(f'\nRound groups with q qualifiers (excl PR): {round_group_count}')
    print(f'Total q places: {total_q_places}')
    print(f'Reproduction issues (raw-time q != recorded q): {len(reproduction_issues)}')
    if reproduction_issues:
        for issue in reproduction_issues:
            print(f"  {issue['round_group']}: extra={issue['extra_mine']}, missing={issue['missing_mine']}")
    print(f'\nChanged qualifiers: {len(all_changes)}')
    sf_changes = [c for c in all_changes if c['is_sf_to_f']]
    print(f'Semifinal-to-final changes: {len(sf_changes)}')
    changes_path = os.path.join(SCRIPT_DIR, 'qualification_changes.csv')
    if all_changes:
        keys = ['round_group', 'comp', 'year', 'sex', 'round', 'gained_id', 'gained_athlete', 'gained_raw_time', 'gained_wind', 'gained_adj_time', 'gained_heat', 'lost_id', 'lost_athlete', 'lost_raw_time', 'lost_wind', 'lost_adj_time', 'lost_heat', 'is_sf_to_f']
        with open(changes_path, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for c in all_changes:
                w.writerow(c)
        print(f'Wrote {changes_path}')
    print(f"\n{'Round group':<22} {'Gained':>8} {'Raw':>6} {'Wind':>5} {'Adj':>7} {'H':>2}  {'Lost':>8} {'Raw':>6} {'Wind':>5} {'Adj':>7} {'H':>2}  SF?")
    print('-' * 110)
    for c in all_changes:
        print(f"{c['round_group']:<22} {c['gained_id']:>8} {c['gained_raw_time']:>6.2f} {c['gained_wind']:>+5.1f} {c['gained_adj_time']:>7.4f} {c['gained_heat']:>2}  {c['lost_id']:>8} {c['lost_raw_time']:>6.2f} {c['lost_wind']:>+5.1f} {c['lost_adj_time']:>7.4f} {c['lost_heat']:>2}  {('YES' if c['is_sf_to_f'] else '')}")
    print('\n\n=== WIND BOUNDARY RECOUNT ===')
    wind_events = ['100m', '200m', '100mH', '110mH']
    wind_marks = [r for r in all_marks if r['event'] in wind_events and r['status'] == 'OK' and (r['wind'] != '')]
    total_marks = len(wind_marks)
    near_marks = [r for r in wind_marks if abs(float(r['wind']) - 2.0) <= 0.2]
    n_near = len(near_marks)
    races_set = set((r['race_id'] for r in wind_marks))
    n_races = len(races_set)
    comps_set = set((r['comp'] + r['year'] for r in wind_marks))
    n_comps = len(comps_set)
    print(f'Wind-affected events (100m, 200m, 100mH, 110mH), OK status, with wind:')
    print(f'  Total marks: {total_marks}')
    print(f'  Races: {n_races}')
    print(f'  Championships: {n_comps} ({sorted(comps_set)})')
    print(f'  Marks with wind within 0.2 m/s of +2.0 (i.e., +1.8 to +2.2): {n_near}')
    print(f'  Claim: 39 of 4,110 in 543 races at 8 championships')
    print(f'  My count: {n_near} of {total_marks} in {n_races} races at {n_comps} championships')
    for ev in wind_events:
        ev_marks = [r for r in wind_marks if r['event'] == ev]
        ev_near = [r for r in ev_marks if abs(float(r['wind']) - 2.0) <= 0.2]
        if ev_marks:
            print(f'    {ev}: {len(ev_near)} of {len(ev_marks)} near +2.0')
    summary = {'marks_csv_sha256': marks_hash, 'round_groups_with_q_excl_PR': round_group_count, 'total_q_places_excl_PR': total_q_places, 'reproduction_issues': len(reproduction_issues), 'changed_qualifiers': len(all_changes), 'sf_to_f_changes': len(sf_changes), 'wind_boundary': {'total_marks': total_marks, 'near_marks': n_near, 'races': n_races, 'championships': n_comps}, 'equation': 'Moinat et al. (2018) Eq. 7: P_adj = P - 0.0449*w + 0.009459*P*w - 0.0042*w^2'}
    with open(os.path.join(SCRIPT_DIR, 'summary.json'), 'w') as f:
        json.dump(summary, f, indent=2)
    return summary
if __name__ == '__main__':
    main()
