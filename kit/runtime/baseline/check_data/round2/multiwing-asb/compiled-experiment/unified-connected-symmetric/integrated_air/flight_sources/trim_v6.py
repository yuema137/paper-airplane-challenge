"""Research-only geometry-based near-coplanar aerodynamic partition blending.

Uses only current material triangles, their UV adjacency and spatial geometry.
Mass, inertia, folded vertices, collision envelope and launch stay untouched.
A merged aerodynamic proxy projects each connected component to an area-weighted
plane. All partial merge partitions are blended by smooth geometry-only weights.
This is a continuity prototype, not a calibrated hinge/interference model.
"""
from pathlib import Path
import copy,math,hashlib,time,itertools,types
import numpy as np
import aerosandbox as asb
import casadi as ca
VERSION='research-nearcoplanar-partition-blend-shared-span-v6'
ENDPOINT_FRACTION=.005

def _components(count,edges):
 parent=list(range(count))
 def find(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 for a,b in edges:parent[find(b)]=find(a)
 groups={}
 for i in range(count):groups.setdefault(find(i),[]).append(i)
 return tuple(sorted(tuple(v)for v in groups.values()))

def _adjacent(a,b,tol=2e-8):
 """Positive-length common material edge with the same spatial embedding."""
 u=a['u'][1]-a['u'][0];length=np.linalg.norm(u)
 if length<1e-12:return False
 off=b['u']-a['u'][0]
 if np.max(abs(off[:,0]*u[1]-off[:,1]*u[0]))/length>1e-10:return False
 t=off@u/(length*length);lo=max(0.,float(t.min()));hi=min(1.,float(t.max()))
 if (hi-lo)*length<=1e-10:return False
 uv=a['u'][0]+np.array([lo,hi])[:,None]*u;xa=a['x'][0]+np.array([lo,hi])[:,None]*(a['x'][1]-a['x'][0]);v=b['u'][1]-b['u'][0];vv=float(v@v)
 if vv<1e-24:return False
 s=(uv-b['u'][0])@v/vv;xb=b['x'][0]+s[:,None]*(b['x'][1]-b['x'][0])
 return np.max(np.linalg.norm(xa-xb,axis=1))<=tol

def _edges(shape,engine,full,end):
 shared=engine.connect_shape.__globals__['SharedCreases'](shape)
 groups=engine.connect_shape.__globals__['planar_groups'](shape['midsurface_xyz'],shape['faces'])
 candidate={}
 for i,a in enumerate(shared.edges):
  for b in shared.edges[:i]:
   x,y=sorted((a['plane'],b['plane']))
   if x==y or (x,y)in candidate:continue
   n,m=groups[x]['n'],groups[y]['n'];angle=math.degrees(math.atan2(float(np.linalg.norm(np.cross(n,m))),abs(float(n@m))))
   if angle>=end or not _adjacent(a,b):continue
   if angle<=full:weight=1.
   else:
    t=(angle-full)/(end-full);weight=1-t*t*t*(10+t*(-15+6*t))
   candidate[x,y]=dict(planes=[x,y],angle_deg=angle,merge_weight=weight)
 return groups,list(candidate.values())

def _proxy(shape,components,groups,engine,span_divisions):
 """Construct only an aerodynamic surrogate in the original aerodynamic frame."""
 xyz=np.asarray(shape['midsurface_xyz']);uv=np.asarray(shape['material_uv']);faces=np.asarray(shape['faces'])
 face_groups=[]
 for tri in xyz[faces]:
  n=np.cross(tri[1]-tri[0],tri[2]-tri[0]);n/=np.linalg.norm(n)
  index=engine.connect_shape.__globals__['plane_of'](groups,n,tri[0])
  if index is None:raise ValueError('triangle outside every plane group')
  face_groups.append(index)
 tri=np.array(xyz[faces],copy=True);original=tri.copy();uvtri=uv[faces].reshape(-1,2)
 for component in components:
  if len(component)==1:continue
  ids=[i for i,g in enumerate(face_groups)if g in component];t=tri[ids];cross=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);area=np.linalg.norm(cross,axis=1)/2;n=cross/(2*area[:,None]);reference=groups[component[0]]['n'];n=np.where((n@reference)[:,None]<0,-n,n);normal=np.sum(area[:,None]*n,axis=0);normal/=np.linalg.norm(normal);center=np.sum(area[:,None]*t.mean(axis=1),axis=0)/area.sum();tri[ids]=t-((t-center)@normal)[:,:,None]*normal
 proxy=copy.copy(shape);proxy['midsurface_xyz']=tri.reshape(-1,3);proxy['material_uv']=uvtri;proxy['faces']=np.arange(len(tri)*3).reshape(-1,3)
 planar=engine.connect_shape.__globals__['planar_groups'](proxy['midsurface_xyz'],proxy['faces']);wings=[];sections=[];area=0.
 plane_wings=engine.build.__globals__['plane_wings']
 for i,g in enumerate(planar):
  w,r,a=plane_wings(g,i)
  # Retain every original polygon interval and hole, while adding a common
  # span quadrature grid. This subdivides cells without filling any geometry.
  new_w=[];new_r=[]
  axis=w[0].patch_frame[1];coords=np.concatenate(g['triangles'])@axis;lo=float(coords.min());hi=float(coords.max());local_lo,local_hi=lo,hi
  # Shared continuous quadrature reference for nearly parallel current planes.
  # This changes no represented patch or true material geometry. It avoids
  # doubling the span sample density when an original plane barely separates.
  for other in planar:
   n,m=g['n'],other['n'];angle=math.degrees(math.atan2(float(np.linalg.norm(np.cross(n,m))),abs(float(n@m))))
   if angle>=3:continue
   if angle<=.25:weight=1.
   else:
    t=(angle-.25)/(3-.25);weight=1-t*t*t*(10+t*(-15+6*t))
   values=np.concatenate(other['triangles'])@axis
   lo=min(lo,local_lo+weight*(float(values.min())-local_lo));hi=max(hi,local_hi+weight*(float(values.max())-local_hi))
  grid=np.linspace(lo,hi,span_divisions+1)
  for oldwing,record in zip(w,r):
   aa,bb=oldwing.xsecs;start=float(np.asarray(aa.xyz_le)@axis);finish=float(np.asarray(bb.xyz_le)@axis)
   cuts=[start]+[float(v) for v in grid if start+1e-7<v<finish-1e-7]+[finish]
   for left,right in zip(cuts,cuts[1:]):
    if right-left<1e-11:continue
    section=[]
    for v in (left,right):
     t=(v-start)/(finish-start);chord=(1-t)*aa.chord+t*bb.chord;le=(1-t)*np.asarray(aa.xyz_le)+t*np.asarray(bb.xyz_le);ratio=110e-6/max(chord,.005);xx=np.linspace(1,0,41);af=asb.Airfoil(name='refined paper rectangle',coordinates=np.vstack([np.c_[xx,np.full_like(xx,ratio/2)],np.c_[xx[::-1],np.full_like(xx,-ratio/2)]]));section.append(asb.WingXSec(xyz_le=le,chord=chord,twist=aa.twist,airfoil=af))
    cls=type(oldwing);piece=cls(name='refined planar cell',symmetric=False,xsecs=section,chord_axis=oldwing.patch_frame[0],span_axis=oldwing.patch_frame[1],normal_axis=oldwing.patch_frame[2],span_length=right-left);new_w.append(piece);new_r.append(dict(plane=i,sections=[],actual_area_m2=float(piece.area()),modeled_area_m2=float(piece.area())))
  w,r=new_w,new_r;wings+=w;sections+=r;area+=a
 proxy['airplane']=asb.Airplane(name='current-geometry aerodynamic proxy',wings=wings,xyz_ref=shape['properties']['center_m'],s_ref=area,c_ref=.1,b_ref=.2);proxy['sections']=sections
 proxy=engine.prepare_symmetric_airfoils(engine.connect_shape(engine.adapt(proxy)))
 # A vanishing-width zero-chord endpoint must not change an entire wing's
 # empirical taper parameter. Use the equal-area, equal-span, same-maximum-
 # chord extrapolated from length-weighted local linear regression.
 # (and mirrored trapezoids); clamp to [0,1] for general chord distributions.
 # This is a continuous geometric numerical surrogate, not a calibrated law.
 for wing in proxy['airplane'].wings:
  def integral_taper(self):
   spans=np.asarray(self.spans(),float);chord=np.asarray([float(x.chord)for x in self.xsecs]);total=float(spans.sum());maximum=float(chord.max())
   if total<=0 or maximum<=0:raise ValueError('Nonpositive aerodynamic geometry')
   window=total*ENDPOINT_FRACTION
   def regress(lengths,values):
    # Exact length-weighted integrals over c(x), with x measured inward
    # from this wing endpoint. Zero-span sections contribute nothing.
    J0=0.;J1=0.;position=0.
    for length,a,b in zip(lengths,values[:-1],values[1:]):
     if length<=0:continue
     upper=min(length,window-position)
     if upper<=0:break
     slope=(b-a)/length
     J0+=a*upper+slope*upper**2/2
     J1+=position*a*upper+(a+position*slope)*upper**2/2+slope*upper**3/3
     position+=length
    I0=window;I1=window**2/2;I2=window**3/3
    return max(0.,(J0*I2-J1*I1)/(I0*I2-I1*I1))
   endpoints=[regress(spans,chord),regress(spans[::-1],chord[::-1])]
   return float(min(endpoints)/maximum)
  wing.taper_ratio=types.MethodType(integral_taper,wing)
 return proxy,float(np.max(np.linalg.norm(tri-original,axis=2)))

def install(engine, *, full_merge_deg=.25, separate_deg=3., max_edges=6, span_divisions=16):
 if not isinstance(span_divisions,int) or not 4<=span_divisions<=128:raise ValueError('Span quadrature divisions must be4to128')
 if not 0<=full_merge_deg<separate_deg<15:raise ValueError('Require ordered small-angle research limits')
 if not isinstance(max_edges,int)or not 0<=max_edges<=8:raise ValueError('Research edge enumeration budget is0to8')
 if getattr(engine,'_trim_blend_installed',False):raise ValueError('Near-coplanar adapter already installed')
 original_compile=engine.compile_shape
 audit=dict(version=VERSION,geometry_only=True,span_divisions=span_divisions,full_merge_deg=full_merge_deg,separate_deg=separate_deg,max_edges=max_edges,adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),shapes=[],scope='Geometry-only aerodynamic continuity prototype; not physical calibration')
 def compile_shape(shape):
  started=time.monotonic();baseline,_=original_compile(shape);groups,edges=_edges(shape,engine,full_merge_deg,separate_deg)
  if len(edges)>max_edges:raise ValueError('Near-coplanar research partition budget exceeded')
  forced=[r['planes']for r in edges if r['merge_weight']==1];soft=[r for r in edges if 0<r['merge_weight']<1];partitions={}
  for bits in itertools.product((0,1),repeat=len(soft)):
   chosen=list(forced);weight=1.
   for bit,edge in zip(bits,soft):
    weight*=edge['merge_weight']if bit else 1-edge['merge_weight']
    if bit:chosen.append(edge['planes'])
   component=_components(len(groups),chosen);partitions[component]=partitions.get(component,0.)+weight
  assert abs(sum(partitions.values())-1)<1e-12
  u=ca.MX.sym('state',6);values=[];records=[]
  mass_hash=hashlib.sha256(repr(shape['properties']).encode()).hexdigest();xyz_before=np.asarray(shape['midsurface_xyz']).copy();collision_before=np.asarray(shape['collision_vertices']).copy()
  for components,weight in partitions.items():
   if weight==0:continue
   proxy,displacement=_proxy(shape,components,groups,engine,span_divisions);fn,_=original_compile(proxy)
   values.append(weight*fn(u));records.append(dict(components=[list(c)for c in components],weight=weight,aerodynamic_wings=len(proxy['airplane'].wings),maximum_proxy_projection_m=displacement,compiled_sha256=hashlib.sha256(fn.serialize().encode()).hexdigest()))
  output=ca.Function('geometry_nearcoplanar_blended_FM',[u],[sum(values)])
  assert np.array_equal(shape['midsurface_xyz'],xyz_before)and np.array_equal(shape['collision_vertices'],collision_before)and hashlib.sha256(repr(shape['properties']).encode()).hexdigest()==mass_hash
  audit['shapes'].append(dict(actual_wings=len(shape['airplane'].wings),current_planar_groups=len(groups),adjacent_edges=edges,partitions=records,partition_count=len(records),actual_mass_kg=shape['properties']['mass_kg'],actual_mass_inertia_unchanged=True,actual_contact_unchanged=True,baseline_compiled_sha256=hashlib.sha256(baseline.serialize().encode()).hexdigest(),candidate_compiled_sha256=hashlib.sha256(output.serialize().encode()).hexdigest()))
  return output,time.monotonic()-started
 engine.compile_shape=compile_shape;engine._trim_blend_installed=True;return audit
