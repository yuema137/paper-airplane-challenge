"""Conservative aperture passage for piecewise-linear world-space triangles.

Coordinates use metres, x forward, y left, z up. A pass requires all material
to move from the negative side to the positive side of the ring plane, with
every plane intersection strictly inside its open inner disk. This tests the
provided linear interpolation, not the underlying ODE or real flight.
"""
from fractions import Fraction
from itertools import combinations
import math
import numpy as np


def _f(value):
    return Fraction.from_float(float(value))


def _position(a, b, u):
    return tuple(tuple(x + u * (y - x) for x, y in zip(p, q)) for p, q in zip(a, b))


def _section(points, plane):
    """All pair-plane intersections enclose the convex hull cross-section."""
    out = [p for p in points if p[0] == plane]
    for a, b in combinations(points, 2):
        if (a[0] < plane < b[0]) or (b[0] < plane < a[0]):
            u = (plane - a[0]) / (b[0] - a[0])
            out.append(tuple(x + u * (y - x) for x, y in zip(a, b)))
    return out


def _radius_squared(point, center):
    return (point[1] - center[0]) ** 2 + (point[2] - center[1]) ** 2


def _float_bracket(value):
    x = float(value)
    if _f(x) == value:
        return [x, x]
    return [float(np.nextafter(x, -np.inf)), float(np.nextafter(x, np.inf))]


def check_ring_passage(times_s, triangles_world_m, *, plane_x_m=5.0,
                       center_yz_m=(0.0, 1.5), inner_radius_m=0.5,
                       time_tolerance_s=1e-6, max_nodes=20000):
    """Return passed, blocked, or unresolved for a complete material passage.

    ``triangles_world_m`` has shape (frames, triangles, 3 vertices, 3 xyz).
    Vertex identities must be consistent between frames. The checker stops at
    the first complete passage, so a later return does not erase a success.
    Failure to resolve a possible rim contact at the requested time resolution
    returns unresolved. A circle boundary touch is blocked. Plane intersections
    outside the aperture are also blocked, even if no finite physical hoop rim
    was specified there. No finite-thickness hoop or paper is inferred.
    """
    times = np.asarray(times_s, dtype=float)
    triangles = np.asarray(triangles_world_m, dtype=float)
    if times.ndim != 1 or len(times) < 2 or not np.isfinite(times).all() or not np.all(np.diff(times) > 0):
        raise ValueError('times must be a finite strictly increasing array with at least two frames')
    if triangles.ndim != 4 or triangles.shape != (len(times), triangles.shape[1], 3, 3) or not triangles.shape[1] or not np.isfinite(triangles).all():
        raise ValueError('triangle coordinates must have shape (frames, nonempty triangles, 3, 3) and be finite')
    center = np.asarray(center_yz_m, dtype=float)
    if center.shape != (2,) or not np.isfinite(center).all() or not math.isfinite(plane_x_m) or not math.isfinite(inner_radius_m) or inner_radius_m <= 0:
        raise ValueError('finite ring plane, center and positive inner radius required')
    if not math.isfinite(time_tolerance_s) or time_tolerance_s <= 0 or type(max_nodes) is not int or max_nodes <= 0:
        raise ValueError('positive time tolerance and integer node budget required')
    plane = _f(plane_x_m); center_f = tuple(map(_f, center)); radius2 = _f(inner_radius_m) ** 2
    report = dict(status='unresolved', scope='provided piecewise-linear material triangles; no ODE or physical error enclosure',
                  plane_x_m=float(plane_x_m), center_yz_m=center.tolist(), inner_radius_m=float(inner_radius_m),
                  time_tolerance_s=float(time_tolerance_s), checked_triangle_intervals=0, subdivision_nodes=0,
                  initial_whole_aircraft_negative=bool(np.all(triangles[0, :, :, 0] < plane_x_m)))
    if not report['initial_whole_aircraft_negative']:
        return {**report, 'reason': 'initial whole aircraft is not strictly on the negative side'}

    # Solve the simultaneous affine inequalities x_vertex(u) > plane. This can
    # find a complete passage inside a frame interval whose endpoints are mixed.
    completion = None
    for frame in range(len(times) - 1):
        x0 = triangles[frame, :, :, 0].ravel(); x1 = triangles[frame + 1, :, :, 0].ravel()
        if np.any(np.maximum(x0, x1) <= plane_x_m):
            continue
        lo, hi = Fraction(0), Fraction(1)
        for a, b in zip(x0, x1):
            a, b = _f(a), _f(b)
            if b > a:
                lo = max(lo, (plane - a) / (b - a))
            elif b < a:
                hi = min(hi, (plane - a) / (b - a))
            elif a <= plane:
                hi = lo
                break
        if lo < hi and lo <= 1 and hi >= 0:
            completion = frame, max(Fraction(0), lo)
            break
    if completion is None:
        return {**report, 'reason': 'provided trajectory never places the whole aircraft strictly on the positive side'}
    final_frame, final_u = completion
    completion_time = _f(times[final_frame]) + final_u * (_f(times[final_frame + 1]) - _f(times[final_frame]))
    report['complete_passage_time_bracket_s'] = _float_bracket(completion_time)
    report['frames_used'] = final_frame + 2

    for frame in range(final_frame + 1):
        upper = final_u if frame == final_frame else Fraction(1)
        for number, (start, end) in enumerate(zip(triangles[frame], triangles[frame + 1])):
            # Endpoint extrema enclose every vertex throughout affine motion.
            if np.max([start[:, 0], end[:, 0]]) < plane_x_m or np.min([start[:, 0], end[:, 0]]) > plane_x_m:
                continue
            a = tuple(tuple(map(_f, p)) for p in start)
            full_b = tuple(tuple(map(_f, p)) for p in end)
            b = _position(a, full_b, upper)
            duration = _f(times[frame + 1]) - _f(times[frame])
            stack = [(a, b, Fraction(0), upper)]
            report['checked_triangle_intervals'] += 1
            while stack:
                left, right, u0, u1 = stack.pop()
                report['subdivision_nodes'] += 1
                if report['subdivision_nodes'] > max_nodes:
                    return {**report, 'reason': 'aperture subdivision work budget exhausted'}
                points = left + right
                if max(p[0] for p in points) < plane or min(p[0] for p in points) > plane:
                    continue
                # The disk is convex. If every swept-hull endpoint is inside,
                # all intermediate material points are inside as well.
                if all(_radius_squared(p, center_f) < radius2 for p in points):
                    continue
                cross_section = _section(points, plane)
                if all(_radius_squared(p, center_f) < radius2 for p in cross_section):
                    continue
                middle = tuple(tuple((x+y)/2 for x,y in zip(p,q)) for p,q in zip(left,right))
                um = (u0+u1)/2
                # Exact sections of actual material at these instants give
                # failure witnesses. Swept-hull excess alone is inconclusive.
                instants = {u0: left, um: middle, u1: right}
                for vertex, (p, q) in enumerate(zip(left,right)):
                    if p[0] != q[0] and min(p[0],q[0]) <= plane <= max(p[0],q[0]):
                        local = (plane-p[0])/(q[0]-p[0])
                        event_u = u0 + local*(u1-u0)
                        instants[event_u] = _position(left,right,local)
                for u, shape in sorted(instants.items()):
                    for point in _section(shape,plane):
                        value = _radius_squared(point,center_f)
                        if value >= radius2:
                            when = _f(times[frame]) + duration*u
                            return {**report, 'status': 'blocked', 'reason': 'material touches the inner rim or crosses outside the aperture',
                                    'witness_kind': 'on-inner-rim' if value == radius2 else 'outside-aperture',
                                    'triangle_index': number, 'frame_interval_index': frame,
                                    'witness_time_bracket_s': _float_bracket(when), 'witness_world_m': list(map(float,point))}
                if duration*(u1-u0) <= _f(time_tolerance_s):
                    return {**report, 'reason': 'possible aperture contact unresolved at requested time resolution',
                            'triangle_index': number, 'frame_interval_index': frame,
                            'uncertain_time_bracket_s': [float(_f(times[frame])+duration*u0),float(_f(times[frame])+duration*u1)]}
                stack.append((middle,right,um,u1)); stack.append((left,middle,u0,um))
    return {**report, 'status': 'passed', 'reason': 'whole aircraft passed through the open aperture with all prior plane intersections strictly inside'}
