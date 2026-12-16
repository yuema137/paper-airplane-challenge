"""Exploratory 3-D wing extraction from verified material triangles, no template identity."""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:os.environ[k]='1'
from pathlib import Path
import sys,json,hashlib,contextlib
import numpy as np
import aerosandbox as asb
P=Path(__file__).resolve().parent;PAPER=P.parents[1]/'paper-a4'
sys.path[:0]=[str(PAPER),str(PAPER/'submission'),str(PAPER.parent)]
from verify_submission import verify
from paper_mass_controls import layer_properties
from launch_rules import body_orientation

def extract(xyz,faces):
 tri=np.asarray(xyz)[faces];n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);tri=tri[np.abs(n[:,2])>1e-12]
 if not len(tri):raise ValueError('no nonvertical surface')
 # Overlapping folded panels can create a leading/trailing-edge corner where
 # their projected edges intersect, without a source triangle vertex there.
 # Preserve those actual silhouette corners as spanwise interpolation stations.
 from shapely import Polygon,union_all,get_parts
 outline=union_all([Polygon(t[:,:2]).buffer(0)for t in tri])
 boundary_y=[y for part in get_parts(outline)if part.geom_type=='Polygon'
             for ring in [part.exterior,*part.interiors]for x,y in ring.coords]
 ys=sorted(set([0.]+[round(float(y),10)for y in [*tri[:,:,1].ravel(),*boundary_y]if y>1e-8]));ymax=max(ys);sections=[]
 for y in ys:
  yy=max(1e-9,min(y,ymax-1e-9));pts=[]
  for t in tri:
   for a,b in [(t[0],t[1]),(t[1],t[2]),(t[2],t[0])]:
    if abs(b[1]-a[1])<1e-12:continue
    f=(yy-a[1])/(b[1]-a[1])
    if -1e-8<=f<=1+1e-8:pts.append(a+f*(b-a))
  if not pts:raise ValueError('empty span station')
  pts=np.array(pts);lo=pts[:,0].min();hi=pts[:,0].max();zl=pts[np.abs(pts[:,0]-lo)<1e-8,2];zt=pts[np.abs(pts[:,0]-hi)<1e-8,2]
  if np.ptp(zl)>1e-7 or np.ptp(zt)>1e-7:raise ValueError('multiple separated sheets at chord endpoints')
  zle=float(np.median(zl));zte=float(np.median(zt));chord=float(np.hypot(hi-lo,zte-zle))
  if chord<1e-6:
   if y!=ymax:raise ValueError('degenerate interior chord')
   # Replace a triangular zero-chord endpoint with a 1um inboard station.
   # This omits a vanishing triangular tip area and avoids singular airfoils.
   yy=ymax-1e-6;pp=[]
   for t in tri:
    for a,b in [(t[0],t[1]),(t[1],t[2]),(t[2],t[0])]:
     if abs(b[1]-a[1])<1e-12:continue
     f=(yy-a[1])/(b[1]-a[1])
     if -1e-8<=f<=1+1e-8:pp.append(a+f*(b-a))
   pts=np.array(pp);lo=pts[:,0].min();hi=pts[:,0].max();zl=pts[np.abs(pts[:,0]-lo)<1e-8,2];zt=pts[np.abs(pts[:,0]-hi)<1e-8,2]
   if np.ptp(zl)>1e-7 or np.ptp(zt)>1e-7:raise ValueError('separated sheets at triangular tip')
   zle=float(np.median(zl));zte=float(np.median(zt));chord=float(np.hypot(hi-lo,zte-zle));y=yy
   if chord<1e-8:raise ValueError('degenerate triangular tip')
  sections.append(dict(x=float(lo),y=y,z=zle,chord=chord,twist=-float(np.degrees(np.arctan2(zte-zle,hi-lo)))))
 # Remove stations introduced solely by source triangulation.
 keep=[sections[0]]
 for i,s in enumerate(sections[1:-1],1):
  a=keep[-1];b=sections[i+1];f=(s['y']-a['y'])/(b['y']-a['y'])
  if max(abs(s[k]-(a[k]+f*(b[k]-a[k])))for k in ['x','z','chord','twist'])>1e-7:keep.append(s)
 keep.append(sections[-1]);return keep

def validate_surface(xyz,faces,sections):
 # Validate both halves and interval interiors, including hidden overlapping layers.
 tri=np.asarray(xyz)[faces];n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);tri=tri[np.abs(n[:,2])>1e-12]
 edges=sorted(set([0.]+[round(abs(float(y)),10)for y in tri[:,:,1].ravel() if abs(y)>1e-8]));checks=0;maxerror=0.
 for a,b in zip(edges,edges[1:]):
  yy=(a+b)/2
  for side in [-1,1]:
   y=yy*side;segments=[]
   for t in tri:
    pts=[]
    for u,v in [(t[0],t[1]),(t[1],t[2]),(t[2],t[0])]:
     if abs(v[1]-u[1])<1e-12:continue
     f=(y-u[1])/(v[1]-u[1])
     if 0<=f<=1:pts.append(u+f*(v-u))
    if len(pts)>=2:segments.append(np.array(pts))
   if not segments:raise ValueError('missing half-wing interval')
   intervals=sorted((float(t[:,0].min()),float(t[:,0].max()))for t in segments);end=intervals[0][1]
   for lo,hi in intervals[1:]:
    if lo>end+1e-7:raise ValueError('chord has a gap or multiple lifting surfaces')
    end=max(end,hi)
   values={k:float(np.interp(yy,[x['y']for x in sections],[x[k]for x in sections]))for k in ['x','z','chord','twist']}
   lo=values['x'];hi=lo+values['chord']*np.cos(np.radians(values['twist']));dz=-values['chord']*np.sin(np.radians(values['twist']))
   if abs(intervals[0][0]-lo)>2e-6 or abs(end-hi)>2e-6:raise ValueError('left/right chord endpoints differ from the reconstructed symmetric surface')
   for segment in segments:
    for point in segment:
     pred=values['z']+(point[0]-lo)/(hi-lo)*dz;maxerror=max(maxerror,abs(float(point[2])-pred));checks+=1
     if abs(float(point[2])-pred)>2e-6:raise ValueError('nonplanar chord, separated sheet, or asymmetric left wing')
 return dict(surface_samples_checked=checks,maximum_height_error_m=maxerror,permitted_height_error_m=2e-6,validated_halves=2,vertical_surfaces='excluded as keel; general vertical tips need additional treatment')

def intrinsic_frame(xyz,uv,faces,source_center):
 # Two original-material correlations are candidates for the directed span.
 # Landscape recipes can exchange their geometric roles. Prefer the alternative
 # only when it is a well-resolved principal inertia direction and the default
 # is clearly not. This scalar test is invariant under a rigid source reframe.
 x=xyz-np.asarray(source_center);u=uv.copy();tu=u[faces]
 area=np.abs((tu[:,1,0]-tu[:,0,0])*(tu[:,2,1]-tu[:,0,1])-(tu[:,1,1]-tu[:,0,1])*(tu[:,2,0]-tu[:,0,0]))/2
 uc=np.einsum('t,ti->i',area,tu.mean(axis=1))/area.sum();u-=uc
 cross=sum(a*(np.outer(t.sum(axis=0),v.sum(axis=0))+t.T@v)/12 for a,t,v in zip(area,x[faces],u[faces]))/area.sum()
 scale=max(float(np.linalg.norm(cross)),1e-30)
 candidates=[-cross[:,0],cross[:,1]]
 second=sum(a*(np.outer(t.sum(axis=0),t.sum(axis=0))+t.T@t)/12 for a,t in zip(area,x[faces]))/area.sum()
 inertia=np.trace(second)*np.eye(3)-second;inertia_scale=max(float(np.linalg.norm(inertia)),1e-30)
 def principal_residual(v):
  if np.linalg.norm(v)<1e-8*scale:return float('inf')
  v=v/np.linalg.norm(v);return float(np.linalg.norm(inertia@v-v*(v@inertia@v))/inertia_scale)
 residuals=[principal_residual(v)for v in candidates]
 swapped=residuals[1]<1e-8 and residuals[0]>1e-6 and residuals[1]<.01*residuals[0]
 span=candidates[1]if swapped else candidates[0]
 if np.linalg.norm(span)<1e-8*scale:raise ValueError('material correlation cannot resolve a directed span axis')
 span=span/np.linalg.norm(span);preferred=cross[:,1]-span*np.dot(span,cross[:,1])
 # A surface-derived chord plane avoids turning a level wing into a twisted
 # one merely because folded keel material tilts the long-axis correlation.
 tx=xyz[faces];normals=np.cross(tx[:,1]-tx[:,0],tx[:,2]-tx[:,0]);lengths=np.linalg.norm(normals,axis=1)
 unit=normals/lengths[:,None];projected=unit-np.outer(unit@span,span)
 tensor=np.einsum('t,ti,tj->ij',lengths/2,projected,projected)
 values,vectors=np.linalg.eigh(tensor)
 if values[-1]<1e-12 or values[-1]-values[-2]<1e-8*values[-1]:raise ValueError('surface does not determine a unique chord plane')
 normal=vectors[:,-1];normal-=span*np.dot(span,normal);normal/=np.linalg.norm(normal)
 downstream=np.cross(span,normal);downstream/=np.linalg.norm(downstream)
 if not swapped and np.linalg.norm(preferred)>=1e-8*scale:
  if np.dot(downstream,preferred)<0:downstream=-downstream
 else:
  # This is a coordinate convention using labeled original-paper points, not a
  # prediction of the physical nose. Coordinates come from the verified UV map.
  # The launch quaternion is transformed with this same registered frame.
  resolved=False
  for target in [[.105,0.],[.105,.297],[0.,0.],[.210,0.],[0.,.297],[.210,.297],[.105,.1485]]:
   answers=[];target=np.array(target)
   for f in faces:
    tri=uv[f];M=np.column_stack([tri[1]-tri[0],tri[2]-tri[0]])
    if abs(np.linalg.det(M))<1e-18:continue
    a,b=np.linalg.solve(M,target-tri[0])
    if a>=-1e-9 and b>=-1e-9 and a+b<=1+1e-9:answers.append(xyz[f[0]]+a*(xyz[f[1]]-xyz[f[0]])+b*(xyz[f[2]]-xyz[f[0]]))
   if not answers:continue
   if max(np.linalg.norm(p-answers[0])for p in answers)>1e-7:raise ValueError('original-paper landmark is inconsistent across material cells')
   point=np.mean(answers,axis=0);direction=float(np.dot(downstream,point-source_center))
   if abs(direction)<1e-7:continue
   if direction<0:downstream=-downstream
   resolved=True;break
  if not resolved:raise ValueError('original-paper landmarks cannot resolve the chord coordinate direction')
 normal=np.cross(downstream,span);normal/=np.linalg.norm(normal);span=np.cross(normal,downstream)
 B=np.column_stack([downstream,span,normal])
 if not np.allclose(B.T@B,np.eye(3),rtol=0,atol=1e-12)or np.linalg.det(B)<.999999:raise ValueError('invalid intrinsic material frame')
 return B

def build(xyz,faces,uv,name):
 xyz=np.asarray(xyz,dtype=float);faces=np.asarray(faces,dtype=int);uv=np.asarray(uv,dtype=float)
 submitted_properties=layer_properties(uv,xyz,faces,.080,110e-6)
 source_center=np.array(submitted_properties['center_m']);B=intrinsic_frame(xyz,uv,faces,source_center)
 canonical=(xyz-source_center)@B
 mid=float((canonical[:,1].min()+canonical[:,1].max())/2)
 shift=source_center+B@np.array([0.,mid,0.]);xyz=(xyz-shift)@B
 props=layer_properties(uv,xyz,faces,.080,110e-6);secs=extract(xyz,faces);xs=[]
 for s in secs:
  x=np.linspace(1,0,101);ratio=110e-6/max(s['chord'],.005)
  af=asb.Airfoil(name='paper-rectangle',coordinates=np.vstack([np.c_[x,np.full_like(x,ratio/2)],np.c_[x[::-1],np.full_like(x,-ratio/2)]]))
  xs.append(asb.WingXSec(xyz_le=[s['x'],s['y'],s['z']],chord=s['chord'],twist=s['twist'],airfoil=af))
 surface_check=validate_surface(xyz,faces,secs)
 plane=asb.Airplane(name=name,wings=[asb.Wing(name='verified 3D sections',symmetric=True,xsecs=xs)],xyz_ref=props['center_m']);envelope=[]
 for f in faces:
  t=np.array(xyz)[f];n=np.cross(t[1]-t[0],t[2]-t[0]);n/=np.linalg.norm(n);envelope.extend(t+55e-6*n);envelope.extend(t-55e-6*n)
 return dict(name=name,airplane=plane,material_uv=np.array(uv),midsurface_xyz=np.array(xyz),faces=np.array(faces),collision_vertices=np.array(envelope),properties=props,submitted_properties=submitted_properties,source_coordinate_shift_m=shift.tolist(),source_to_aerodynamic_rotation_matrix=B.T.tolist(),sections=secs,surface_check=surface_check,sigma_kg_m2=.080,thickness_m=110e-6,crease_geometry='verified source material map; 3D section aero extraction, uncalibrated')

def controls():
 from reference_designs import build_reference
 rows=[]
 for name in ['dart-keel','wide-dart10','V-dart25','tip-dart25']:
  s=build_reference(name);g=build(s['midsurface_xyz'],s['faces'],s['material_uv'],name);err=[]
  for alpha in [0,5]:
   op=asb.OperatingPoint(atmosphere=asb.Atmosphere(altitude=0, temperature_deviation=10),velocity=40,alpha=alpha)
   out=[]
   for sh in [s,g]:
    T=np.diag([-1.,1.,-1.]);to_source=np.eye(3);own_op=op
    if sh is g:
     B=np.array(sh['source_to_aerodynamic_rotation_matrix']).T;to_source=T@B@T;source_velocity=np.array([40*np.cos(np.radians(alpha)),0,40*np.sin(np.radians(alpha))]);own_velocity=to_source.T@source_velocity
     own_op=asb.OperatingPoint(atmosphere=asb.Atmosphere(altitude=0, temperature_deviation=10),velocity=40,alpha=float(np.degrees(np.arctan2(own_velocity[2],own_velocity[0]))),beta=float(np.degrees(np.arcsin(own_velocity[1]/40))))
    a=asb.AeroBuildup(sh['airplane'],own_op,xyz_ref=sh['properties']['center_m']).wing_aerodynamics(sh['airplane'].wings[0],include_induced_drag=True)
    out.append(dict(force=(to_source@np.array(a.F_b,dtype=float).ravel()).tolist(),moment=(to_source@np.array(a.M_b,dtype=float).ravel()).tolist()))
   err.append(dict(alpha_deg=alpha,original=out[0],generic=out[1],max_force_error_N=float(np.max(np.abs(np.array(out[0]['force'])-out[1]['force']))),max_moment_error_Nm=float(np.max(np.abs(np.array(out[0]['moment'])-out[1]['moment'])))))
  rows.append(dict(name=name,sections=g['sections'],comparisons=err));print(name,err,flush=True)
 (P/'controls.json').write_text(json.dumps(rows,indent=2)+'\n')

def run(key,dt=.01):
 path=PAPER/'public-folds'/key/'submission.json';doc=json.loads(path.read_text());r=verify(doc);assert r['status']=='input-replay-verified';geom=r['evaluator_geometry'];s=build(geom['spatial_xyz_m'],np.array(geom['triangles']),geom['material_uv_m'],key)
 out=P/('flight-'+key+('' if dt==.01 else '-dt'+str(dt)));out.mkdir(exist_ok=True)
 (out/'geometry.json').write_text(json.dumps(dict(submission_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),sections=s['sections'],surface_check=s['surface_check'],properties=s['properties']),indent=2))
 import run_frozen_paper as driver
 from run_submission import prepare_launch
 from launch_rules import validate_launch
 launch=prepare_launch(dict(launch=validate_launch(dict(speed_m_s=40,elevation_deg=30,attitude_quaternion_wxyz=body_orientation(nose_up_deg=30,roll_deg=0)))),s)
 old=driver.build_paper_reference;driver.build_paper_reference=lambda name:s
 try:
  with(out/'log.txt').open('w')as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):driver.run(key,dt,1e-6,out,'RK45','local-wing',launch)
 finally:driver.build_paper_reference=old
 print(key,json.loads((out/'result.json').read_text())['horizontal_displacement_m'],flush=True)
if __name__=='__main__':
 if sys.argv[1]=='controls':controls()
 else:run(sys.argv[1],float(sys.argv[2])if len(sys.argv)>2 else .01)
