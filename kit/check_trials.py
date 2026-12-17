"""Read-only independent audit of five stored Gaussian release trials.
No flight integration runs here. Dense first-contact claims are bound to the
trusted runner receipt; saved states, releases and contact gaps are recomputed.
"""
from pathlib import Path
import argparse,copy,csv,hashlib,importlib.util,io,json,math,sys,sysconfig
from statistics import NormalDist
import numpy as np
P=Path(__file__).resolve().parent
KIT=P/'runtime/baseline'
VERSION='gaussian-5-v1';SEED='openphysics-paper-airplane/preview-01';N=5
PROTOCOL_SHA='d864db5b06d57dc66a246a56648dec75cb4efb033b2317f714095093b36128cc'
MODEL='a4-section-angle-shared-span-v6-100s-350k-next26'
class InvalidTrials(ValueError):pass
def need(ok,message):
 if not ok:raise InvalidTrials(message)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):
 def pairs(items):
  d={}
  for k,v in items:
   need(k not in d,'duplicate JSON key');d[k]=v
  return d
 return json.loads(Path(p).read_bytes(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(InvalidTrials('nonfinite JSON')))
def close(a,b,label,tol=1e-9):
 a,b=np.asarray(a,dtype=float),np.asarray(b,dtype=float)
 need(a.shape==b.shape and np.isfinite(a).all()and np.isfinite(b).all()and np.allclose(a,b,atol=tol,rtol=0),label)
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)
def rotation(q):
 q=np.asarray(q,float);need(q.shape==(4,)and np.isfinite(q).all()and abs(float(q@q)-1)<2e-6,'invalid quaternion')
 w,x,y,z=q/np.linalg.norm(q)
 return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def quaternion_product(q,r):
 w,x,y,z=q;a,b,c,d=r
 return [w*a-x*b-y*c-z*d,w*b+x*a+y*d-z*c,w*c-x*d+y*a+z*b,w*d+x*c-y*b+z*a]
def expected(doc,i):
 def err(axis,sigma,retry=0):
  raw=f'{VERSION}|{SEED}|{i}|{axis}|{retry}'.encode();bits=int.from_bytes(hashlib.sha256(raw).digest()[:8],'big')>>12
  return NormalDist().inv_cdf((bits+.5)/2**52)*sigma
 roll,nose=err('roll',3),err('nose',3);elev=doc['launch']['elevation_deg']
 for retry in range(128):
  throw=err('throw',1,retry)
  if -90<=elev+throw<=90:break
 else:raise InvalidTrials('no feasible sampled elevation')
 d=copy.deepcopy(doc);d['launch']['elevation_deg']=elev+throw
 a=math.radians(-nose)/2;b=math.radians(roll)/2
 d['launch']['attitude_quaternion_wxyz']=quaternion_product(quaternion_product(doc['launch']['attitude_quaternion_wxyz'],[math.cos(a),0,math.sin(a),0]),[math.cos(b),math.sin(b),0,0])
 return d,dict(trial=i+1,roll_deg=roll,nose_deg=nose,throw_deg=throw,throw_redraws=retry)
def runner():
 path=KIT/'check_data/paper-a4/flight_runner/run.py';spec=importlib.util.spec_from_file_location('_gaussian_independent_runner',path);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m

def check(source:Path,folder:Path):
 source,folder=Path(source).resolve(),Path(folder).resolve();need(source.is_file()and folder.is_dir(),'source file and completed output directory required')
 need(not any(p.is_symlink()for p in folder.rglob('*')),'symlink in evidence')
 need(sha(P/'protocol.py')==PROTOCOL_SHA,'sampling protocol changed')
 need({p.name for p in folder.iterdir()if p.is_dir()}==set(map(str,range(1,N+1))),'exactly five numbered trial directories required')
 base_hash=sha(source);trusted=runner();doc,read_hash=trusted.read(source);need(read_hash==base_hash,'source changed during read');verified=trusted.verify(doc)
 need(verified['status']=='input-replay-verified','nominal fold replay rejected')
 evaluator=verified['evaluator_geometry'];sources=trusted.sources();seen_inputs=set();seen_csv=set();distances=[];durations=[];audit=[];kernels=set()
 for i in range(N):
  trial=folder/str(i+1);flight=trial/'flight';actual,_=trusted.read(trial/'input.json');trusted.verify(actual);draw=load(trial/'draw.json');wanted,noise=expected(doc,i)
  need(canonical(actual)==canonical(wanted),f'trial {i+1}: sampled input differs')
  need(canonical(draw)==canonical(dict(protocol=VERSION,seed=SEED,base_sha256=base_hash,noise=noise,launch=wanted['launch'],protocol_sha256=PROTOCOL_SHA)),f'trial {i+1}: draw identity/noise differs')
  ih=sha(trial/'input.json');need(ih not in seen_inputs,'duplicated trial input');seen_inputs.add(ih)
  need(load(trial/'flight.input.json')==actual and load(flight/'submitted-design.json')==actual,'staged or saved input differs')
  profile=load(trial/'profile.json');need(profile==load(trial/'flight.profile.json'),'profile copies differ')
  receipt=load(flight/'result.json');need(receipt['status']=='completed-exploratory-flight'and receipt['geometry_valid']is True and receipt['model']==receipt['model_id']==MODEL,'incomplete flight receipt')
  need(profile['status']==receipt['status']and profile['returncode']==0 and profile['tilt_deg']==0,'profile not completed')
  need(profile.get('adapter')==dict(before='anchor=np.min(np.concatenate(projected),axis=0);grid=1e-9',after='anchor=np.zeros(2);grid=1e-9',simplification_m=8e-9,scope='Diagnostic only. No forces averaged.'),'unexpected research adapter')
  need(receipt['source_sha256']==sources,'trusted flight source changed')
  artifacts=receipt['artifacts_sha256'];need(set(artifacts)=={p.name for p in flight.iterdir()if p.is_file()and p.name!='result.json'},'artifact inventory differs')
  for name,h in artifacts.items():need(Path(name).name==name and sha(flight/name)==h,'artifact hash differs: '+name)
  need(artifacts['trajectory.csv']not in seen_csv,'replayed trajectory sample');seen_csv.add(artifacts['trajectory.csv'])
  ir=load(flight/'input-receipt.json');need(ir['status']=='input-replay-verified'and ir['evaluator_geometry']==evaluator,'geometry replay differs')
  need(ir['submission_sha256']==receipt['input_verification']['submission_sha256']==sha(flight/'submitted-design.json'),'submission receipt hash differs')
  geometry_hash=hashlib.sha256(json.dumps(evaluator,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  need(receipt['input_verification']['evaluator_geometry_sha256']==geometry_hash,'evaluator geometry digest differs')
  geom=load(flight/'geometry.json');reg=np.asarray(geom['source_to_aerodynamic_rotation_matrix'],float);close(reg@reg.T,np.eye(3),'registration orthogonality',1e-12);close(np.linalg.det(reg),1.,'registration reflection',1e-12)
  source_props=trusted.layer_properties(np.asarray(evaluator['material_uv_m']),np.asarray(evaluator['spatial_xyz_m']),np.asarray(evaluator['triangles'],int),.080,110e-6)
  origin=np.asarray(geom['source_coordinate_shift_m']);close(origin,source_props['center_m'],'material center of mass',1e-12);xyz=(np.asarray(evaluator['spatial_xyz_m'])-origin)@reg.T;faces=np.asarray(evaluator['triangles'],int)
  properties=trusted.layer_properties(np.asarray(evaluator['material_uv_m']),xyz,faces,.080,110e-6)
  for attr in ('material_area_m2','mass_kg','center_m','inertia_about_center_kg_m2'):close(geom['properties'][attr],properties[attr],'material property '+attr,1e-12)
  with np.load(flight/'paper_geometry.npz',allow_pickle=False)as mesh:
   close(mesh['material_uv'],evaluator['material_uv_m'],'material coordinates',1e-12);close(mesh['faces'],faces,'material faces',0);close(mesh['midsurface_xyz'],xyz,'registered material geometry',1e-12)
   envelope=[]
   for face in faces:
    tri=xyz[face];normal=np.cross(tri[1]-tri[0],tri[2]-tri[0]);normal/=np.linalg.norm(normal);envelope.extend(tri+55e-6*normal);envelope.extend(tri-55e-6*normal)
   close(mesh['collision_vertices'],envelope,'thickness envelope',1e-12)
   body=(np.asarray(envelope)-np.asarray(geom['properties']['center_m']))@np.diag([-1.,1.,-1.]);close(mesh['body_vertices'],body,'body contact envelope',1e-12)
  records=list(csv.DictReader(io.StringIO((flight/'trajectory.csv').read_text())));need(len(records)>1,'missing trajectory')
  fields=('t_s','x_e','y_e','z_e','u_b','v_b','w_b','qx','qy','qz','qw','p','q','r','lowest_surface_height_m');data=np.array([[float(r[k])for k in fields]for r in records]);need(np.isfinite(data).all(),'nonfinite trajectory')
  need(data[0,0]==0 and np.all(np.diff(data[:,0])>0),'invalid saved clock')
  first,last=data[0],data[-1];flip=np.diag([1.,-1.,-1.]);U=np.diag([-1.,-1.,1.]);Rn=rotation([first[10],*first[7:10]])
  close(first[1:4],[0,0,-1.5],'initial position');speed=wanted['launch']['speed_m_s'];angle=math.radians(wanted['launch']['elevation_deg']);vel=[speed*math.cos(angle),0,speed*math.sin(angle)]
  close(flip@Rn@first[4:7],vel,'actual initial velocity',1e-10);close(flip@Rn@flip@U@reg@U,rotation(wanted['launch']['attitude_quaternion_wxyz']),'actual initial attitude',1e-11);close(first[11:14],[0,0,0],'initial spin',0)
  release=load(flight/'initial-state-audit.json');need(release==receipt['initial_state_audit']and release['checks']and all(v is True for v in release['checks'].values()),'release audit inconsistent')
  close(release['first_frame_world_velocity_m_s'],vel,'release audit velocity');close(release['first_frame_public_body_to_world_matrix'],rotation(wanted['launch']['attitude_quaternion_wxyz']),'release audit attitude',1e-11)
  for row in data:
   Rn=rotation([row[10],*row[7:10]]);gap=-row[3]-np.max(body@Rn[2]);close(gap,row[-1],'saved contact gap',2e-9)
  need(np.min(data[:-1,-1])>-2e-8 and abs(last[-1])<2e-7,'trajectory penetrated before final contact')
  native=load(flight/'native-driver-result.json');need(native==receipt['flight']and native['outcome']=='detected-first-thickness-envelope-contact','native flight mismatch')
  contact=native['first_contact_check'];need(contact['status']=='clear-prefix'and contact['checked_intervals']>0,'missing first contact evidence')
  duration=float(last[0]);need(0<duration<=100 and receipt['solver']['maximum_flight_time_s']==100,'flight horizon mismatch');distance=math.hypot(float(last[1]),float(last[2]));close(native['horizontal_displacement_m'],distance,'native distance');close(native['completed_flight_time_s'],duration,'native duration')
  for obj in [receipt,profile]:close(obj['distance_m'],distance,'reported distance');close(obj['flight_time_s'],duration,'reported duration')
  for k in fields[1:-1]:close(native['final_state'][k],float(records[-1][k]),'native final state '+k)
  bracket=contact['event_time_bracket_s'];need(bracket[0]<=duration<=bracket[1]and bracket[1]-bracket[0]<1e-8,'contact event bracket mismatch')
  need(profile['compiled_function_sha256']==receipt['compiled_function_sha256'],'kernel profile mismatch');kernels.add(receipt['compiled_function_sha256'])
  distances.append(distance);durations.append(duration);audit.append(dict(trial=i+1,input_sha256=ih,trajectory_sha256=artifacts['trajectory.csv'],saved_frames=len(records),distance_m=distance,duration_s=duration))
 need(len(kernels)==1,'different aerodynamic kernels across sampled launches')
 return dict(status='passed-independent-five-release-audit',protocol=VERSION,seed=SEED,source_sha256=base_hash,distances_m=distances,mean_distance_m=math.fsum(distances)/N,durations_s=durations,trials=audit,scope='Stored numerical-flight evidence and saved-state checks; no new integration or physical validation claim')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('folder',type=Path);a=p.parse_args()
 try:print(json.dumps(check(a.source,a.folder),indent=2))
 except Exception as e:print(json.dumps(dict(status='rejected',reason=str(e)),indent=2));raise SystemExit(1)
