from pathlib import Path
from itertools import combinations
from fractions import Fraction as F
from collections import defaultdict
import os, json, argparse, sys, hashlib
ROOT = Path(__file__).resolve().parents[1]
for k in ('TEMP', 'TMP', 'TMPDIR'):
    os.environ[k] = os.environ.get('TMPDIR',str(ROOT/'tmp'))
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import numpy as np
import pandas as pd

def correction(t, w):
    return -0.0449 * w + 0.009459 * t * w - 0.0042 * w * w

def t0(t, w):
    return t + correction(t, w)

def save(df, out, name):
    df.to_csv(out / name, index=False, float_format='%.10g')

def category(w):
    return 'headwind' if w < 0 else 'tailwind' if w > 0 else 'calm'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    out = Path(ap.parse_args().out)
    marks = pd.read_csv(ROOT / 'data/wind/marks.csv', keep_default_na=False)
    meta = pd.read_csv(ROOT / 'data/wind/race_metadata.csv', keep_default_na=False)
    d = marks.merge(meta[['race_id', 'wind', 'pdf_wind']], on='race_id', suffixes=('_mark', '_race'), validate='many_to_one')
    for col in ['wind_mark', 'wind_race', 'pdf_wind']:
        d[col] = pd.to_numeric(d[col], errors='coerce')
    d['wind'] = d.wind_mark.combine_first(d.wind_race).combine_first(d.pdf_wind)
    assert ((d[['wind_mark', 'wind_race', 'pdf_wind']].max(axis=1) - d[['wind_mark', 'wind_race', 'pdf_wind']].min(axis=1)).fillna(0) < 1e-08).all()
    d['time_s'] = pd.to_numeric(d.result, errors='coerce')
    d = d[(d.event == '100m') & (d.status == 'OK') & d.time_s.notna() & d.wind.notna()].copy()
    assert not d[['race_id', 'lane']].duplicated().any()
    assert d.groupby('race_id').wind.nunique().max() == 1
    d['zero_wind_time_s'] = t0(d.time_s, d.wind)
    d['wind_type'] = d.wind.map(category)
    save(d, out, '100m-marks-b.csv')
    cohort_rows = []
    heat_pairs = []
    seats = []
    changes = []
    alternative_margins = []
    for key, g in d.groupby(['comp', 'year', 'sex', 'round']):
        k = int((g.qual == 'q').sum())
        if not k:
            continue
        context = dict(zip(['comp', 'year', 'sex', 'round'], key))
        context['cohort_id'] = '-'.join(map(str, key))
        heats = g.groupby('race_id', as_index=False).agg(wind=('wind', 'first'), heat=('heat', 'first'))
        ref = float(g.time_s.median())
        wd = []
        wt = []
        for i, j in combinations(range(len(heats)), 2):
            a = heats.iloc[i]
            b = heats.iloc[j]
            diff = abs(a.wind - b.wind)
            worth = 1000 * abs(correction(ref, a.wind) - correction(ref, b.wind))
            wd.append(diff)
            wt.append(worth)
            heat_pairs.append(context | {'race_a': a.race_id, 'heat_a': a.heat, 'wind_a': a.wind, 'race_b': b.race_id, 'heat_b': b.heat, 'wind_b': b.wind, 'absolute_wind_difference_mps': diff, 'reference_time_s': ref, 'time_equivalent_ms': worth})
        candidates = g[g.qual != 'Q'].copy()
        raw = candidates.sort_values(['time_s', 'mark_id'])
        new = candidates.sort_values(['zero_wind_time_s', 'mark_id'])
        old_ids = set(candidates[candidates.qual == 'q'].mark_id)
        raw_ids = set(raw.head(k).mark_id)
        new_ids = set(new.head(k).mark_id)
        raw_tie = len(raw) > k and abs(raw.iloc[k - 1].time_s - raw.iloc[k].time_s) < 1e-09
        new_tie = len(new) > k and abs(new.iloc[k - 1].zero_wind_time_s - new.iloc[k].zero_wind_time_s) < 1e-09
        verified = raw_ids == old_ids and (not raw_tie) and (not new_tie)
        clipped = candidates.assign(clipped_time=t0(candidates.time_s, candidates.wind.clip(-2, 2))).sort_values(['clipped_time', 'mark_id'])
        row = context | {'heats': len(heats), 'finishers': len(g), 'q_slots': k, 'automatic_Q_slots': int((g.qual == 'Q').sum()), 'verified_replay': verified, 'raw_boundary_tie': raw_tie, 'normalized_boundary_tie': new_tie, 'raw_reconstructs_q': raw_ids == old_ids, 'reference_time_s': ref, 'minimum_heat_wind_mps': heats.wind.min(), 'maximum_heat_wind_mps': heats.wind.max(), 'median_pairwise_wind_difference_mps': float(np.median(wd)) if wd else 0, 'largest_wind_difference_mps': max(wd, default=0), 'median_time_equivalent_ms': float(np.median(wt)) if wt else 0, 'largest_time_equivalent_ms': max(wt, default=0), 'new_q_places': len(new_ids - old_ids) if verified else 0, 'clipped_wind_same_selection': set(clipped.head(k).mark_id) == new_ids}
        if verified:
            nonq = candidates[~candidates.mark_id.isin(old_ids)].sort_values(['time_s', 'mark_id'])
            for _, winner in candidates[candidates.mark_id.isin(old_ids)].iterrows():
                different = nonq[nonq.race_id != winner.race_id]
                assert len(different)
                opponent = different.iloc[0]
                margin = 1000 * (opponent.time_s - winner.time_s)
                signed_worth = 1000 * (correction(winner.time_s, winner.wind) - correction(winner.time_s, opponent.wind))
                worth = abs(signed_worth)
                exposed = margin < worth - 1e-07
                actual_new_margin = 1000 * (opponent.zero_wind_time_s - winner.zero_wind_time_s)
                seats.append(context | {'qualifier_mark_id': winner.mark_id, 'qualifier_race': winner.race_id, 'qualifier_heat': winner.heat, 'qualifier_time_s': winner.time_s, 'qualifier_wind_mps': winner.wind, 'nearest_other_heat_nonq_mark_id': opponent.mark_id, 'nonq_heat': opponent.heat, 'nonq_time_s': opponent.time_s, 'nonq_wind_mps': opponent.wind, 'raw_margin_ms': margin, 'heat_wind_difference_mps': abs(winner.wind - opponent.wind), 'wind_difference_worth_ms': worth, 'signed_qualifier_wind_help_ms': signed_worth, 'margin_smaller_than_wind_worth': exposed, 'qualifier_had_more_help': signed_worth > 0, 'direct_pair_reverses': actual_new_margin < 0, 'qualifier_loses_under_full_replay': winner.mark_id not in new_ids})
                overall = nonq.iloc[0]
                overallworth = 1000 * abs(correction(winner.time_s, winner.wind) - correction(winner.time_s, overall.wind))
                anyexposed = any((1000 * (x.time_s - winner.time_s) < 1000 * abs(correction(winner.time_s, winner.wind) - correction(winner.time_s, x.wind)) - 1e-07 for _, x in different.iterrows()))
                alternative_margins.append(context | {'qualifier_mark_id': winner.mark_id, 'overall_fastest_nonq_mark_id': overall.mark_id, 'overall_cutoff_margin_ms': 1000 * (overall.time_s - winner.time_s), 'overall_heat_wind_worth_ms': overallworth, 'overall_cutoff_exposed': 1000 * (overall.time_s - winner.time_s) < overallworth - 1e-07, 'any_other_heat_nonq_exposed': anyexposed})
            for direction, ids in [('gains_q', new_ids - old_ids), ('loses_q', old_ids - new_ids)]:
                for _, r in g[g.mark_id.isin(ids)].iterrows():
                    changes.append(context | r.to_dict() | {'change': direction})
        cohort_rows.append(row)
    cohorts = pd.DataFrame(cohort_rows)
    seat = pd.DataFrame(seats)
    change = pd.DataFrame(changes)
    alts = pd.DataFrame(alternative_margins)
    exposed = seat.groupby('cohort_id').agg(wind_exposed_q_places=('margin_smaller_than_wind_worth', 'sum'), measured_q_places=('qualifier_mark_id', 'size')).reset_index()
    exposed['wind_exposure_share'] = exposed.wind_exposed_q_places / exposed.measured_q_places
    cohorts = cohorts.merge(exposed, on='cohort_id', how='left', validate='one_to_one')
    save(cohorts, out, 'round-wind-scale-b.csv')
    save(pd.DataFrame(heat_pairs), out, 'heat-pair-wind-scale-b.csv')
    save(seat, out, 'q-place-margins-b.csv')
    save(change, out, 'qualification-changes-b.csv')
    save(alts, out, 'margin-sensitivities-b.csv')
    pairs = []
    for cid, g in change.groupby('cohort_id'):
        incoming = g[g.change == 'gains_q']
        outgoing = g[g.change == 'loses_q']
        assert len(incoming) == len(outgoing) == 1
        a = incoming.iloc[0]
        b = outgoing.iloc[0]
        pairs.append({c: a[c] for c in ['comp', 'year', 'sex', 'round', 'cohort_id']} | {'incoming_mark_id': a.mark_id, 'incoming_time_s': a.time_s, 'incoming_wind_mps': a.wind, 'incoming_wind_type': a.wind_type, 'incoming_normalized_s': a.zero_wind_time_s, 'outgoing_mark_id': b.mark_id, 'outgoing_time_s': b.time_s, 'outgoing_wind_mps': b.wind, 'outgoing_wind_type': b.wind_type, 'outgoing_normalized_s': b.zero_wind_time_s, 'incoming_has_less_wind_help': a.wind < b.wind, 'incoming_advantage_after_adjustment_ms': 1000 * (b.zero_wind_time_s - a.zero_wind_time_s)})
    pairs = pd.DataFrame(pairs)
    save(pairs, out, 'changed-place-pairs-b.csv')
    save(pairs[pairs['round'] == 'SF'], out, 'five-final-places-b.csv')
    wind = []
    for label, g in [('all_verified_candidates', d.merge(cohorts[cohorts.verified_replay][['comp', 'year', 'sex', 'round']], on=['comp', 'year', 'sex', 'round'])), ('gains_q', change[change.change == 'gains_q']), ('loses_q', change[change.change == 'loses_q'])]:
        if label == 'all_verified_candidates':
            g = g[g.qual != 'Q']
        for kind in ['headwind', 'calm', 'tailwind']:
            x = g[g.wind_type == kind]
            wind.append({'population': label, 'wind_type': kind, 'marks': len(x), 'mean_wind_mps': x.wind.mean() if len(x) else None, 'mean_time_adjustment_ms': 1000 * (x.zero_wind_time_s - x.time_s).mean() if len(x) else None})
    save(pd.DataFrame(wind), out, 'gains-by-wind-b.csv')
    membership = []
    for _, c in cohorts[cohorts.verified_replay].iterrows():
        g = d[(d.comp == c.comp) & (d.year == c.year) & (d.sex == c.sex) & (d['round'] == c['round']) & (d.qual != 'Q')].copy()
        newset = set(g.nsmallest(int(c.q_slots), 'zero_wind_time_s').mark_id)
        g['old_selected'] = g.qual == 'q'
        g['new_selected'] = g.mark_id.isin(newset)
        membership.append(g)
    memberships = pd.concat(membership)
    rates = memberships.groupby('wind_type', as_index=False).agg(candidates=('mark_id', 'size'), raw_q_places=('old_selected', 'sum'), adjusted_q_places=('new_selected', 'sum'))
    rates['raw_selection_share'] = rates.raw_q_places / rates.candidates
    rates['adjusted_selection_share'] = rates.adjusted_q_places / rates.candidates
    save(rates, out, 'selection-by-wind-b.csv')
    verified = cohorts[cohorts.verified_replay]
    sf = seat[seat['round'] == 'SF']
    finalcoh = verified[verified['round'] == 'SF']

    def metric(g):
        return {'q_places': len(g), 'wind_exposed_places': int(g.margin_smaller_than_wind_worth.sum()), 'wind_exposed_share': float(g.margin_smaller_than_wind_worth.mean()), 'changed_places': int(g.qualifier_loses_under_full_replay.sum()), 'changed_share': float(g.qualifier_loses_under_full_replay.mean())}
    rollup = []
    for label, g in [('all_q_places', seat), ('semifinal_q_places', sf)]:
        rollup.append({'population': label, **metric(g)})
    save(pd.DataFrame(rollup), out, 'q-place-shares-b.csv')
    pairs_table = pd.DataFrame(heat_pairs)
    vp = pairs_table[pairs_table.cohort_id.isin(verified.cohort_id)]
    reconciled = []
    for _, c in finalcoh.iterrows():
        finalrows = marks[(marks.event == '100m') & (marks.comp == c.comp) & (marks.year == c.year) & (marks.sex == c.sex) & (marks['round'] == 'F')]
        assert len(finalrows) == int(c.q_slots + c.automatic_Q_slots)
        reconciled.append({'cohort_id': c.cohort_id, 'automatic_final_places': int(c.automatic_Q_slots), 'time_qualifier_final_places': int(c.q_slots), 'observed_final_entries': len(finalrows)})
    save(pd.DataFrame(reconciled), out, 'final-field-denominators-b.csv')
    summary = {'all_q_cohorts': len(cohorts), 'verified_q_cohorts': len(verified), 'all_recorded_q_places': int(cohorts.q_slots.sum()), 'verified_q_places': len(seat), 'semifinal_q_places': len(sf), 'verified_final_fields': len(finalcoh), 'final_field_places_in_verified_semifinals': int((finalcoh.q_slots + finalcoh.automatic_Q_slots).sum()), 'final_automatic_places': int(finalcoh.automatic_Q_slots.sum()), 'all_q_exposure': metric(seat), 'final_q_exposure': metric(sf), 'final_field_exposure_share': float(sf.margin_smaller_than_wind_worth.sum() / (finalcoh.q_slots + finalcoh.automatic_Q_slots).sum()), 'final_field_changed_share': float(sf.qualifier_loses_under_full_replay.sum() / (finalcoh.q_slots + finalcoh.automatic_Q_slots).sum()), 'all_pairs_median_wind_difference_mps': float(pairs_table.absolute_wind_difference_mps.median()), 'all_pairs_largest_wind_difference_mps': float(pairs_table.absolute_wind_difference_mps.max()), 'verified_pairs_median_wind_difference_mps': float(vp.absolute_wind_difference_mps.median()), 'verified_pairs_largest_wind_difference_mps': float(vp.absolute_wind_difference_mps.max()), 'verified_pairs_median_worth_ms': float(vp.time_equivalent_ms.median()), 'verified_pairs_largest_worth_ms': float(vp.time_equivalent_ms.max()), 'overall_cutoff_exposed_places': int(alts.overall_cutoff_exposed.sum()), 'any_cross_heat_opponent_exposed_places': int(alts.any_other_heat_nonq_exposed.sum()), 'exposed_places_with_qualifier_more_help': int((seat.margin_smaller_than_wind_worth & seat.qualifier_had_more_help).sum()), 'exposed_places_with_qualifier_less_help': int((seat.margin_smaller_than_wind_worth & ~seat.qualifier_had_more_help).sum()), 'new_qualifiers': int((change.change == 'gains_q').sum()), 'new_finalists': int(((change.change == 'gains_q') & (change['round'] == 'SF')).sum()), 'incoming_headwind': int(((change.change == 'gains_q') & (change.wind < 0)).sum()), 'incoming_tailwind': int(((change.change == 'gains_q') & (change.wind > 0)).sum()), 'incoming_calm': int(((change.change == 'gains_q') & (change.wind == 0)).sum()), 'all_incoming_have_less_wind_help': bool(pairs.incoming_has_less_wind_help.all()), 'clipping_preserves_selection': bool(verified.clipped_wind_same_selection.all()), 'sidecar_observations_used': 0}
    assert len(seat) == 92 and summary['new_finalists'] == 5 and (summary['new_qualifiers'] == 8)
    (out / 'summary-b.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    for r in seat.to_dict('records'):
        T = F(str(r['qualifier_time_s']))
        Wa = F(str(r['qualifier_wind_mps']))
        Wb = F(str(r['nonq_wind_mps']))
        Tn = F(str(r['nonq_time_s']))
        C = lambda W: -F('.0449') * W + F('.009459') * T * W - F('.0042') * W * W
        assert (Tn - T < abs(C(Wa) - C(Wb))) == r['margin_smaller_than_wind_worth']
    exact_changes = []
    for _, co in verified.iterrows():
        g = d[(d.comp == co.comp) & (d.year == co.year) & (d.sex == co.sex) & (d['round'] == co['round']) & (d.qual != 'Q')]

        def exact(row):
            T = F(str(row.time_s))
            W = F(str(row.wind))
            return T - F('.0449') * W + F('.009459') * T * W - F('.0042') * W * W
        rows = list(g.itertuples())
        order = sorted(rows, key=lambda r: (exact(r), r.mark_id))
        ids = {r.mark_id for r in order[:int(co.q_slots)]}
        old = {r.mark_id for r in rows if r.qual == 'q'}
        exact_changes.extend(((r.mark_id, 'gains_q') for r in rows if r.mark_id in ids - old))
        exact_changes.extend(((r.mark_id, 'loses_q') for r in rows if r.mark_id in old - ids))
    assert set(exact_changes) == set(zip(change.mark_id, change.change))
    qa = {'exact_fraction_seat_exposure_flags': 'passed', 'exact_fraction_qualification_replacements': 'passed', 'same_92_places_as_round_a': True, 'same_8_qualifier_changes_and_5_finalists': True, 'observed_final_entry_counts_reconcile': True, 'one_wind_per_heat': True, 'automatic_places_and_slot_counts_preserved': True, 'clipping_wind_to_model_range_preserves_selections': summary['clipping_preserves_selection'], 'sidecar_observations_used': 0}
    (out / 'validation-b.json').write_text(json.dumps(qa, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))
if __name__ == '__main__':
    main()
