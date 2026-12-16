"""User-approved independent speed, elevation, orientation and zero-spin rules.

Public body/world axes are both right-handed: x forward, y left, z up.
Quaternion order is w,x,y,z, mapping public body vectors to world vectors.
Internal ASB/NED conversion is isolated here and uses no Euler angles.
"""
import math
from decimal import Decimal, InvalidOperation
import numpy as np
from scipy.spatial.transform import Rotation


MAX_SPEED_M_S = 40


class ExactJSONFloat(float):
    """A JSON number with its original decimal value for boundary checks."""
    def __new__(cls, text):
        if not isinstance(text, str) or len(text) > 96:
            raise ValueError('JSON numeric token budget')
        try:
            exact = Decimal(text)
            value = float(text)
        except (ValueError, InvalidOperation, OverflowError) as exc:
            raise ValueError('finite numeric launch value required') from exc
        if not exact.is_finite() or not math.isfinite(value):
            raise ValueError('finite numeric launch value required')
        obj = super().__new__(cls, value)
        obj.exact_decimal = exact
        return obj

    def __reduce__(self):
        return type(self), (str(self.exact_decimal),)


def parse_launch_json_float(text):
    """Use as json.loads(parse_float=...) to retain exact speed literals."""
    return ExactJSONFloat(text)


def validate_speed(value):
    speed = number(value)
    exact = value.exact_decimal if isinstance(value, ExactJSONFloat) else speed
    if not 0 < exact <= MAX_SPEED_M_S or not 0 < speed <= MAX_SPEED_M_S:
        raise ValueError(f'speed must satisfy 0 < v <= {MAX_SPEED_M_S} m/s')
    return speed


def parse_speed_argument(text):
    """Argparse numeric speed parser with exact decimal boundary validation."""
    value = parse_launch_json_float(text)
    validate_speed(value)
    return value


def number(x):
    if isinstance(x,bool) or not isinstance(x,(int,float)):
        raise ValueError('finite numeric launch value required')
    try:
        value = float(x)
    except (OverflowError, ValueError) as exc:
        raise ValueError('finite numeric launch value required') from exc
    if not math.isfinite(value):
        raise ValueError('finite numeric launch value required')
    return value


def body_orientation(heading_deg=0.,nose_up_deg=0.,roll_deg=0.):
    """Creator control helper only; submissions use the complete quaternion."""
    rot=Rotation.from_euler('ZYX',np.radians([heading_deg,-nose_up_deg,roll_deg]))
    x,y,z,w=rot.as_quat()
    return [float(w),float(x),float(y),float(z)]


def validate_launch(data):
    required={'speed_m_s','elevation_deg','attitude_quaternion_wxyz'}
    allowed=required|{'angular_velocity_body_rad_s'}
    if not isinstance(data,dict) or not required<=set(data) or set(data)-allowed:
        raise ValueError('launch fields do not match the approved contract')
    speed=validate_speed(data['speed_m_s']);elevation=number(data['elevation_deg'])
    if not -90<=elevation<=90:raise ValueError('velocity elevation must lie in [-90,90] deg')
    q=data['attitude_quaternion_wxyz']
    if not isinstance(q,list) or len(q)!=4:raise ValueError('orientation must be a wxyz quaternion')
    q=np.array([number(v) for v in q]);norm=float(np.linalg.norm(q))
    if not math.isfinite(norm) or abs(norm-1)>1e-8:
        raise ValueError('orientation quaternion must have unit norm')
    q=q/norm  # only roundoff-sized renormalization after the unit-norm check
    spin=data.get('angular_velocity_body_rad_s',[0.,0.,0.])
    if not isinstance(spin,list) or len(spin)!=3 or any(number(v)!=0 for v in spin):
        raise ValueError('initial angular velocity is fixed at zero')
    angle=math.radians(elevation)
    horizontal=0. if abs(elevation)==90 else speed*math.cos(angle)
    vertical=speed*math.sin(angle)
    velocity_world=np.array([horizontal,0.,vertical])
    public_body_to_world=Rotation.from_quat([q[1],q[2],q[3],q[0]])
    flip=np.diag([1.,-1.,-1.])
    # ASB body: forward/right/down; internal world: North/East/Down.
    asb_body_to_ned=Rotation.from_matrix(flip@public_body_to_world.as_matrix()@flip)
    velocity_ned=flip@velocity_world
    velocity_body=asb_body_to_ned.inv().apply(velocity_ned)
    initial_alpha=math.degrees(math.atan2(velocity_body[2],velocity_body[0]))
    return {'speed_m_s':speed,'elevation_deg':elevation,
        'attitude_quaternion_wxyz':q.tolist(),'angular_velocity_body_rad_s':[0.,0.,0.],
        'velocity_world_m_s':velocity_world.tolist(),'velocity_ned_m_s':velocity_ned.tolist(),
        'velocity_asb_body_m_s':velocity_body.tolist(),
        'asb_body_to_ned_quaternion_xyzw':asb_body_to_ned.as_quat().tolist(),
        'initial_attack_angle_asb_deg':initial_alpha}
