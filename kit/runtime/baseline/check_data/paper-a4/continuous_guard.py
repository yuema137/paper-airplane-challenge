"""Portable event-driven fold rejection guard, after the existing 15-degree guard.
Deploy next to fold_guard.py in check_data/paper-a4. No repository lookup.
A no-witness result is not a validated continuous nonintersection certificate.
"""
import math,time,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE/'submission'),str(HERE),str(HERE/'fold-sequence')]
import fold_guard
import verify_submission as checker
from replay_dart import rotate,TOL
from fold_collisions import find_transverse_intersections

VERSION='fixed-hinge-critical-event-search-v0'
class Budget:
 def __init__(self,seconds=120.,pairs=100000,poses=1000000):
  self.start=time.monotonic();self.seconds=seconds;self.max_pairs=pairs;self.max_poses=poses;self.pairs=0;self.poses=0;self.events=0;self.persistent=0;self.near_tangent=0
 def tick(self,kind,amount=1):
  setattr(self,kind,getattr(self,kind)+amount)
  if self.pairs>self.max_pairs or self.poses>self.max_poses or time.monotonic()-self.start>self.seconds:raise RuntimeError('critical fold event-search resource budget exhausted')

def roots(coeff,lo,hi,budget):
 """All numerical roots of a+b*cos(theta)+c*sin(theta) on [lo,hi]."""
 a,b,c=map(float,coeff);r=math.hypot(b,c);scale=max(abs(a),r)
 if scale==0 or r<=1e-13*scale:
  if abs(a)<=1e-12*max(scale,1e-30):budget.persistent+=1
  return []
 ratio=-a/r
 if abs(abs(ratio)-1)<1e-10:budget.near_tangent+=1
 if abs(ratio)>1+1e-12:return []
 ratio=max(-1.,min(1.,ratio));phase=math.atan2(c,b);alpha=math.acos(ratio);out=[]
 for base in [phase-alpha,phase+alpha]:
  k0=math.ceil((lo-base)/(2*math.pi)-1e-13);k1=math.floor((hi-base)/(2*math.pi)+1e-13)
  for k in range(k0,k1+1):
   x=base+2*math.pi*k
   if lo<x<hi:out.append(x)
 return out

def decomposition(x,axis):
 # Rodrigues vector coefficients const + cos(theta)*cosine + sin(theta)*sine
 const=np.outer(x@axis,axis)
 return const,x-const,np.cross(axis,x)

def coefficients(moving,fixed,origin,axis):
 """Vertex-plane and edge-edge coplanarity coefficients, analytic in angle."""
 A=np.asarray(moving)-origin;B=np.asarray(fixed)-origin
 # Normal is not normalized. Scaling does not change the roots.
 def normal(x):
  cross=np.cross(x[1:-1]-x[0],x[2:]-x[0]);return cross[np.argmax(np.linalg.norm(cross,axis=1))]
 na=normal(A);nb=normal(B)
 an,ac,asn=decomposition(na[None,:],axis);ar,acr,asr=decomposition(A,axis)
 # moving vertices against the stationary polygon plane
 out=[np.column_stack(((ar-B[0])@nb,acr@nb,asr@nb))]
 # fixed vertices against the moving polygon plane
 out.append(np.column_stack((B@an[0]-na@A[0],B@ac[0],B@asn[0])))
 # det(R*u, B_j, v) - det(R*u, R*A_i, v)
 # second term = (R*(u cross A_i)) dot v
 u=np.roll(A,-1,axis=0)-A;v=np.roll(B,-1,axis=0)-B
 un,uc,us=decomposition(u,axis);w=np.cross(u,A);wn,wc,ws=decomposition(w,axis)
 bv=np.cross(B,v)
 out.append(np.column_stack(((un@bv.T-wn@v.T).ravel(),(uc@bv.T-wc@v.T).ravel(),(us@bv.T-ws@v.T).ravel())))
 return np.concatenate(out)

def arc_bounds(x,origin,axis,lo,hi):
 """Numerical broad phase: extremize every vertex coordinate on the arc."""
 base,cosine,sine=decomposition(np.asarray(x)-origin,axis);base+=origin
 vals=[base+cosine*math.cos(t)+sine*math.sin(t)for t in [lo,hi]]
 for j in range(3):
  phase=np.arctan2(sine[:,j],cosine[:,j])
  for offset in [0.,math.pi]:
   for k in range(-2,3):
    t=phase+offset+2*math.pi*k;mask=(lo<=t)&(t<=hi)
    if np.any(mask):
     v=base+cosine*np.cos(t)[:,None]+sine*np.sin(t)[:,None]
     # Retain non-extremal vertices too; this only widens the bounding box.
     vals.append(v)
 arr=np.asarray(vals);return arr.min(axis=(0,1)),arr.max(axis=(0,1))

def pair_search(moving,fixed,origin,axis,angle,budget):
 budget.tick('pairs');lo,hi=sorted([0.,math.radians(angle)])
 if hi==lo:return None
 coeff=coefficients(moving['xyz'],fixed['xyz'],origin,axis)
 events=[lo,hi]
 for row in coeff:events.extend(roots(row,lo,hi,budget))
 # Exact duplicates are removed only. Near roots are retained: merging them
 # could erase a very narrow crossing interval.
 events=sorted(set(events));budget.events+=len(events)
 for a,b in zip(events,events[1:]):
  midpoint=(a+b)/2
  if midpoint==a or midpoint==b:continue
  budget.tick('poses')
  theta=math.degrees(midpoint)
  m={**moving,'xyz':rotate(moving['xyz'],origin,axis,theta)}
  hits=find_transverse_intersections([m,fixed],limit=1,tolerance=TOL)
  if hits:
   h=hits[0]
   return dict(angle_deg=theta,critical_interval_deg=[math.degrees(a),math.degrees(b)],**h,regions=[moving['id'],fixed['id']],cells=[m['xyz'].tolist(),np.asarray(fixed['xyz']).tolist()])
 return None

def hinge(event,budget):
 op=event['operation']
 if op['kind']!='hinge_rotate':return None
 before=event['before'];moving_ids={p['id']for p in event['moving']}
 moving=[p for p in before if p['id']in moving_ids];fixed=[p for p in before if p['id']not in moving_ids]
 origin=np.asarray(op['axis_world_origin_m'],float);axis=np.asarray(op['axis_world_direction'],float);axis/=np.linalg.norm(axis)
 lo,hi=sorted([0.,math.radians(op['delta_angle_deg'])])
 for m in moving:
  low,high=arc_bounds(m['xyz'],origin,axis,lo,hi)
  for f in fixed:
   xyz=np.asarray(f['xyz'])
   if np.any(xyz.max(axis=0)<low-10*TOL)or np.any(xyz.min(axis=0)>high+10*TOL):continue
   hit=pair_search(m,f,origin,axis,op['delta_angle_deg'],budget)
   if hit:return dict(operation_id=op['id'],requested_angle_deg=op['delta_angle_deg'],**hit)
 return None

class Found(Exception):pass

def _search_verified(design,seconds=120.):
 start=time.monotonic();budget=Budget(seconds=seconds);witness=None
 def visit(event):
  nonlocal witness
  hit=hinge(event,budget)
  if hit:witness=hit;raise Found
 try:checker.replay(design['operations'],on_motion=visit)
 except Found:pass
 return dict(version=VERSION,status='transverse-crossing-witness'if witness else'no-witness-after-critical-event-search',witness=witness,continuous_collision_free_certified=False,pair_searches=budget.pairs,interval_probes=budget.poses,event_angles=budget.events,persistent_event_equations=budget.persistent,near_tangent_event_equations=budget.near_tangent,scope='Exact-arithmetic event decomposition has a completeness argument for nondegenerate convex polygons; floating root enumeration and broad-phase are not validated enclosures. No-hit remains unverified.')


def check(design):
 """Original verification + 15-degree guard + one event-driven replay.

 ValueError means an invalid original input or an actual transverse witness.
 RuntimeError means the bounded precheck was unable to finish. The caller must
 not launch flights or award a result after either outcome.
 """
 try:
  sampled=fold_guard.check(design)
  result=_search_verified(design)
 except (MemoryError,RecursionError) as exc:
  raise RuntimeError('critical fold guard resource exhaustion') from exc
 if result['witness'] is not None:
  hit=result['witness']
  error=ValueError(f"critical fold motion crosses transversely: operation {hit['operation_id']!r}, signed angle {hit['angle_deg']:.12g} deg, intersection {hit['intersection_length_m']:.12g} m")
  error.witness=hit
  raise error
 return dict(version=VERSION,status='no-witness-after-sampled-and-critical-event-search',
             sampled_guard=sampled,critical_guard=result,
             continuous_collision_free_certified=False,
             limits=dict(seconds=120.,pairs=100000,interval_probes=1000000),
             scope='rejection guard only; floating roots, persistent degeneracies, layer order, thickness and tangency are not certified')
