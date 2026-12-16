"""First return to the release sphere for saved piecewise-linear COM motion.

This detector interprets the saved positions as straight segments. It supplies
no claim about unsaved ODE curvature, aircraft thickness or hand uncertainty.
The sphere is closed. A contact occurring only at the final first-touch time
cannot earn an airborne-return event.
"""
from fractions import Fraction
import math

RADIUS_M = .30
OUTBOUND_HORIZONTAL_M = 3.


def exact(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError('Finite numeric saved state required')
    return Fraction.from_float(float(x))


def bracket(value):
    f = float(value)
    if Fraction.from_float(f) == value:
        return [f, f]
    return [math.nextafter(f, -math.inf), math.nextafter(f, math.inf)]


def first_return(trial):
    """Return one event or None, using exact rational segment/sphere tests.

    Non-tangent entry is isolated by 64 bisections on the segment parameter.
    Its time interval encloses the mathematical first entry of that segment.
    The reported time is the upper endpoint, a conservative saved-motion time.
    """
    if trial.get('distance_m') is None or trial.get('time_s') is None:
        return None
    states = trial.get('states', [])
    if len(states) < 2:
        return None
    if any(len(row) != 8 for row in states):
        raise ValueError('Expected saved [t,x,y,z,qx,qy,qz,qw] rows')
    rows = [[exact(v) for v in row] for row in states]
    if any(b[0] <= a[0] for a, b in zip(rows, rows[1:])):
        raise ValueError('Saved times must increase')
    if rows[-1][0] != exact(trial['time_s']):
        raise ValueError('Trial end must match the first-touch saved frame')
    origin = rows[0][1:4]
    r2 = exact(RADIUS_M) ** 2
    out2 = exact(OUTBOUND_HORIZONTAL_M) ** 2
    departed = False
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        p = [a[j+1] - origin[j] for j in range(3)]
        if p[0] ** 2 + p[1] ** 2 >= out2:
            departed = True
        if not departed:
            continue
        d = [b[j+1] - a[j+1] for j in range(3)]
        aa = sum(v*v for v in d)
        pp = sum(v*v for v in p)
        pd = sum(v*w for v,w in zip(p,d))
        def radius_squared(u):
            return pp + 2*pd*u + aa*u*u
        if pp <= r2:
            lower = upper = Fraction(0)
        elif aa == 0:
            continue
        else:
            closest = max(Fraction(0), min(Fraction(1), -pd/aa))
            minimum = radius_squared(closest)
            if minimum > r2:
                continue
            if minimum == r2:
                lower = upper = closest
            else:
                lower, upper = Fraction(0), closest
                for _ in range(64):
                    middle = (lower + upper)/2
                    if radius_squared(middle) <= r2:
                        upper = middle
                    else:
                        lower = middle
        tlo = a[0] + lower*(b[0]-a[0])
        thi = a[0] + upper*(b[0]-a[0])
        if tlo >= rows[-1][0]:
            return None
        # An isolated entry strictly before first touch is required. If the
        # enclosure touches final time, retain an unresolved diagnostic rather
        # than move an exactly terminal crossing into the airborne interval.
        if thi >= rows[-1][0]:
            return dict(status='unresolved', reason='return entry time not isolated before first touch')
        point = [p[j]+upper*d[j]+origin[j] for j in range(3)]
        return dict(kind='Boomerang', time_s=float(thi), value=1, unit='count', view='top',
                    time_bracket_s=[bracket(tlo)[0], bracket(thi)[1]],
                    return_point_public_m=[float(point[0]), -float(point[1]), -float(point[2])],
                    segment_index=i, protocol='linear-saved-com-sphere-return-v1')
    return None
