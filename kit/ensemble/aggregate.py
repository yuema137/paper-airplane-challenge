"""Aggregate evaluator-owned ensemble rows without creating cross-flight feats.

A schedule binds one design, an ordered list of settings, and the same ordered
launches in each setting. Every launch has three distinct tilt samples. A row's
badge_hits contains at most one already-qualified, single-flight value per badge.
The caller must derive those values from the trusted evaluator. This module does
not accept trajectories or apply aerodynamic or badge thresholds itself.
"""
from collections import defaultdict
from collections.abc import Mapping
import math

VERSION = 'paper-ensemble-aggregate-v1'


def _name(value, label):
    if not isinstance(value, str) or not value:
        raise ValueError(label + ' must be a nonempty string')
    return value


def _number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(label + ' must be a finite number')
    return float(value)


def _names(values, label):
    if isinstance(values, (str, bytes)):
        raise ValueError(label + ' must be a collection of IDs')
    values = list(values)
    for value in values:
        _name(value, label)
    if len(set(values)) != len(values):
        raise ValueError(label + ' contains duplicate IDs')
    return tuple(sorted(values))


def _mean(values):
    values = tuple(values)
    try:
        return math.fsum(values)/len(values)
    except OverflowError:
        # Distances are nonnegative. The mean is finite even when their sum
        # exceeds binary64, so scale before adding only in this overflow case.
        return math.fsum(value/len(values) for value in values)


def _plan(schedule):
    if not isinstance(schedule, Mapping):
        raise ValueError('schedule must be an object')
    design = _name(schedule.get('design_id'), 'design_id')
    settings = schedule.get('settings')
    if not isinstance(settings, list) or not settings:
        raise ValueError('settings must be a nonempty ordered list')
    seen, planned, signature = set(), [], None
    for setting in settings:
        if not isinstance(setting, Mapping):
            raise ValueError('each setting must be an object')
        sid = _name(setting.get('id'), 'setting ID')
        if sid in seen:
            raise ValueError('duplicate setting ID')
        seen.add(sid)
        launches = setting.get('launches')
        if not isinstance(launches, list) or not launches:
            raise ValueError('each setting needs an ordered list of launches')
        launch_ids, normalized = set(), []
        for launch in launches:
            if not isinstance(launch, Mapping):
                raise ValueError('each launch must be an object')
            lid = _name(launch.get('id'), 'launch ID')
            if lid in launch_ids:
                raise ValueError('duplicate launch ID in a setting')
            launch_ids.add(lid)
            role = launch.get('role')
            if role not in ('main', 'extra'):
                raise ValueError('launch role must be main or extra')
            tilts = launch.get('tilts')
            if not isinstance(tilts, list) or len(tilts) != 3:
                raise ValueError('every launch must schedule exactly three tilts')
            tilts = tuple(_number(t, 'tilt') for t in tilts)
            if len(set(tilts)) != 3:
                raise ValueError('tilts must be distinct')
            normalized.append((lid, role, tilts))
            planned.extend((sid, lid, tilt) for tilt in tilts)
        if sum(role == 'main' for _, role, _ in normalized) != 1:
            raise ValueError('each setting must have exactly one main launch')
        current = tuple(normalized)
        if signature is None:
            signature = current
        elif current != signature:
            raise ValueError('launch IDs, roles, tilts and order must match across settings')
    return design, tuple(setting['id'] for setting in settings), signature, tuple(planned)


def aggregate(schedule, rows, *, badge_ids, pilot_ids=(), stability_ids=(),
              badge_directions=None):
    """Return main distance and independent badge witnesses for one schedule.

    Only all three main tilts in every setting can produce a score. Missing or
    unfinished extras leave that score intact and mark badge coverage provisional.
    Raw hits always retain their setting, launch, tilt, single-flight value and
    unit. A stability badge requires an entire three-tilt group for one setting
    and one launch. Its best value is selected only from winning groups. Ordinary
    badges need one completed trial. No values are added across trials or settings.

    Malformed trusted schedules/specifications raise ValueError. Missing, failed,
    duplicate, unexpected or malformed evaluator rows return explicit issues.
    Binding/accounting corruption makes the batch unscored and prevents credit.
    Pilot badges retain observations and winning groups but never receive credit.
    """
    design, setting_ids, launches, slots = _plan(schedule)
    badges = _names(badge_ids, 'badge_ids')
    pilots, stable = set(_names(pilot_ids, 'pilot_ids')), set(_names(stability_ids, 'stability_ids'))
    if not pilots <= set(badges) or not stable <= set(badges):
        raise ValueError('pilot_ids and stability_ids must be known badge IDs')
    directions = dict(badge_directions or {})
    if not set(directions) <= set(badges) or any(v not in ('min', 'max') for v in directions.values()):
        raise ValueError('badge directions must map known IDs to min or max')
    expected, records, ambiguous = set(slots), {}, set()
    issues, fatal = [], False
    for index, row in enumerate(rows):
        try:
            if not isinstance(row, Mapping):
                raise ValueError('row must be an object')
            if row.get('design_id') != design:
                raise ValueError('row design differs from schedule')
            key = (_name(row.get('setting_id'), 'row setting'),
                   _name(row.get('launch_id'), 'row launch'), _number(row.get('tilt_deg'), 'row tilt'))
            if key not in expected:
                raise ValueError('row is not a scheduled simulation')
            if key in records or key in ambiguous:
                records.pop(key, None)
                ambiguous.add(key)
                raise ValueError('duplicate simulation row')
            records[key] = row
        except (ValueError, TypeError) as exc:
            fatal = True
            issues.append(dict(code='invalid-row-binding', row_index=index, reason=str(exc)))
    completed, hits, badge_units = {}, defaultdict(list), {}
    for key in slots:
        sid, lid, tilt = key
        location = dict(setting_id=sid, launch_id=lid, tilt_deg=tilt)
        row = records.get(key)
        if row is None:
            issues.append(dict(code='missing-trial', **location))
            continue
        if row.get('status') != 'completed':
            issues.append(dict(code='trial-not-completed', status=row.get('status'), **location))
            continue
        try:
            distance = _number(row.get('distance_m'), 'distance_m')
            if distance < 0:
                raise ValueError('distance_m must be nonnegative')
            raw_hits = row.get('badge_hits', [])
            if not isinstance(raw_hits, list):
                raise ValueError('badge_hits must be a list')
            parsed, seen_badges = [], set()
            for hit in raw_hits:
                if not isinstance(hit, Mapping):
                    raise ValueError('each badge hit must be an object')
                bid = _name(hit.get('badge_id'), 'badge ID')
                if bid not in badges or bid in seen_badges:
                    raise ValueError('unknown or repeated badge hit in one trial')
                seen_badges.add(bid)
                value = _number(hit.get('value'), 'badge value')
                if value < 0:
                    raise ValueError('badge values must be nonnegative')
                unit = _name(hit.get('unit'), 'badge unit')
                if bid in badge_units and badge_units[bid] != unit:
                    raise ValueError('badge unit differs between trials')
                parsed.append((bid, dict(**location, value=value, unit=unit)))
            # Validate the whole row before retaining any of its observations.
            completed[key] = distance
            for bid, hit in parsed:
                badge_units[bid] = hit['unit']
                hits[bid].append(hit)
        except (ValueError, TypeError) as exc:
            fatal = True
            issues.append(dict(code='invalid-completed-row', reason=str(exc), **location))
    launch_groups = [(sid, lid, role, tilts) for sid in setting_ids for lid, role, tilts in launches]
    setting_results, means = [], []
    for sid in setting_ids:
        main_id, _, main_tilts = next(launch for launch in launches if launch[1] == 'main')
        main_keys = [(sid, main_id, tilt) for tilt in main_tilts]
        mean = _mean(completed[k] for k in main_keys) if all(k in completed for k in main_keys) else None
        if mean is not None:
            means.append(mean)
        count = sum(k in completed for k in slots if k[0] == sid)
        setting_results.append(dict(setting_id=sid, main_mean_m=mean,
                                    completed_simulations=count, planned_simulations=3*len(launches),
                                    complete=count == 3*len(launches)))
    main_complete = len(means) == len(setting_ids)
    all_complete = len(completed) == len(slots) and not fatal
    provisional = not all_complete
    results = {}
    for bid in badges:
        raw = hits[bid]
        lookup = {(h['setting_id'], h['launch_id'], h['tilt_deg']): h for h in raw}
        winning = []
        for sid, lid, role, tilts in launch_groups:
            keys = [(sid, lid, tilt) for tilt in tilts]
            if all(k in lookup for k in keys):
                winning.append(dict(setting_id=sid, launch_id=lid, role=role,
                                    tilts_deg=list(tilts), trials=[dict(lookup[k]) for k in keys]))
        direction = directions.get(bid, 'max')
        pick = min if direction == 'min' else max
        observed_best = dict(pick(raw, key=lambda h: h['value'])) if raw else None
        eligible = [h for g in winning for h in g['trials']] if bid in stable else raw
        best = dict(pick(eligible, key=lambda h: h['value'])) if eligible else None
        hit_settings = len({h['setting_id'] for h in raw})
        results[bid] = dict(awarded=bool(best) and bid not in pilots and not fatal,
                            pilot=bid in pilots, stability_required=bid in stable,
                            provisional=provisional, direction=direction,
                            hits=[dict(h) for h in raw], winning_groups=winning,
                            best_single_trial=best, best_observed_single_trial=observed_best,
                            hit_simulations=len(raw), total_simulations=len(slots),
                            hit_settings=hit_settings, total_settings=len(setting_ids),
                            hit_fraction_simulations=len(raw)/len(slots),
                            hit_fraction_settings=hit_settings/len(setting_ids),
                            winning_group_count=len(winning), total_launch_groups=len(launch_groups),
                            winning_settings=len({g['setting_id'] for g in winning}),
                            winning_fraction_settings=len({g['setting_id'] for g in winning})/len(setting_ids))
    score = _mean(means) if main_complete and not fatal else None
    return dict(version=VERSION, design_id=design, status='scored' if score is not None else 'unscored',
                score=score, main_complete=main_complete and not fatal,
                bonus_status='complete' if all_complete else 'provisional',
                settings=setting_results, complete_simulations=len(completed),
                planned_simulations=len(slots), complete_settings=sum(s['complete'] for s in setting_results),
                planned_settings=len(setting_ids), issues=issues, badges=results)
