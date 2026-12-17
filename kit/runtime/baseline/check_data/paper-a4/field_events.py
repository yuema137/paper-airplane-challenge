"""Fixed, replay-only landing games; never an official flight score.

Coordinates are public metres: x forward, y left, z up. Saved positions and
quaternions are NED. The target is the *COM ground projection*, not the first
paper corner. Fence clearance uses the complete saved material midsurface and
linear interpolation of its vertices between saved frames. It is a conservative
sufficient test: both endpoints of every possibly crossing interval must keep
all vertices above the fence and inside the corridor. It does not reconstruct
unrecorded rigid rotations or simulate obstacle impacts. Only completed,
evaluator-owned first-touch trials should be supplied to this module.
"""
import math
import numpy as np
from scipy.spatial.transform import Rotation

TARGET_X_M = 10.0
TARGET_RADIUS_M = 0.5
FENCE_X_M = 5.0
FENCE_HEIGHT_M = 1.0
CORRIDOR_HALF_WIDTH_M = 1.0
LANDING_X_M = (7.0, 12.0)
PROTOCOL_VERSION = 'fixed-target-and-fence-v0'


def assess(trial):
    """Return diagnostics as well as events. No new dynamics are integrated."""
    out = dict(protocol=PROTOCOL_VERSION, status='ineligible', events=[])
    try:
        if trial.get('distance_m') is None or trial.get('time_s') is None:
            return out
        s = np.asarray(trial['states'], dtype=float)
        if (s.ndim != 2 or s.shape[1] != 8 or len(s) < 2 or
                not np.isfinite(s).all() or not np.all(np.diff(s[:, 0]) > 0)):
            return out
        end = float(trial['time_s'])
        if not math.isfinite(end) or abs(s[-1, 0] - end) > 1e-5:
            return out
        norms = np.linalg.norm(s[:, 4:], axis=1)
        if np.max(abs(norms - 1)) > 1e-5:
            return out
        p = s[:, 1:4] * [1, -1, -1]
        landing = p[-1, :2]
        error = float(np.linalg.norm(landing - [TARGET_X_M, 0]))
        out.update(status='assessed', landing_com_xy_m=landing.tolist(),
                   target_error_m=error, target_hit=error <= TARGET_RADIUS_M)
        def add(kind, value=1, unit='count', view='side'):
            out['events'].append(dict(kind=kind, time_s=end, value=float(value),
                                      unit=unit, view=view))
        if out['target_hit']:
            add('Target landing', error, 'm', 'top')
        in_zone = (LANDING_X_M[0] <= landing[0] <= LANDING_X_M[1]
                   and abs(landing[1]) <= CORRIDOR_HALF_WIDTH_M)
        out.update(landing_in_fence_zone=bool(in_zone), fence_status='not-reached')
        v = np.asarray(trial['vertices'], dtype=float)
        if v.ndim != 2 or v.shape[1] != 3 or len(v) < 3 or not np.isfinite(v).all():
            out['fence_status'] = 'missing-geometry'
            return out
        pts = (np.einsum('nij,kj->nki', Rotation.from_quat(s[:, 4:]).as_matrix(), v)
               + s[:, None, 1:4]) * [1, -1, -1]
        if not np.all(pts[0, :, 0] < FENCE_X_M):
            out['fence_status'] = 'invalid-start'
            return out
        fully_after = np.flatnonzero(pts[:, :, 0].min(axis=1) > FENCE_X_M)
        if not len(fully_after):
            return out
        finish = int(fully_after[0])
        checked = []
        for i in range(finish):
            segment = pts[i:i+2]
            if segment[:, :, 0].min() <= FENCE_X_M <= segment[:, :, 0].max():
                checked.append(i)
                if (segment[:, :, 2].min() <= FENCE_HEIGHT_M or
                        np.abs(segment[:, :, 1]).max() > CORRIDOR_HALF_WIDTH_M):
                    out.update(fence_status='clearance-not-certified',
                               fence_failed_interval_s=s[i:i+2, 0].tolist())
                    return out
        if not checked:
            out['fence_status'] = 'unresolved'
            return out
        out.update(fence_status='passed', fence_complete_time_s=float(s[finish, 0]),
                   fence_checked_intervals=len(checked))
        if in_zone:
            add('Clear the fence and land')
        return out
    except (KeyError, ValueError, TypeError, IndexError, OverflowError):
        # A malformed geometry must not erase an independently valid target hit.
        out.setdefault('fence_status', 'invalid-data')
        return out


def events(trial):
    """challenge_board compatible kind/time_s/value/unit/view dictionaries."""
    return assess(trial)['events']
