"""Recompute saved-flight achievements after one evaluator-controlled CLI run.
The public CLI accepts only a design JSON. evaluate_run is an internal offline
integrity checker for evaluator-owned archives, not an attestation endpoint for
candidate-provided receipts or trajectories. Hashes do not authenticate origin.
"""
from pathlib import Path
import argparse,csv,hashlib,importlib.util,json,math,os,subprocess,sys,time,types
import numpy as np
from scipy.spatial.transform import Rotation
PAPER=Path(__file__).resolve().parent;DESIGN=PAPER.parent;RUNNER=PAPER/'flight_runner/run.py'
sys.path[:0]=[str(PAPER/'submission'),str(PAPER)]
from verify_submission import read,verify
import challenge_board
from ring_event import check_ring_passage
class InvalidDesign(ValueError):pass

from medal_rules import RULES,PILOT,qualifies
VERSION='single-flight-achievements-v2-registered-attitude-research-v1-thickness55um-v1-altitude-metric-only'
KINDS=list(RULES)


def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb')as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
def write(path,value):
 path=Path(path);tmp=path.with_name(path.name+'.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n');tmp.replace(path)
def load_json(path):
 def pairs(items):
  d={}
  for k,v in items:
   if k in d:raise ValueError('duplicate JSON key in evaluator artifact')
   d[k]=v
  return d
 return json.loads(Path(path).read_text(),object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in()).throw(ValueError('nonfinite artifact JSON')))
def evaluator_module():
 spec=importlib.util.spec_from_file_location('_bonus_trusted_flight_runner',RUNNER);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def own_sources():
 return {str(p.relative_to(DESIGN)):sha(p)for p in [Path(__file__),PAPER/'medal_rules.py',PAPER/'boomerang_segment.py',PAPER/'field_events.py',PAPER/'challenge_board.py',PAPER/'stunt_events.py',PAPER/'skywriting.py',PAPER/'ring_event.py',PAPER/'facility_clearance.py']}
def close(a,b,what,tolerance=1e-9):
 if np.shape(a)!=np.shape(b)or not np.allclose(a,b,rtol=0,atol=tolerance):raise ValueError(what+' differs from evaluator artifacts')


def load_completed_run(run_directory,original_design,runner_exit_code=0):
 """Load an evaluator-owned run, reverify its original design and bindings."""
 folder=Path(run_directory);design=Path(original_design);result=load_json(folder/'result.json')
 if runner_exit_code!=0 or result.get('status')not in ('completed-flight','completed-exploratory-flight'):raise ValueError('flight did not complete successfully')
 if result.get('geometry_valid')is not True:raise ValueError('receipt has no verified geometry')
 expected_sources=evaluator_module().sources()
 if result.get('source_sha256')!=expected_sources:raise ValueError('evaluator sources differ from the saved receipt; rerun the design')
 required={'input-receipt.json','submitted-design.json','native-driver-result.json','trajectory.csv','paper_geometry.npz'}
 hashes=result.get('artifacts_sha256',{})
 if not required<=hashes.keys():raise ValueError('receipt omits required artifact hashes')
 for name,digest in hashes.items():
  if Path(name).name!=name or name in ('','.','..')or(folder/name).is_symlink():raise ValueError('artifact path is not a plain evaluator filename')
  if sha(folder/name)!=digest:raise ValueError('artifact hash mismatch: '+name)
 document,design_sha=read(design);fresh=verify(document)
 if result.get('input_verification',{}).get('submission_sha256')!=design_sha:raise ValueError('flight receipt is not bound to the original design bytes')
 normalized,_=read(folder/'submitted-design.json')
 if normalized!=document:raise ValueError('stored design content differs from the original design')
 input_receipt=load_json(folder/'input-receipt.json')
 if input_receipt.get('submission_sha256')!=design_sha or input_receipt.get('status')!='input-replay-verified':raise ValueError('input receipt binding/status mismatch')
 geom=fresh['evaluator_geometry'];geometry_sha=hashlib.sha256(json.dumps(geom,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 if result['input_verification'].get('evaluator_geometry_sha256')!=geometry_sha or input_receipt.get('evaluator_geometry')!=geom:raise ValueError('evaluator geometry differs from independent input replay')
 native=load_json(folder/'native-driver-result.json')
 if native!=result.get('flight')or native.get('outcome')!='detected-first-thickness-envelope-contact':raise ValueError('native flight receipt mismatch or incomplete contact outcome')
 if native.get('first_contact_check',{}).get('status')!='clear-prefix':raise ValueError('flight has no completed clear-prefix first-contact check')
 with np.load(folder/'paper_geometry.npz',allow_pickle=False)as archive:g={key:archive[key].copy()for key in archive.files}
 for key in ['material_uv','midsurface_xyz','faces','body_vertices','collision_vertices']:
  if key not in g or not np.all(np.isfinite(g[key])):raise ValueError('missing/nonfinite geometry array '+key)
 uv=np.asarray(geom['material_uv_m']);xyz=np.asarray(geom['spatial_xyz_m']);faces=np.asarray(geom['triangles'],dtype=int)
 close(g['material_uv'],uv,'material UV');close(g['faces'],faces,'material triangles',0)
 registration=result['adapter_matching']['coordinate_registration'];kind=registration['kind']
 if kind=='translation-only':
  rotation=np.eye(3);origin=np.asarray(registration['reference_to_submitted_translation_m']);expected_xyz=xyz-origin
 elif kind=='rigid-frame-registration':
  rotation=np.asarray(registration['submitted_to_flight_rotation_matrix']);origin=np.asarray(registration['source_coordinate_origin_m'])
  close(rotation@rotation.T,np.eye(3),'coordinate registration orthogonality',1e-12)
  if abs(np.linalg.det(rotation)-1)>1e-12:raise ValueError('improper source-to-flight registration')
  expected_xyz=(xyz-origin)@rotation.T
 else:raise ValueError('unsupported source-to-flight registration')
 close(g['midsurface_xyz'],expected_xyz,'registered material geometry',1e-11)
 from paper_mass_controls import layer_properties
 properties=layer_properties(uv,expected_xyz,faces,.080,110e-6);center=np.asarray(properties['center_m']);transform=np.diag([-1.,1.,-1.])
 body=(expected_xyz-center)@transform.T;envelope=[]
 for face in faces:
  tri=expected_xyz[face];normal=np.cross(tri[1]-tri[0],tri[2]-tri[0]);normal/=np.linalg.norm(normal);envelope.extend(tri+55e-6*normal);envelope.extend(tri-55e-6*normal)
 close(g['collision_vertices'],np.asarray(envelope),'paper thickness envelope',1e-11)
 close(g['body_vertices'],(np.asarray(envelope)-center)@transform.T,'body thickness envelope',1e-11)
 close(native['material_properties']['center_m'],center,'flight centre of mass',1e-11)
 with (folder/'trajectory.csv').open(newline='')as stream:
  reader=csv.DictReader(stream);names=reader.fieldnames
  required_columns=['t_s','x_e','y_e','z_e','u_b','v_b','w_b','qx','qy','qz','qw','p','q','r','lowest_surface_height_m']
  if len(names)!=len(set(names))or not set(required_columns)<=set(names):raise ValueError('invalid trajectory columns')
  rows=[[float(row[k])for k in required_columns]for row in reader]
 a=np.asarray(rows)
 if a.ndim!=2 or len(a)<2 or not np.isfinite(a).all()or not np.all(np.diff(a[:,0])>0):raise ValueError('trajectory must contain finite increasing states')
 close(a[0,0],0.,'release time',1e-12)
 close(a[-1,0],native['completed_flight_time_s'],'completed time')
 close(a[-1,1:14],[native['final_state'][k]for k in required_columns[1:14]],'final state')
 # Recompute clearance independently from the actual thickness envelope, so
 # the CSV's asserted lowest-height column cannot determine a bonus outcome.
 matrices=Rotation.from_quat(a[:,7:11]).as_matrix()
 clearance=[]
 for row,R in zip(a,matrices):clearance.append(-float(row[3]+np.max(g['body_vertices']@R[2])))
 close(clearance,a[:,-1],'saved paper-ground clearance',1e-10)
 if min(clearance[:-1])<-1e-8 or abs(clearance[-1])>1e-7:raise ValueError('saved trajectory crosses the floor before its recorded terminal contact')
 distance=float(np.hypot(a[-1,1]-a[0,1],a[-1,2]-a[0,2]));duration=float(a[-1,0]-a[0,0])
 close(distance,result['distance_m'],'horizontal displacement');close(duration,result['flight_time_s'],'flight duration')
 # Independent public release checks. NED is x forward, y right, z down.
 flip=np.diag([1.,-1.,-1.]);close(flip@a[0,1:4],[0,0,1.5],'fixed release position',1e-12)
 close(flip@matrices[0]@a[0,4:7],fresh['launch']['velocity_world_m_s'],'release velocity',1e-10)
 q=fresh['launch']['attitude_quaternion_wxyz'];expected_R=Rotation.from_quat([*q[1:],q[0]]).as_matrix();public_R=flip@matrices[0]@flip
 if kind=='rigid-frame-registration':
  U=np.diag([-1.,-1.,1.]);public_R=public_R@U@rotation@U
 close(public_R,expected_R,'release attitude',1e-11);close(a[0,11:14],[0,0,0],'release spin',1e-12)
 states=a[:,[0,1,2,3,7,8,9,10]].tolist()
 # Keep solver attitude and registered vertices paired for all geometry checks.
 # Only orientation-defined stunts need the submitted aircraft's body axes.
 attitude_matrices=matrices
 if kind=='rigid-frame-registration':
  attitude_matrices=matrices@transform@rotation@transform
 close(flip@attitude_matrices[0]@flip,expected_R,'registered stunt release attitude',1e-11)
 attitude_states=np.column_stack([a[:,:4],Rotation.from_matrix(attitude_matrices).as_quat()]).tolist()
 trial=dict(id=design_sha,name=document['name'],distance_m=distance,time_s=duration,speed_m_s=float(fresh['launch']['speed_m_s']),states=states,vertices=body.tolist(),faces=faces.tolist(),attitude_states=attitude_states)
 checks=dict(original_design_replayed=True,source_files_match=True,receipt_artifact_hashes_match=True,material_geometry_matches_replay=True,thickness_envelope_recomputed=True,first_saved_state_matches_release=True,terminal_state_matches_receipt=True,clearance_column_recomputed=True,first_contact_prefix_check=True,trajectory_rows=len(a))
 return trial,dict(submitted_design_sha256=design_sha,evaluator_geometry_sha256=geometry_sha,flight_receipt_sha256=sha(folder/'result.json'),input_receipt_sha256=sha(folder/'input-receipt.json'),trajectory_sha256=sha(folder/'trajectory.csv'),geometry_sha256=sha(folder/'paper_geometry.npz'),checks=checks)


def recompute_achievements(trial):
 """Reuse the existing board once, while retaining its raw ring decisions."""
 ring_reports=[]
 def recorded(*args,**kwargs):
  result=check_ring_passage(*args,**kwargs);ring_reports.append(result);return result
 namespace=dict(challenge_board.flight_events.__globals__);namespace['check_ring_passage']=recorded
 board=types.FunctionType(challenge_board.flight_events.__code__,namespace,challenge_board.flight_events.__name__,challenge_board.flight_events.__defaults__,challenge_board.flight_events.__closure__)
 events=board(trial)
 # Preserve the exact original ring, field, skywriting and path decisions.
 # Do not pass registered attitude with solver-frame vertices to the board.
 from stunt_events import events as orientation_events
 orientation_trial=dict(trial,states=trial.get('attitude_states',trial['states']))
 orientation_kinds={'Full roll','Inverted flight'}
 events=[event for event in events if event['kind']not in orientation_kinds]
 events.extend(event for event in orientation_events(orientation_trial)if event['kind']in orientation_kinds)
 events.sort(key=lambda event:event['time_s'])
 events=[dict(event,kind='Horizontal orbit'if event['kind']=='Horizontal turn'else event['kind'])for event in events if event['kind']!='Circle']
 for event in events:
  if not all(key in event for key in ['kind','time_s','value','unit'])or not math.isfinite(event['time_s'])or not math.isfinite(event['value']):raise ValueError('achievement module emitted an invalid event')
  if not trial['states'][0][0]-1e-9<=event['time_s']<=trial['states'][-1][0]+1e-9:raise ValueError('achievement time lies outside the completed flight')
 projects=[]
 for kind in dict.fromkeys(KINDS+[event['kind']for event in events]):
  matched=[event for event in events if event['kind']==kind];status='observed'if matched else'not-observed'
  if not matched:
   if kind=='Gentle throw'and trial['speed_m_s']>5:status='not-eligible'
   if kind=='Soft landing'and trial['distance_m']<5:status='not-eligible'
   if kind=='Straight flight'and trial['states'][-1][1]<10:status='not-eligible'
   if kind in ['Single hoop','Thread three hoops']:
    selected=[r for r in ring_reports if (r['inner_radius_m']==.35)==(kind=='Single hoop')]
    if any(r['status']=='blocked'for r in selected):status='blocked'
    elif any(r['status']=='unresolved'for r in selected):status='unresolved'
    elif not selected:status='not-reached'
  projects.append(dict(kind=kind,status=status,events=matched,target_met=qualifies(kind,matched),pilot=kind in PILOT))
 a=np.asarray(trial['states']);public=a[:,1:4]*[1,-1,-1]
 metrics=dict(flight_time_s=float(a[-1,0]-a[0,0]),horizontal_displacement_m=trial['distance_m'],maximum_com_height_m=float(public[:,2].max()),launch_speed_m_s=trial['speed_m_s'],signed_landing_public_m=dict(x_forward=float(public[-1,0]),y_left=float(public[-1,1]),com_height=float(public[-1,2])),saved_rows=len(a))
 result=dict(metrics=metrics,events=events,projects=projects,ring_reports=ring_reports,scope=dict(metrics='complete saved centre-of-mass trajectory',stunts='saved attitudes and COM trajectory; shortest-quaternion interpolation',skywriting='conservative saved path shape descriptors',rings='provided piecewise-linear midsurface triangles only; no finite hoop or ODE error enclosure',official_score=False))
 from facility_clearance import apply_to_achievements
 return apply_to_achievements(trial,result)


INITIAL_SOURCES=own_sources()

def evaluate_run(run_directory,original_design,runner_exit_code=0):
 if own_sources()!=INITIAL_SOURCES:raise ValueError('achievement rules changed after this process loaded; restart and replay')
 started=time.monotonic();trial,binding=load_completed_run(run_directory,original_design,runner_exit_code);loaded=time.monotonic()
 achievements=recompute_achievements(trial)
 if own_sources()!=INITIAL_SOURCES:raise ValueError('achievement rules changed during recomputation; rerun')
 return dict(schema='openphysics:single-flight-achievements-v0',status='recomputed-exploratory-achievements',protocol_id=VERSION,official_score=False,flight_score=None,**binding,**achievements,source_sha256=own_sources(),timing_s=dict(load_and_binding_checks=loaded-started,achievement_recomputation=time.monotonic()-loaded,total=time.monotonic()-started))


def run_design(design_path,output,*,timeout_s=1500,python_executable=None):
 design_path=Path(design_path);output=Path(output)
 if output.exists()and(not output.is_dir()or any(output.iterdir())):raise ValueError('output must be empty; existing evidence is preserved')
 if not math.isfinite(timeout_s)or timeout_s<=0:raise ValueError('timeout must be positive')
 output.mkdir(parents=True,exist_ok=True);started=time.monotonic();code=4
 base=dict(schema='openphysics:single-flight-achievements-v0',protocol_id=VERSION,status='unresolved',official_score=False,flight_score=None,events=[],projects=[],source_sha256=own_sources())
 snapshot=output/'original-design.json'
 try:
  with design_path.open('rb')as f:raw=f.read(4_000_001)
  snapshot.write_bytes(raw);base['submitted_design_sha256']=hashlib.sha256(raw).hexdigest()
  if len(raw)>4_000_000:
   base['input_prefix_sha256']=base.pop('submitted_design_sha256');base['input_snapshot_complete']=False
   raise InvalidDesign('design exceeds existing input byte budget; saved input and hash cover only the first 4000001 bytes')
  command=[python_executable or sys.executable,str(RUNNER),str(snapshot),'--output',str(output/'flight')]
  env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
  tick=time.monotonic()
  with (output/'stdout.log').open('wb')as stdout,(output/'stderr.log').open('wb')as stderr:process=subprocess.run(command,stdout=stdout,stderr=stderr,env=env,timeout=timeout_s)
  flight_seconds=time.monotonic()-tick;base['runner_exit_code']=process.returncode
  child=load_json(output/'flight/result.json')
  if process.returncode!=0 or child.get('status')not in('completed-flight','completed-exploratory-flight'):
   status=child.get('status');base.update(status=status if status in('invalid-input','unsupported-aerodynamics')else'unresolved',reason=child.get('reason',status),flight_receipt_sha256=sha(output/'flight/result.json'));code=2 if base['status']=='invalid-input'else 3 if base['status']=='unsupported-aerodynamics'else 4
  else:
   base=evaluate_run(output/'flight',snapshot,process.returncode);base['timing_s']['flight_cli']=flight_seconds;code=0
 except InvalidDesign as exc:
  base.update(status='invalid-input',reason=str(exc));code=2
 except subprocess.TimeoutExpired:base.update(status='unresolved',reason='trusted single flight exceeded its time budget')
 except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError,RuntimeError,AssertionError)as exc:
  base.update(status='unresolved',reason=str(exc),events=[],projects=[])
 base.setdefault('timing_s',{})['wall_total']=time.monotonic()-started
 base['artifacts_sha256']={str(p.relative_to(output)):sha(p)for p in sorted(output.rglob('*'))if p.is_file()and p!=output/'result.json'}
 write(output/'result.json',base);return base,code


def main():
 parser=argparse.ArgumentParser(description='Submit a complete design, run one independent flight and recompute every supported achievement.')
 parser.add_argument('design',type=Path);parser.add_argument('--output',required=True,type=Path);parser.add_argument('--timeout',type=float,default=1500)
 args=parser.parse_args()
 try:r,code=run_design(args.design,args.output,timeout_s=args.timeout)
 except (OSError,ValueError)as exc:print(json.dumps(dict(status='runner-error',reason=str(exc)),ensure_ascii=False));return 5
 print(json.dumps(dict(status=r['status'],observed_projects=[p['kind']for p in r['projects']if p['status']=='observed'],events=len(r['events']),timing_s=r['timing_s']),ensure_ascii=False));return code
if __name__=='__main__':sys.exit(main())
