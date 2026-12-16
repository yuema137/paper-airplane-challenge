"""Synthetic accounting controls. These do not claim physical flight feasibility."""
import copy
import math
import unittest
from aggregate import aggregate

TILTS = [-.5, 0., .5]


def schedule():
    launches = [dict(id='main', role='main', tilts=TILTS.copy()),
                dict(id='extra', role='extra', tilts=TILTS.copy())]
    return dict(design_id='one-aircraft', settings=[dict(id=s, launches=copy.deepcopy(launches)) for s in ['A', 'B']])


def rows():
    result = []
    for s, values in [('A', [10., 20., 30.]), ('B', [40., 50., 60.])]:
        for launch in ['main', 'extra']:
            for tilt, value in zip(TILTS, values):
                result.append(dict(design_id='one-aircraft', setting_id=s, launch_id=launch,
                                   tilt_deg=tilt, status='completed',
                                   distance_m=value if launch == 'main' else 1000., badge_hits=[]))
    return result


def find(data, setting='A', launch='main', tilt=-.5):
    return next(r for r in data if (r['setting_id'], r['launch_id'], r['tilt_deg']) == (setting, launch, tilt))


def hit(row, badge='Ring', value=1., unit='count'):
    row['badge_hits'].append(dict(badge_id=badge, value=value, unit=unit))


def evaluate(data=None, plan=None, **kwargs):
    return aggregate(schedule() if plan is None else plan, rows() if data is None else data,
                     badge_ids=['Ring', 'Roll', 'Pilot', 'Target'], pilot_ids=['Pilot'],
                     stability_ids=['Ring'], badge_directions={'Target': 'min'}, **kwargs)


class AggregateTests(unittest.TestCase):
    def test_main_mean_is_mean_of_three_tilt_setting_means(self):
        result = evaluate()
        self.assertEqual(result['status'], 'scored')
        self.assertEqual(result['score'], 35.)
        self.assertEqual([s['main_mean_m'] for s in result['settings']], [20., 50.])
        self.assertEqual(result['planned_simulations'], 12)
        self.assertEqual(result['complete_simulations'], 12)
        self.assertEqual(result['complete_settings'], 2)

    def test_extra_distances_never_replace_primary(self):
        data = rows()
        for r in data:
            if r['launch_id'] == 'extra':
                r['distance_m'] = 1e9
        self.assertEqual(evaluate(data)['score'], 35.)

    def test_missing_main_has_no_partial_setting_mean_or_total(self):
        data = rows()
        data.remove(find(data, 'B', 'main', .5))
        result = evaluate(data)
        self.assertIsNone(result['score'])
        self.assertEqual(result['status'], 'unscored')
        self.assertEqual(result['settings'][0]['main_mean_m'], 20.)
        self.assertIsNone(result['settings'][1]['main_mean_m'])
        self.assertEqual(result['complete_simulations'], 11)

    def test_failed_main_is_unscored(self):
        data = rows()
        find(data)['status'] = 'unresolved'
        self.assertIsNone(evaluate(data)['score'])

    def test_missing_optional_preserves_main_and_marks_coverage_provisional(self):
        data = rows()
        data.remove(find(data, 'B', 'extra', .5))
        hit(find(data), 'Roll', 2.)
        result = evaluate(data)
        self.assertEqual(result['score'], 35.)
        self.assertEqual(result['bonus_status'], 'provisional')
        self.assertTrue(result['badges']['Roll']['awarded'])
        self.assertTrue(result['badges']['Roll']['provisional'])
        self.assertEqual(result['badges']['Roll']['total_simulations'], 12)

    def test_failed_optional_preserves_main(self):
        data = rows()
        find(data, 'A', 'extra', 0.)['status'] = 'timeout'
        result = evaluate(data)
        self.assertEqual(result['score'], 35.)
        self.assertEqual(result['bonus_status'], 'provisional')

    def test_ordinary_badge_uses_any_one_trial(self):
        data = rows()
        hit(find(data, 'B', 'extra', .5), 'Roll', 4.)
        badge = evaluate(data)['badges']['Roll']
        self.assertTrue(badge['awarded'])
        self.assertEqual(badge['hit_simulations'], 1)
        self.assertEqual(badge['hit_settings'], 1)
        self.assertEqual(badge['hit_fraction_simulations'], 1/12)
        self.assertEqual(badge['hit_fraction_settings'], .5)
        self.assertEqual(badge['best_single_trial']['setting_id'], 'B')
        self.assertEqual(badge['best_single_trial']['launch_id'], 'extra')
        self.assertEqual(badge['best_single_trial']['tilt_deg'], .5)

    def test_values_do_not_sum_across_trials_or_settings(self):
        data = rows()
        hit(find(data), 'Roll', 5.)
        hit(find(data, 'B', 'extra', .5), 'Roll', 3.)
        badge = evaluate(data)['badges']['Roll']
        self.assertEqual(badge['best_single_trial']['value'], 5.)
        self.assertEqual([h['value'] for h in badge['hits']], [5., 3.])

    def test_stability_requires_one_complete_setting_launch_group(self):
        data = rows()
        for tilt, value in zip(TILTS, [1., 2., 3.]):
            hit(find(data, 'B', 'extra', tilt), value=value)
        badge = evaluate(data)['badges']['Ring']
        self.assertTrue(badge['awarded'])
        self.assertEqual(len(badge['winning_groups']), 1)
        group = badge['winning_groups'][0]
        self.assertEqual((group['setting_id'], group['launch_id']), ('B', 'extra'))
        self.assertEqual(group['tilts_deg'], TILTS)
        self.assertEqual(len(group['trials']), 3)
        self.assertEqual(badge['best_single_trial']['value'], 3.)

    def test_stability_cannot_pool_tilts_from_different_settings(self):
        data = rows()
        hit(find(data, 'A', 'main', -.5))
        hit(find(data, 'A', 'main', 0.))
        hit(find(data, 'B', 'main', .5))
        badge = evaluate(data)['badges']['Ring']
        self.assertFalse(badge['awarded'])
        self.assertEqual(badge['hit_simulations'], 3)
        self.assertEqual(badge['winning_groups'], [])
        self.assertIsNone(badge['best_single_trial'])

    def test_stability_cannot_pool_tilts_from_different_launches(self):
        data = rows()
        hit(find(data, 'A', 'main', -.5))
        hit(find(data, 'A', 'main', 0.))
        hit(find(data, 'A', 'extra', .5))
        self.assertFalse(evaluate(data)['badges']['Ring']['awarded'])

    def test_stability_two_hits_are_insufficient(self):
        data = rows()
        hit(find(data, 'A', 'extra', -.5))
        hit(find(data, 'A', 'extra', .5))
        self.assertFalse(evaluate(data)['badges']['Ring']['awarded'])

    def test_failed_tilt_with_forged_hit_is_not_counted(self):
        data = rows()
        for tilt in TILTS:
            hit(find(data, 'A', 'extra', tilt))
        find(data, 'A', 'extra', 0.)['status'] = 'unresolved'
        badge = evaluate(data)['badges']['Ring']
        self.assertFalse(badge['awarded'])
        self.assertEqual(badge['hit_simulations'], 2)

    def test_stability_best_is_from_winning_group(self):
        data = rows()
        for tilt in TILTS:
            hit(find(data, 'A', 'main', tilt), value=2.)
        hit(find(data, 'B', 'extra', 0.), value=99.)
        badge = evaluate(data)['badges']['Ring']
        self.assertTrue(badge['awarded'])
        self.assertEqual(badge['best_single_trial']['value'], 2.)
        self.assertEqual(badge['best_observed_single_trial']['value'], 99.)

    def test_each_winning_group_is_reported_without_merging(self):
        data = rows()
        for setting, launch in [('A', 'main'), ('B', 'extra')]:
            for tilt in TILTS:
                hit(find(data, setting, launch, tilt))
        badge = evaluate(data)['badges']['Ring']
        self.assertEqual([(g['setting_id'], g['launch_id']) for g in badge['winning_groups']], [('A', 'main'), ('B', 'extra')])
        self.assertEqual(badge['hit_simulations'], 6)
        self.assertEqual(badge['hit_settings'], 2)

    def test_pilot_never_receives_credit(self):
        data = rows()
        hit(find(data), 'Pilot', 100.)
        badge = evaluate(data)['badges']['Pilot']
        self.assertTrue(badge['hits'])
        self.assertFalse(badge['awarded'])

    def test_lower_is_better_uses_single_trial_minimum(self):
        data = rows()
        hit(find(data), 'Target', .3, 'm')
        hit(find(data, 'B', 'main', .5), 'Target', .1, 'm')
        self.assertEqual(evaluate(data)['badges']['Target']['best_single_trial']['value'], .1)

    def test_duplicate_row_cannot_inflate_denominator_or_credit(self):
        data = rows()
        hit(find(data), 'Roll', 2.)
        data.append(copy.deepcopy(data[0]))
        result = evaluate(data)
        self.assertIsNone(result['score'])
        self.assertFalse(result['badges']['Roll']['awarded'])
        self.assertEqual(result['planned_simulations'], 12)
        self.assertEqual(result['complete_simulations'], 11)

    def test_design_mix_is_unscored_and_prevents_credit(self):
        data = rows()
        hit(find(data), 'Roll', 2.)
        data[-1]['design_id'] = 'different-aircraft'
        result = evaluate(data)
        self.assertIsNone(result['score'])
        self.assertFalse(result['badges']['Roll']['awarded'])

    def test_unexpected_setting_launch_or_tilt_is_not_accepted(self):
        for field, value in [('setting_id', 'C'), ('launch_id', 'not-scheduled'), ('tilt_deg', .25)]:
            with self.subTest(field=field):
                data = rows()
                data[0][field] = value
                self.assertIsNone(evaluate(data)['score'])

    def test_nonfinite_and_boolean_numbers_are_rejected(self):
        for value in [float('nan'), float('inf'), True, -1.]:
            with self.subTest(value=value):
                data = rows()
                data[0]['distance_m'] = value
                self.assertIsNone(evaluate(data)['score'])

    def test_duplicate_or_unknown_badge_hits_are_not_counted(self):
        for names in [('Roll', 'Roll'), ('Unknown',)]:
            with self.subTest(names=names):
                data = rows()
                for name in names:
                    hit(find(data), name)
                result = evaluate(data)
                self.assertIsNone(result['score'])
                self.assertFalse(result['badges']['Roll']['awarded'])

    def test_inconsistent_units_invalidate_batch(self):
        data = rows()
        hit(find(data), 'Roll', 1., 'turns')
        hit(find(data, 'B', 'main', .5), 'Roll', 1., 'm')
        result = evaluate(data)
        self.assertIsNone(result['score'])
        self.assertFalse(result['badges']['Roll']['awarded'])

    def test_schedule_launch_order_must_match(self):
        plan = schedule()
        plan['settings'][1]['launches'].reverse()
        with self.assertRaisesRegex(ValueError, 'order'):
            evaluate(plan=plan)

    def test_schedule_roles_and_tilts_must_match(self):
        for change in ['role', 'tilt']:
            with self.subTest(change=change):
                plan = schedule()
                if change == 'role':
                    plan['settings'][1]['launches'][0]['role'] = 'extra'
                    plan['settings'][1]['launches'][1]['role'] = 'main'
                else:
                    plan['settings'][1]['launches'][0]['tilts'] = [-1., 0., 1.]
                with self.assertRaises(ValueError):
                    evaluate(plan=plan)

    def test_duplicate_schedule_ids_and_tilts_fail(self):
        for change in ['setting', 'launch', 'tilt']:
            with self.subTest(change=change):
                plan = schedule()
                if change == 'setting':
                    plan['settings'][1]['id'] = 'A'
                elif change == 'launch':
                    plan['settings'][0]['launches'][1]['id'] = 'main'
                else:
                    plan['settings'][0]['launches'][0]['tilts'] = [0., 0., .5]
                with self.assertRaises(ValueError):
                    evaluate(plan=plan)

    def test_unknown_badge_options_fail(self):
        for option in [dict(pilot_ids=['missing']), dict(stability_ids=['missing']), dict(badge_directions={'Roll': 'sum'})]:
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    aggregate(schedule(), rows(), badge_ids=['Roll'], **option)

    def test_missing_main_retains_provisional_single_witness(self):
        data = rows()
        data.remove(find(data, 'B', 'main', .5))
        hit(find(data), 'Roll', 1.)
        result = evaluate(data)
        self.assertIsNone(result['score'])
        self.assertTrue(result['badges']['Roll']['awarded'])
        self.assertTrue(result['badges']['Roll']['provisional'])

    def test_zero_value_is_valid_for_minimum_target(self):
        data = rows()
        hit(find(data), 'Target', 0., 'm')
        badge = evaluate(data)['badges']['Target']
        self.assertTrue(badge['awarded'])
        self.assertEqual(badge['best_single_trial']['value'], 0.)

    def test_complete_pilot_stability_group_still_has_no_credit(self):
        data = rows()
        for tilt in TILTS:
            hit(find(data, 'A', 'main', tilt), 'Pilot')
        result = aggregate(schedule(), data, badge_ids=['Pilot'], pilot_ids=['Pilot'], stability_ids=['Pilot'])
        badge = result['badges']['Pilot']
        self.assertEqual(badge['winning_group_count'], 1)
        self.assertFalse(badge['awarded'])

    def test_winning_settings_differ_from_settings_with_single_hits(self):
        data = rows()
        for tilt in TILTS:
            hit(find(data, 'A', 'main', tilt))
        hit(find(data, 'B', 'extra', 0.))
        badge = evaluate(data)['badges']['Ring']
        self.assertEqual(badge['hit_settings'], 2)
        self.assertEqual(badge['winning_settings'], 1)
        self.assertEqual(badge['winning_fraction_settings'], .5)

    def test_empty_rows_are_unscored_with_fixed_denominators(self):
        result = evaluate([])
        self.assertIsNone(result['score'])
        self.assertEqual(result['complete_simulations'], 0)
        self.assertEqual(result['planned_simulations'], 12)
        self.assertEqual(result['badges']['Ring']['total_simulations'], 12)
        self.assertFalse(result['badges']['Ring']['awarded'])

    def test_large_finite_distances_do_not_overflow_the_mean(self):
        data = rows()
        for row in data:
            row['distance_m'] = 1e308
        result = evaluate(data)
        self.assertTrue(math.isfinite(result['score']))
        self.assertTrue(math.isclose(result['score'], 1e308))

    def test_inputs_not_mutated_and_results_do_not_alias_input(self):
        data = rows()
        hit(find(data), 'Roll', 2.)
        plan = schedule()
        original_data, original_plan = copy.deepcopy(data), copy.deepcopy(plan)
        result = evaluate(data, plan)
        result['badges']['Roll']['hits'][0]['value'] = 99.
        self.assertEqual(data, original_data)
        self.assertEqual(plan, original_plan)

    def test_reordered_evaluator_rows_give_same_result(self):
        data = rows()
        hit(find(data), 'Roll', 2.)
        hit(find(data, 'B', 'extra', .5), 'Roll', 3.)
        self.assertEqual(evaluate(data), evaluate(list(reversed(data))))


if __name__ == '__main__':
    unittest.main(verbosity=2)
