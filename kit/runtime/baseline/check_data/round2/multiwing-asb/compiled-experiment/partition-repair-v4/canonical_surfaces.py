"""Exploratory canonical nanometre planar union before the existing ASB adapter.
Existing frozen files remain unchanged. The 1nm rounding is explicit model geometry
approximation; it is not a claim of exact submission geometry.
"""
from pathlib import Path
import sys,json,numpy as np,shapely,aerosandbox as asb
from shapely.geometry import Polygon
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import adapter
import surfaces
from surfaces import PlanarWing,line_intervals
def plane_wings(g,index):
 n=np.round(g['n'],10);n=n/np.linalg.norm(n);mag=np.linalg.norm(n[1:]);span=np.array([0.,n[2],-n[1]])/mag if mag>1e-8 else np.array([0.,0.,1.]);chord=np.cross(span,n);chord/=np.linalg.norm(chord)
 projected=[np.c_[t@chord,t@span]for t in g['triangles']];anchor=np.min(np.concatenate(projected),axis=0);grid=1e-9
 polys=[Polygon(np.round((p-anchor)/grid)*grid)for p in projected];polys=[p for p in polys if p.area>1e-14]
 poly=shapely.union_all(polys,grid_size=grid)
 clean=[]
 for part in shapely.get_parts(poly):
  if part.geom_type!='Polygon':continue
  holes=[ring.coords for ring in part.interiors if not Polygon(ring).buffer(-5*grid).is_empty]
  clean.append(Polygon(part.exterior.coords,holes))
 poly=shapely.union_all(clean).simplify(grid,preserve_topology=True);poly=shapely.set_precision(poly,grid_size=grid);poly=shapely.set_precision(poly,grid_size=0)
 plane_d=float(np.median(np.concatenate(g['triangles'])@n))
 parts=[poly]if poly.geom_type=='Polygon'else [g for g in poly.geoms if g.geom_type=='Polygon']
 wings=[];records=[];expected=float(poly.area);xair=np.linspace(1,0,41)
 twist=float(np.degrees(np.arctan2(np.dot(span,np.cross([1,0,0],chord)),chord[0])))
 for part in parts:
  vertices=list(part.exterior.coords)+[p for hole in part.interiors for p in hole.coords];vs=sorted(set(round(float(v),11)for u,v in vertices));umin,_,umax,_=part.bounds
  for a,b in zip(vs,vs[1:]):
   width=b-a
   if width<1e-10:continue
   at1=line_intervals(part,a+.25*width,umin,umax);at2=line_intervals(part,a+.75*width,umin,umax)
   if len(at1)!=len(at2):
    raise ValueError('topology changes inside a vertex slab')
   for first,second in zip(at1,at2):
    ends=[tuple(1.5*aa-.5*bb for aa,bb in zip(first,second)),tuple(1.5*bb-.5*aa for aa,bb in zip(first,second))];sections=[];rec=[]
    for v,(lo,hi)in zip([a,b],ends):
     length=hi-lo
     if length<0 and abs(length)<1e-8:length=0
     if length<0:raise ValueError('negative section chord')
     # VLM supports an exact zero-chord triangular tip; do not create extra area.
     length=max(length,0.);ratio=110e-6/max(length,.005);af=asb.Airfoil(name='paper rectangle',coordinates=np.vstack([np.c_[xair,np.full_like(xair,ratio/2)],np.c_[xair[::-1],np.full_like(xair,-ratio/2)]]));le=(lo+anchor[0])*chord+(v+anchor[1])*span+plane_d*n
     sections.append(asb.WingXSec(xyz_le=le,chord=length,twist=twist,airfoil=af));rec.append(dict(leading_xyz_m=le.tolist(),chord_m=length,twist_deg=twist))
    wing=PlanarWing(name=f'plane{index}-strip{len(wings)}',symmetric=False,xsecs=sections,chord_axis=chord,span_axis=span,normal_axis=n,span_length=width);wings.append(wing);records.append(dict(plane=index,sections=rec,actual_area_m2=width*((ends[0][1]-ends[0][0])+(ends[1][1]-ends[1][0]))/2,modeled_area_m2=float(wing.area())))
 return wings,records,expected

def build(*args,**kwargs):
 previous=surfaces.plane_wings;surfaces.plane_wings=plane_wings
 try:shape=surfaces.build(*args,**kwargs)
 finally:surfaces.plane_wings=previous
 shape['canonical_surface_definition']=dict(plane_normal_component_decimal_places=10,relative_plane_grid_m=1e-9,numerical_hole_removal_inradius_m=5e-9,boundary_simplification_m=1e-9,polygon_union='GEOS fixed precision union and topology-preserving simplification',geometry_claim='aerodynamic surface approximation within declared nanometre grid; no exact geometry claim')
 return shape
