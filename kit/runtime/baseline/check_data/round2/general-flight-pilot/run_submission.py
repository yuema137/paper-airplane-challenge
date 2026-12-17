"""Single verified JSON -> exploratory 3D section adapter -> existing rigid flight.
Candidate names and directory names have no role in aerodynamic geometry selection.
"""
import argparse,contextlib,csv,hashlib,json,sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from pilot import build,PAPER
from verify_submission import read,verify
import run_frozen_paper as driver

PROTOCOL=dict(name='exploratory-verified-3D-sections-v0',com_initial_world_m=[0.,0.,1.5],wind_world_m_s=[0.,0.,0.],solver=dict(method='RK45',maximum_step_s=.01,rtol=1e-6,atol=1e-8,maximum_time_s=100.))

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def prepare_launch(verified,shape):
 # The public launch quaternion refers to the source geometry's body frame.
 # Geometry-to-public-body is U; rotate the launch oppositely to registration.
 launch=verified['launch'];q=launch['attitude_quaternion_wxyz'];R=Rotation.from_quat([*q[1:],q[0]]).as_matrix();U=np.diag([-1.,-1.,1.]);B=np.asarray(shape['source_to_aerodynamic_rotation_matrix']).T
 canonical_R=R@U@B@U;qc=Rotation.from_matrix(canonical_R).as_quat()
 return dict(speed_m_s=launch['speed_m_s'],elevation_deg=launch['elevation_deg'],attitude_quaternion_wxyz=[float(qc[3]),*map(float,qc[:3])],angular_velocity_body_rad_s=launch['angular_velocity_body_rad_s'])

def first_frame_audit(folder,verified,shape):
 with(folder/'trajectory.csv').open()as f:row=next(csv.DictReader(f))
 get=lambda keys:np.array([float(row[k])for k in keys]);q=get(['qx','qy','qz','qw']);R=Rotation.from_quat(q).as_matrix();flip=np.diag([1.,-1.,-1.]);world_position=flip@get(['x_e','y_e','z_e']);world_velocity=flip@R@get(['u_b','v_b','w_b']);canonical_public_R=flip@R@flip;U=np.diag([-1.,-1.,1.]);B=np.asarray(shape['source_to_aerodynamic_rotation_matrix']).T;public_R=canonical_public_R@U@B.T@U;expected=verified['launch'];expected_q=expected['attitude_quaternion_wxyz'];expected_R=Rotation.from_quat([*expected_q[1:],expected_q[0]]).as_matrix()
 checks=dict(initial_position_fixed_protocol=bool(np.allclose(world_position,PROTOCOL['com_initial_world_m'],atol=1e-12,rtol=0)),velocity_matches_submitted_launch=bool(np.allclose(world_velocity,expected['velocity_world_m_s'],atol=1e-10,rtol=0)),attitude_matches_submitted_quaternion=bool(np.allclose(public_R,expected_R,atol=1e-12,rtol=0)),spin_matches_submitted_zero=bool(np.array_equal(get(['p','q','r']),expected['angular_velocity_body_rad_s'])))
 assert all(checks.values()),checks
 return dict(checks=checks,first_frame_world_position_m=world_position.tolist(),first_frame_world_velocity_m_s=world_velocity.tolist(),first_frame_speed_m_s=float(np.linalg.norm(world_velocity)),first_frame_velocity_elevation_deg=float(np.degrees(np.arctan2(world_velocity[2],np.linalg.norm(world_velocity[:2])))),first_frame_public_body_to_world_matrix=public_R.tolist(),geometry_center_of_mass_m=shape['submitted_properties']['center_m'],aerodynamic_frame_center_of_mass_m=shape['properties']['center_m'],source_coordinate_shift_m=shape['source_coordinate_shift_m'],source_to_aerodynamic_rotation_matrix=shape['source_to_aerodynamic_rotation_matrix'],geometry_recenter_rule='subtract evaluator-recomputed complete material center of mass before body-to-world rotation',position_source='fixed protocol world position; JSON contract has no initial position field',angle_source='verified submission launch.elevation_deg and launch.attitude_quaternion_wxyz')

def execute(submission,output):
 submission=Path(submission);output=Path(output)
 if output.exists()and(not output.is_dir()or any(output.iterdir())):raise ValueError('output must be an empty directory')
 if submission.resolve().parent==output.resolve():raise ValueError('input must remain outside generated output directory')
 output.mkdir(parents=True,exist_ok=True)
 base=dict(schema='openphysics:general-flight-pilot-receipt-v0',official_score=False,flight_score=None,protocol=PROTOCOL,source_sha256={str(p.relative_to(PAPER.parent)):sha(p)for p in [Path(__file__).resolve(),Path(__file__).with_name('pilot.py'),PAPER/'submission/verify_submission.py',PAPER/'launch_rules.py',PAPER/'run_frozen_paper.py',PAPER.parent/'run_uniform_glider3d.py',PAPER.parent/'paper_mass_controls.py']})
 try:doc,digest=read(submission);verified=verify(doc)
 except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError)as e:
  result={**base,'status':'invalid-input','reason':str(e)};write(output/'result.json',result);return result,2
 geom=verified['evaluator_geometry'];write(output/'submitted-design.json',doc);write(output/'input-receipt.json',verified)
 base.update(name=doc['name'],submission_sha256=digest,evaluator_geometry_sha256=hashlib.sha256(json.dumps(geom,sort_keys=True,separators=(',',':')).encode()).hexdigest(),input_status=verified['status'],verified_launch=verified['launch'],geometry_source='evaluator replay of operations; submitted final material map independently compared',geometry_selection='3D sections extracted from verified geometry; no template or submitted-name lookup')
 try:shape=build(geom['spatial_xyz_m'],np.array(geom['triangles']),geom['material_uv_m'],doc['name'])
 except (ValueError,RuntimeError,IndexError,ZeroDivisionError)as e:
  result={**base,'status':'unsupported-geometry','reason':str(e)};write(output/'result.json',result);return result,3
 write(output/'geometry.json',dict(sections=shape['sections'],surface_check=shape['surface_check'],properties=shape['properties'],submitted_properties=shape['submitted_properties'],source_coordinate_shift_m=shape['source_coordinate_shift_m'],source_to_aerodynamic_rotation_matrix=shape['source_to_aerodynamic_rotation_matrix']))
 trusted_launch=prepare_launch(verified,shape)
 old=driver.build_paper_reference;driver.build_paper_reference=lambda ignored_name:shape
 try:
  with(output/'run.log').open('w')as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):driver.run('verified-submitted-geometry',.01,1e-6,output,'RK45','local-wing',trusted_launch)
  native=json.loads((output/'result.json').read_text());write(output/'native-driver-result.json',native);audit=first_frame_audit(output,verified,shape);write(output/'initial-state-audit.json',audit);done=native['outcome']=='detected-first-thickness-envelope-contact'
  result={**base,'status':'completed-exploratory-flight'if done else 'simulation-unresolved','distance_m':native['horizontal_displacement_m']if done else None,'flight_time_s':native['completed_flight_time_s']if done else None,'initial_state_audit':audit,'native_outcome':native['outcome'],'physical_validation':'incomplete; rigid wing approximation; no official score'};code=0 if done else 4
 except (ValueError,RuntimeError,FloatingPointError,OverflowError,ZeroDivisionError,KeyError,AssertionError)as e:result={**base,'status':'simulation-unresolved','reason':str(e)};code=4
 finally:driver.build_paper_reference=old
 result['artifacts_sha256']={p.name:sha(p)for p in output.iterdir()if p.is_file()and p.name!='result.json'};write(output/'result.json',result);return result,code

def main():
 parser=argparse.ArgumentParser(description='Replay a complete folded-paper submission JSON and run the exploratory 3D section adapter.')
 parser.add_argument('submission',type=Path);parser.add_argument('--output',required=True,type=Path);args=parser.parse_args()
 try:r,code=execute(args.submission,args.output)
 except (ValueError,OSError)as e:r=dict(status='runner-error',reason=str(e));code=5
 print(json.dumps({k:r[k]for k in ['status','name','distance_m','flight_time_s','reason']if k in r},ensure_ascii=False,allow_nan=False));return code
if __name__=='__main__':sys.exit(main())
