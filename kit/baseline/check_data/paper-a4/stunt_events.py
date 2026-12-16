"""Cumulative saved-motion events for DATA states [t,x_NED,y_NED,z_NED,qx,qy,qz,qw].
Every complete, sustained turn contributes one event, including turns in the
opposite direction. Partial turns separated by a reversal are never pooled.
Inverted events encode continuous bouts: start = time_s - value. A player can
therefore accumulate a bout partially while it is still in progress.
"""
import math

VERSION='saved-stunt-events-v1'
KINDS=('Full roll','Horizontal orbit','Vertical loop','Inverted flight')
TAU=2*math.pi
REVERSAL_RAD=math.radians(5)
MIN_LOOP_ROUNDNESS=.05
MIN_HORIZONTAL_SPAN_M=.1
MIN_HORIZONTAL_AREA_VERTICAL_FRACTION=math.cos(math.radians(30))
MAX_HORIZONTAL_VERTICAL_TRAVEL_RATIO=.5
EPS=1e-10

def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def norm(a):return math.sqrt(dot(a,a))
def unit(a):
 n=norm(a)
 return[x/n for x in a]if n>1e-14 else None

def matrix(q):
 n=norm(q)
 if n<1e-12:raise ValueError('zero quaternion in saved state')
 x,y,z,w=[v/n for v in q]
 return[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
def column(m,i):return[r[i]for r in m]
def transport(v,a,b):
 c=cross(a,b);d=dot(a,b)
 if d<-.999999:return None
 c1=cross(c,v);c2=cross(c,c1)
 return unit([v[i]+c1[i]+c2[i]/(1+d)for i in range(3)])
def principal(a):return math.atan2(math.sin(a),math.cos(a))

def turns(samples):
 """Yield (start,end) for each whole turn within a directional run."""
 if len(samples)<2:return
 origin_t,origin=samples[0];direction=0;extreme=origin;extreme_t=origin_t
 previous_t,previous=samples[0]
 for t,p in samples[1:]:
  if direction==0:
   if p-origin>=REVERSAL_RAD:direction=1;extreme=p;extreme_t=t
   elif origin-p>=REVERSAL_RAD:direction=-1;extreme=p;extreme_t=t
  if direction:
   while direction*(p-origin)>=TAU-EPS:
    target=origin+direction*TAU
    fraction=(target-previous)/(p-previous)if abs(p-previous)>1e-14 else 1
    when=previous_t+max(0,min(1,fraction))*(t-previous_t)
    yield origin_t,when
    origin=target;origin_t=when
   if direction*(p-extreme)>0:extreme=p;extreme_t=t
   elif direction*(extreme-p)>=REVERSAL_RAD:
    direction=-direction;origin=extreme;origin_t=extreme_t;extreme=p;extreme_t=t
  previous_t,previous=t,p

def roll_chunks(states,matrices):
 chunks=[];chunk=[];last_forward=None;reference=None;last_angle=None;phase=0
 for s,m in zip(states,matrices):
  forward=column(m,0);span=column(m,1);nominal=unit(cross([0,0,1],forward))
  predicted=transport(reference,last_forward,forward)if reference is not None else nominal
  if predicted is None:
   if chunk:chunks.append(chunk)
   chunk=[];last_angle=None;phase=0;predicted=nominal
  # Near a vertical nose, continue the previous reference through the pole.
  # Else use a level wing reference, keeping its sign continuous. This prevents
  # ordinary pitched heading circles from accumulating spurious roll holonomy.
  if nominal is not None and math.hypot(forward[0],forward[1])>.1:
   reference=nominal
   if predicted is not None and dot(reference,predicted)<0:reference=[-x for x in reference]
  else:reference=predicted or unit(cross([1,0,0],forward))
  if reference is None:continue
  angle=math.atan2(dot(forward,cross(reference,span)),dot(reference,span))
  if last_angle is not None:phase+=principal(angle-last_angle)
  chunk.append((s[0],phase));last_angle=angle;last_forward=forward
 if chunk:chunks.append(chunk)
 return chunks

def derivatives(states):
 t=[s[0]for s in states];p=[s[1:4]for s in states];n=len(t)
 if n==2:return[[(p[1][k]-p[0][k])/(t[1]-t[0])for k in range(3)]]*2
 result=[]
 for i in range(n):
  if i==0:
   h1=t[1]-t[0];h2=t[2]-t[1];ids=[0,1,2];cs=[-(2*h1+h2)/(h1*(h1+h2)),(h1+h2)/(h1*h2),-h1/(h2*(h1+h2))]
  elif i==n-1:
   h1=t[-1]-t[-2];h2=t[-2]-t[-3];ids=[n-1,n-2,n-3];cs=[(2*h1+h2)/(h1*(h1+h2)),-(h1+h2)/(h1*h2),h1/(h2*(h1+h2))]
  else:
   h1=t[i]-t[i-1];h2=t[i+1]-t[i];ids=[i-1,i,i+1];cs=[-h2/(h1*(h1+h2)),(h2-h1)/(h1*h2),h1/(h2*(h1+h2))]
  result.append([sum(c*p[j][k]for c,j in zip(cs,ids))for k in range(3)])
 # A truly closed saved path has a periodic endpoint tangent. This lets a
 # complete polygonal circle count exactly once without a 345-degree shortcut.
 closed_xy=math.hypot(p[-1][0]-p[0][0],p[-1][1]-p[0][1])<1e-9
 closed_z=abs(p[-1][2]-p[0][2])<1e-9
 if closed_xy and dot(result[0],result[-1])>.5*norm(result[0])*norm(result[-1]):
  h1=t[-1]-t[-2];h2=t[1]-t[0];cs=[-h2/(h1*(h1+h2)),(h2-h1)/(h1*h2),h1/(h2*(h1+h2))]
  for k in range(3 if closed_z else 2):
   v=cs[0]*p[-2][k]+cs[1]*p[0][k]+cs[2]*p[1][k];result[0][k]=v;result[-1][k]=v
 return result

def path_chunks(states,velocity,vertical=False):
 chunks=[];chunk=[];last=None;phase=0;heading_axis=None;stopped=None
 def finish(end_state):
  if not chunk:return
  # A saved stop/reversal can sit exactly at a completed path's closure, where
  # the tangent itself is zero. Close this geometrical loop once, instead of
  # dropping its final segment or pooling its subsequent reversed motion.
  start=at(states,chunk[0][0]);end=end_state[1:4]
  if vertical and heading_axis is not None:
   distance=math.hypot(dot([end[k]-start[k]for k in range(3)],heading_axis),end[2]-start[2])
  else:distance=math.hypot(end[0]-start[0],end[1]-start[1])
  progress=chunk[-1][1]-chunk[0][1];nearest=round(progress/TAU)
  increments=[abs(b[1]-a[1])for a,b in zip(chunk,chunk[1:])]
  margin=min(math.pi/2,max(.01,2*max(increments,default=0)))
  if distance<1e-8 and nearest and abs(progress-nearest*TAU)<margin:
   target=chunk[0][1]+nearest*TAU
   if end_state[0]>chunk[-1][0]:chunk.append((end_state[0],target))
   else:chunk[-1]=(chunk[-1][0],target)
  chunks.append((chunk[:],heading_axis))
 for i,(s,v)in enumerate(zip(states,velocity)):
  size=norm(v);horizontal=math.hypot(v[0],v[1]);valid=size>1e-8
  if vertical:
   if heading_axis is None and horizontal>max(1e-8,.1*size):heading_axis=[v[0]/horizontal,v[1]/horizontal,0]
   if heading_axis is None:valid=False
   else:
    lateral=abs(-heading_axis[1]*v[0]+heading_axis[0]*v[1])
    planar=math.hypot(dot(heading_axis,v),v[2]);valid=valid and planar>.1*size and lateral<.7071067812*size
    angle=math.atan2(-v[2],dot(heading_axis,v))if valid else None
  else:
   valid=valid and horizontal>.1*size;angle=math.atan2(v[1],v[0])if valid else None
  if valid and last is not None and abs(principal(angle-last))>.9*math.pi:valid=False
  if not valid:
   finish(s);chunk=[];last=None;phase=0;stopped=i if size<=1e-8 else None
   if vertical:heading_axis=[v[0]/horizontal,v[1]/horizontal,0]if horizontal>max(1e-8,.1*size)else None
   continue
  if stopped is not None and stopped==i-1 and i+1<len(states):
   h1=states[i][0]-states[stopped][0];h2=states[i+1][0]-states[i][0]
   cs=[-(2*h1+h2)/(h1*(h1+h2)),(h1+h2)/(h1*h2),-h1/(h2*(h1+h2))]
   vstart=[sum(c*states[j][k]for c,j in zip(cs,[stopped,i,i+1]))for k in [1,2,3]]
   seed_angle=math.atan2(-vstart[2],dot(heading_axis,vstart))if vertical else math.atan2(vstart[1],vstart[0])
   chunk.append((states[stopped][0],0.));last=seed_angle;stopped=None
  if last is not None:phase+=principal(angle-last)
  chunk.append((s[0],phase));last=angle
 finish(states[-1])
 return chunks

def at(states,time):
 # Called only at completed turn boundaries, so a linear scan remains small.
 if time<=states[0][0]:return states[0][1:4]
 for a,b in zip(states,states[1:]):
  if b[0]>=time:
   f=(time-a[0])/(b[0]-a[0]);return[a[i]+f*(b[i]-a[i])for i in [1,2,3]]
 return states[-1][1:4]

def loop_geometry(states,start,end,axis):
 points=[at(states,start)]+[s[1:4]for s in states if start<s[0]<end]+[at(states,end)]
 # Work relative to the first point so remote coordinate origins do not
 # subtract nearly equal, large products when computing a small loop's area.
 origin=points[0];relative=[[p[k]-origin[k]for k in range(3)]for p in points]
 xy=[(dot(p,axis),-p[2])if axis is not None else(p[0],p[1])for p in relative]
 length=sum(math.hypot(b[0]-a[0],b[1]-a[1])for a,b in zip(xy,xy[1:]))
 area=abs(sum(a[0]*b[1]-a[1]*b[0]for a,b in zip(xy,xy[1:]+xy[:1])))/2
 if length<=1e-6 or 4*math.pi*area/(length*length)<MIN_LOOP_ROUNDNESS:return False
 if axis is None:
  # A complete projected heading turn is insufficient. A tilted vertical
  # loop can have a sizeable elliptical horizontal projection as well.
  # Require a 10 cm extent in the horizontal plane, and a spatial area normal
  # within 30 degrees of vertical. These are saved-motion display thresholds.
  span=max(max(p[k]for p in relative)-min(p[k]for p in relative)for k in [0,1])
  if span<MIN_HORIZONTAL_SPAN_M:return False
  vertical_travel=sum(abs(b[2]-a[2])for a,b in zip(relative,relative[1:]))
  if vertical_travel>MAX_HORIZONTAL_VERTICAL_TRAVEL_RATIO*length:return False
  area_vector=[0.,0.,0.]
  for a,b in zip(relative,relative[1:]+relative[:1]):
   c=cross(a,b)
   area_vector=[area_vector[k]+c[k]for k in range(3)]
  size=norm(area_vector)
  if size<=EPS or abs(area_vector[2])<MIN_HORIZONTAL_AREA_VERTICAL_FRACTION*size:return False
 return True

def inverted_bouts(states,matrices):
 spans=[]
 for i,(a,b)in enumerate(zip(states,states[1:])):
  q0=unit(a[4:8]);q1=unit(b[4:8])
  if dot(q0,q1)<0:q1=[-v for v in q1]
  # Relative world quaternion q1 * conjugate(q0), scalar-last convention.
  v0=q0[:3];v1=q1[:3];v=[q0[3]*v1[k]-q1[3]*v0[k]-cross(v1,v0)[k]for k in range(3)];w=dot(q0,q1)
  length=norm(v);theta=2*math.atan2(length,max(0,w));up=column(matrices[i],2)
  if theta<1e-12:
   if up[2]<0:spans.append((a[0],b[0]))
   continue
  axis=[x/length for x in v];C=axis[2]*dot(axis,up);A=up[2]-C;B=cross(axis,up)[2];amplitude=math.hypot(A,B)
  cuts=[0.,theta]
  if amplitude>1e-14 and abs(C)<=amplitude+1e-12:
   phi=math.atan2(B,A);alpha=math.acos(max(-1,min(1,-C/amplitude)))
   for root in [phi-alpha,phi+alpha]:
    for k in [-1,0,1]:
     value=root+k*TAU
     if 1e-12<value<theta-1e-12:cuts.append(value)
  cuts=sorted(set(cuts))
  for left,right in zip(cuts,cuts[1:]):
   mid=(left+right)/2
   if C+A*math.cos(mid)+B*math.sin(mid)<0:spans.append((a[0]+(b[0]-a[0])*left/theta,a[0]+(b[0]-a[0])*right/theta))
 merged=[]
 for begin,end in spans:
  if merged and begin-merged[-1][1]<1e-10:merged[-1]=(merged[-1][0],end)
  elif end-begin>1e-12:merged.append((begin,end))
 return merged

def events(trial):
 """Return dict(kind,time_s,value,unit), in chronological order.
 Roll uses attitude; circles/loops use COM trajectory; inversion uses Rzz<0.
 Counts describe saved intervals, including an unfinished trial's saved prefix.
 """
 states=trial.get('states',[])
 if len(states)<2:return[]
 if any(len(s)!=8 or any(type(v)not in(int,float)or not math.isfinite(v)for v in s)for s in states):raise ValueError('states must be finite [t,x,y,z,qx,qy,qz,qw] rows')
 if any(b[0]<=a[0]for a,b in zip(states,states[1:])):raise ValueError('saved times must increase strictly')
 matrices=[matrix(s[4:8])for s in states];result=[]
 for chunk in roll_chunks(states,matrices):
  for start,end in turns(chunk):result.append(dict(kind=KINDS[0],time_s=float(end),value=1,unit='turns'))
 velocity=derivatives(states)
 for vertical,kind in [(False,KINDS[1]),(True,KINDS[2])]:
  for chunk,axis in path_chunks(states,velocity,vertical):
   for start,end in turns(chunk):
    if loop_geometry(states,start,end,axis if vertical else None):result.append(dict(kind=kind,time_s=float(end),value=1,unit='turns'))
 for start,end in inverted_bouts(states,matrices):result.append(dict(kind=KINDS[3],time_s=float(end),value=float(end-start),unit='s'))
 return sorted(result,key=lambda e:(e['time_s'],KINDS.index(e['kind'])))
