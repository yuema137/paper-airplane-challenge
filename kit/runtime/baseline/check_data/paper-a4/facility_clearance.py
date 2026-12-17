"""Research-only sufficient facility clearance for a110um paper envelope.

The existing saved midsurface vertices interpolate linearly between samples.
Every thick point lies within55um of its corresponding midsurface point. Any
thick point on a facility plane must therefore have a midsurface point in the
+-55um plane slab. Bound ALL body vertices at both ends of every possibly
crossing interval; convexity gives a conservative bound throughout that interval.
This does not enclose the unsaved ODE or actual rigid slerp between saved frames.
"""
import math
import numpy as np
from scipy.spatial.transform import Rotation
from ring_event import check_ring_passage

VERSION='research-facility-thickness-sufficient-v1'
HALF_THICKNESS_M=55e-6
NUMERICAL_MARGIN_M=1e-9
HOOPS=((2.,1.7,.55),(3.5,1.7,.5),(5.,1.5,.45))


def _world(trial):
    if trial.get('distance_m')is None or trial.get('time_s')is None:raise ValueError('Incomplete replay')
    s=np.asarray(trial['states'],float);v=np.asarray(trial['vertices'],float);faces=np.asarray(trial['faces'])
    if s.ndim!=2 or s.shape[1]!=8 or len(s)<2 or not np.isfinite(s).all()or not np.all(np.diff(s[:,0])>0):raise ValueError('Invalid saved states')
    if abs(float(trial['time_s'])-s[-1,0])>1e-8 or not math.isfinite(float(trial['time_s'])):raise ValueError('Invalid terminal time')
    if v.ndim!=2 or v.shape[1]!=3 or len(v)<3 or not np.isfinite(v).all():raise ValueError('Invalid midsurface geometry')
    if faces.ndim!=2 or faces.shape[1]!=3 or faces.dtype.kind not in('i','u')or faces.min()<0 or faces.max()>=len(v):raise ValueError('Invalid triangle indices')
    if np.max(abs(np.linalg.norm(s[:,4:],axis=1)-1))>1e-5:raise ValueError('Invalid saved quaternion')
    pts=(np.einsum('nij,kj->nki',Rotation.from_quat(s[:,4:]).as_matrix(),v)+s[:,None,1:4])*[1,-1,-1]
    return s,pts,faces.astype(int)


def _crossing(s,pts,plane):
    h=HALF_THICKNESS_M
    if np.max(pts[0,:,0])+h>=plane:return dict(status='not-confirmed',reason='initial thick body is not strictly before the plane')
    finished=np.flatnonzero(pts[:,:,0].min(axis=1)-h>plane)
    if not len(finished):return dict(status='not-reached',reason='no saved state has the complete thick body beyond the plane')
    finish=int(finished[0]);indices=[]
    for i in range(finish):
        x=pts[i:i+2,:,0]
        if x.min()<=plane+h and x.max()>=plane-h:indices.append(i)
    if not indices:return dict(status='not-confirmed',reason='no bounded possible crossing interval')
    # Exact last trailing-envelope x-bound crossing in the final linear interval.
    x0=pts[finish-1,:,0];x1=pts[finish,:,0];need=x0<=plane+h
    fractions=(plane+h-x0[need])/(x1[need]-x0[need])
    fraction=float(np.max(fractions))if len(fractions)else 0.
    complete=float(s[finish-1,0]+max(0.,min(1.,fraction))*(s[finish,0]-s[finish-1,0]))
    return dict(status='bounded-crossing',interval_indices=indices,first_fully_after_saved_index=finish,complete_time_upper_s=complete,plane_slab_half_width_m=h)


def _hoop(s,pts,faces,plane,height,radius):
    original=check_ring_passage(s[:,0],pts[:,faces],plane_x_m=plane,center_yz_m=(0,height),inner_radius_m=radius)
    crossing=_crossing(s,pts,plane)
    result=dict(original_status=original['status'],plane_x_m=plane,center_height_m=height,radius_m=radius,half_thickness_m=HALF_THICKNESS_M,**crossing)
    if crossing['status']!='bounded-crossing':return result
    maximum=0.
    for i in crossing['interval_indices']:
        yz=pts[i:i+2,:,[1,2]].copy();yz[:,:,1]-=height
        maximum=max(maximum,float(np.linalg.norm(yz,axis=2).max()))
    margin=radius-maximum-HALF_THICKNESS_M
    result.update(maximum_endpoint_whole_midsurface_radius_m=maximum,certified_radial_margin_m=margin)
    if original['status']=='blocked':result.update(status='not-hit',reason='The midsurface itself touches or crosses outside the declared open aperture; thickness cannot turn it into a pass')
    elif original['status']!='passed':result.update(status='not-confirmed',reason='Original midsurface passage was unresolved; never relax original event')
    elif margin<=NUMERICAL_MARGIN_M:result.update(status='not-confirmed',reason='Thick-envelope clearance is not certified by the interval bound')
    else:result.update(status='passed',reason='Whole-body slab interval bound clears the opening with55um thickness margin')
    return result


def _fence(s,pts):
    crossing=_crossing(s,pts,5.)
    landing=s[-1,1:3]*[1,-1]
    landing_ok=7.<=landing[0]<=12. and abs(landing[1])<=1.
    result=dict(**crossing,landing_in_zone=bool(landing_ok),half_thickness_m=HALF_THICKNESS_M,plane_x_m=5.)
    if crossing['status']!='bounded-crossing':return dict(result,target_met=False)
    bottom=float('inf');side=float('inf')
    for i in crossing['interval_indices']:
        segment=pts[i:i+2]
        bottom=min(bottom,float(segment[:,:,2].min())-HALF_THICKNESS_M-1.)
        side=min(side,1.-float(abs(segment[:,:,1]).max())-HALF_THICKNESS_M)
    result.update(certified_top_margin_m=bottom,certified_side_margin_m=side)
    clear=bottom>NUMERICAL_MARGIN_M and side>NUMERICAL_MARGIN_M
    result['clearance_status']='passed'if clear else'not-confirmed'
    result['target_met']=bool(clear and landing_ok)
    result['status']='passed'if result['target_met']else'not-hit'if not landing_ok else'not-confirmed'
    result['reason']='Thick-envelope interval bound and COM landing zone'if result['target_met']else'Landing outside the zone'if not landing_ok else'Thick-envelope fence clearance not certified'
    return result


def assess(trial):
    names=('Single hoop','Thread three hoops','Clear the fence and land')
    try:
        s,pts,faces=_world(trial)
        one=_hoop(s,pts,faces,5.,1.5,.35);one['target_met']=one['status']=='passed'
        hoops=[_hoop(s,pts,faces,*h)for h in HOOPS]
        sequence=all(h['status']=='passed'for h in hoops)and all(a['complete_time_upper_s']<b['complete_time_upper_s']for a,b in zip(hoops,hoops[1:]))
        three_status='passed'if sequence else'not-hit'if any(h['status']=='not-hit'for h in hoops)else'not-reached'if any(h['status']=='not-reached'for h in hoops)else'not-confirmed'
        three=dict(status=three_status,target_met=bool(sequence),hoops=hoops,same_flight=True,strict_order_confirmed=bool(sequence))
        fence=_fence(s,pts)
        return dict(version=VERSION,half_thickness_m=HALF_THICKNESS_M,numerical_margin_m=NUMERICAL_MARGIN_M,goals=dict(zip(names,(one,three,fence))),scope='Sufficient110um-envelope clearance for saved linearly interpolated midsurfaces; not unsavedODE or obstacle-impact simulation.')
    except(ValueError,TypeError,KeyError,IndexError,OverflowError)as exc:
        return dict(version=VERSION,goals={name:dict(status='invalid-data',target_met=False,reason=str(exc))for name in names})


def apply_to_achievements(trial, original_result):
    """Return a copied achievement result with only the three facilities replaced.

    Call only after the existing trusted loader verified the saved run. This
    helper is not an input-authentication or flight-evaluation entry point.
    """
    import copy
    result=copy.deepcopy(original_result);assessment=assess(trial);goals=assessment['goals'];names=set(goals)
    events=[]
    for kind,goal in goals.items():
        if goal['target_met']:
            when=float(trial['time_s'])if kind=='Clear the fence and land'else goal['complete_time_upper_s']if kind=='Single hoop'else goal['hoops'][-1]['complete_time_upper_s']
            events.append(dict(kind=kind,time_s=when,value=1.,unit='count',view='side'))
    result['events']=[e for e in result['events']if e['kind']not in names]+events
    result['events'].sort(key=lambda e:e['time_s'])
    for project in result['projects']:
        kind=project['kind']
        if kind not in goals:continue
        goal=goals[kind];project['events']=[e for e in events if e['kind']==kind];project['target_met']=goal['target_met']
        project['status']='observed'if goal['target_met']else'unresolved'if goal['status']in('not-confirmed','invalid-data')else'not-reached'if goal['status']=='not-reached'else'not-observed'
    result['facility_clearance_research']=assessment
    return result
