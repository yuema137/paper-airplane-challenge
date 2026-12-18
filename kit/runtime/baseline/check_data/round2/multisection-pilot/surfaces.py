"""Explore exact planar material surface unions and disconnected chord sections.
No old verifier, runner or frozen aerodynamic adapter is modified.
"""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:os.environ[k]='1'
from pathlib import Path
import sys,json,hashlib
import numpy as np,aerosandbox as asb
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
P=Path(__file__).resolve().parent;PAPER=P.parents[1]/'paper-a4';BASE=P.parent/'general-flight-pilot';sys.path[:0]=[str(BASE),str(PAPER),str(PAPER/'submission')]
from pilot import intrinsic_frame
from paper_mass_controls import layer_properties
from verify_submission import verify

class PlanarWing(asb.Wing):
 """Supply the library's exact 3-D section frames for an arbitrary planar strip.
 The library's default section frames infer span from leading-edge YZ sweep,
 which distorts an inclined, swept planar quadrilateral. This changes geometry
 construction only. VLM, its influence matrix and force solve remain upstream.
 """
 def __init__(self,*args,chord_axis,span_axis,normal_axis,span_length,**kwargs):
  super().__init__(*args,**kwargs);self.patch_frame=tuple(np.asarray(v)for v in [chord_axis,span_axis,normal_axis]);self.patch_span=float(span_length)
 def _compute_frame_of_WingXSec(self,index):return self.patch_frame
 def _compute_frame_of_section(self,index):return self.patch_frame
 def area(self,type='planform',include_centerline_distance=False,_sectional=False):
  if type=='planform':
   a=self.patch_span*(self.xsecs[0].chord+self.xsecs[1].chord)/2
   return [a]if _sectional else a
  return super().area(type=type,include_centerline_distance=include_centerline_distance,_sectional=_sectional)

def normalize(xyz,uv,faces):
 properties=layer_properties(uv,xyz,faces,.080,110e-6);center=np.array(properties['center_m']);B=intrinsic_frame(xyz,uv,faces,center)
 return (xyz-center)@B,properties,center,B

def plane_of(groups,n,point):
 """v1.0: orientation-independent coplanarity test against existing groups.
 A triangle belongs to a group when its unit normal is parallel or antiparallel
 to the group normal and its vertex lies on the group plane, both within 1e-8.
 The sign convention of the first triangle no longer matters, so roundoff in
 the largest-component sign rule (e.g. at exactly 45 degrees) cannot split one
 physical plane into two groups and count its area twice."""
 for i,g in enumerate(groups):
  if np.linalg.norm(np.cross(g['n'],n))<1e-8 and abs(float(g['n']@point)-g['d'])<1e-8:return i
 return None

def planar_groups(xyz,faces):
 groups=[]
 for face in faces:
  t=xyz[face];n=np.cross(t[1]-t[0],t[2]-t[0]);size=np.linalg.norm(n)
  if size<1e-14:raise ValueError('degenerate triangle')
  n/=size
  if n[np.argmax(abs(n))]<0:n=-n
  i=plane_of(groups,n,t[0])
  if i is None:groups.append(dict(n=n,d=float(n@t[0]),triangles=[]));i=len(groups)-1
  groups[i]['triangles'].append(t)
 return groups

def line_intervals(poly,v,umin,umax):
 hit=poly.intersection(LineString([(umin-1,v),(umax+1,v)]))
 if hit.is_empty:return []
 lines=[hit]if hit.geom_type=='LineString'else [g for g in getattr(hit,'geoms',[])if g.geom_type=='LineString']
 return sorted((float(g.bounds[0]),float(g.bounds[2]))for g in lines if g.length>1e-12)

def plane_wings(g,index):
 n=g['n'];mag=np.linalg.norm(n[1:]);span=np.array([0.,n[2],-n[1]])/mag if mag>1e-8 else np.array([0.,0.,1.]);chord=np.cross(span,n);chord/=np.linalg.norm(chord);polys=[Polygon(np.round(np.c_[t@chord,t@span],10))for t in g['triangles']];polys=[p for p in polys if p.area>1e-14];poly=unary_union(polys).simplify(1e-10,preserve_topology=True)
 parts=[poly]if poly.geom_type=='Polygon'else [g for g in poly.geoms if g.geom_type=='Polygon']
 wings=[];records=[];expected=float(poly.area);xair=np.linspace(1,0,41)
 twist=float(np.degrees(np.arctan2(np.dot(span,np.cross([1,0,0],chord)),chord[0])))
 for part in parts:
  vertices=list(part.exterior.coords)+[p for hole in part.interiors for p in hole.coords];vs=sorted(set(round(float(v),11)for u,v in vertices));umin,_,umax,_=part.bounds
  for a,b in zip(vs,vs[1:]):
   width=b-a
   if width<1e-10:continue
   at1=line_intervals(part,a+.25*width,umin,umax);at2=line_intervals(part,a+.75*width,umin,umax)
   if len(at1)!=len(at2):raise ValueError('topology changes inside a vertex slab')
   for first,second in zip(at1,at2):
    ends=[tuple(1.5*aa-.5*bb for aa,bb in zip(first,second)),tuple(1.5*bb-.5*aa for aa,bb in zip(first,second))];sections=[];rec=[]
    for v,(lo,hi)in zip([a,b],ends):
     length=hi-lo
     if length<0 and abs(length)<1e-8:length=0
     if length<0:raise ValueError('negative section chord')
     # VLM supports an exact zero-chord triangular tip; do not create extra area.
     length=max(length,0.);ratio=110e-6/max(length,.005);af=asb.Airfoil(name='paper rectangle',coordinates=np.vstack([np.c_[xair,np.full_like(xair,ratio/2)],np.c_[xair[::-1],np.full_like(xair,-ratio/2)]]));le=lo*chord+v*span+g['d']*n
     sections.append(asb.WingXSec(xyz_le=le,chord=length,twist=twist,airfoil=af));rec.append(dict(leading_xyz_m=le.tolist(),chord_m=length,twist_deg=twist))
    wing=PlanarWing(name=f'plane{index}-strip{len(wings)}',symmetric=False,xsecs=sections,chord_axis=chord,span_axis=span,normal_axis=n,span_length=width);wings.append(wing);records.append(dict(plane=index,sections=rec,actual_area_m2=width*((ends[0][1]-ends[0][0])+(ends[1][1]-ends[1][0]))/2,modeled_area_m2=float(wing.area())))
 return wings,records,expected

def build(xyz,faces,uv,name):
 xyz=np.asarray(xyz,float);faces=np.asarray(faces,int);uv=np.asarray(uv,float);xyz,submitted,shift,B=normalize(xyz,uv,faces);props=layer_properties(uv,xyz,faces,.080,110e-6);groups=planar_groups(xyz,faces);wings=[];records=[];unique_area=0.
 for i,g in enumerate(groups):
  w,r,a=plane_wings(g,i);wings+=w;records+=r;unique_area+=a
 if not wings:raise ValueError('no surface')
 modeled_area=sum(r['modeled_area_m2']for r in records);error=modeled_area-unique_area
 if abs(error)>max(1e-8,unique_area*1e-4):raise ValueError(f'surface area coverage error {error:g}')
 plane=asb.Airplane(name=name,wings=wings,xyz_ref=props['center_m'],s_ref=unique_area,c_ref=.1,b_ref=.2);envelope=[]
 for face in faces:
  t=xyz[face];n=np.cross(t[1]-t[0],t[2]-t[0]);n/=np.linalg.norm(n);envelope.extend(t+55e-6*n);envelope.extend(t-55e-6*n)
 return dict(name=name,airplane=plane,material_uv=uv,midsurface_xyz=xyz,faces=faces,collision_vertices=np.array(envelope),properties=props,submitted_properties=submitted,source_coordinate_shift_m=shift.tolist(),source_to_aerodynamic_rotation_matrix=B.T.tolist(),sigma_kg_m2=.080,thickness_m=110e-6,crease_geometry='full verified material; exact unique planar surface unions split into actual span strips',surface_check=dict(plane_count=len(groups),wing_strip_count=len(wings),unique_geometric_surface_area_m2=unique_area,modeled_surface_area_m2=modeled_area,area_difference_m2=error,flattened=False,keel_and_vertical_surface_included=True),sections=records)

def submission(key):
 path=PAPER/'public-folds'/key/'submission.json';doc=json.loads(path.read_text());r=verify(doc);g=r['evaluator_geometry'];shape=build(g['spatial_xyz_m'],g['triangles'],g['material_uv_m'],doc['name']);return doc,r,shape
