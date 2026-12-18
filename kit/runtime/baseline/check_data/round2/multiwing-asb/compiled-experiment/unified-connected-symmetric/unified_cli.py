"""Exploratory arbitrary verified submission -> all physical planar strips -> ASB."""
from pathlib import Path
import numpy as np,inspect
import argparse,contextlib,hashlib,json,sys,time,traceback
import aerosandbox as asb
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from compiled_local import compile_shape,OriginalBuildup
from adapter import adapt
from connected_model import connect_shape
from symmetric_airfoil import prepare_symmetric_airfoils
from canonical_surfaces import build
from run_submission import prepare_launch,first_frame_audit,PROTOCOL
from verify_submission import read,verify
import run_frozen_paper as driver
P=Path(__file__).resolve().parents[2]
DATA_ROOT=P.parents[1]
from integrated_air.flight_adapter import install as install_integrated_air
INTEGRATED_AIR_AUDIT=install_integrated_air(sys.modules[__name__])

def source_label(path):
 path=Path(path).resolve()
 try:return str(path.relative_to(DATA_ROOT.resolve()))
 except ValueError:return "external/"+path.name

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def execute(submission,output,dt=.01,rtol=1e-6):
 submission=Path(submission);output=Path(output)
 if output.resolve().is_relative_to(DATA_ROOT.resolve()):raise ValueError('output must be outside the read-only model data directory')
 if output.exists()and any(output.iterdir()):raise ValueError('Output must be empty')
 output.mkdir(parents=True,exist_ok=True);started=time.monotonic();calls=0
 source_files=[Path(__file__),*[Path(__file__).parent/'integrated_air'/n for n in ('flight_adapter.py','flight_sources/section_angle.py','flight_sources/trim_v6.py','flight_sources/stack_drag.py')],P/'adapter.py',Path(__file__).with_name('connected_model.py'),Path(__file__).with_name('symmetric_airfoil.py'),Path(__file__).parent.parent/'partition-repair-v4/chained_model.py',Path(__file__).parent.parent/'partition-repair-v4/canonical_surfaces.py',P/'compiled-experiment/compiled_local.py',Path(inspect.getfile(OriginalBuildup)),P.parent/'multisection-pilot/surfaces.py',P.parent/'general-flight-pilot/run_submission.py',Path(driver.__file__),Path(driver.__file__).with_name('dense_touchdown.py')]
 result=dict(schema='openphysics:exploratory-cross-plane-connected-flight-v0',official_score=False,submission_path=submission.name,submission_sha256=sha(submission),source_sha256={source_label(p):sha(p)for p in source_files},dt_s=dt,rtol=rtol,atol=rtol*.01,protocol=PROTOCOL,model_id='a4-paper-v1.0-stack-drag-100s-350k',mode='ASB local induced drag, UV-connected wing continuation, symmetric Kulfan paper, v1.0 spanwise friction and stack-edge drag, precompiled',distance_m=None,flight_time_s=None)
 result['protocol']={**PROTOCOL,'solver':{**PROTOCOL['solver'],'maximum_step_s':dt,'rtol':rtol,'atol':rtol*.01}}
 original=asb.AeroBuildup;oldbuild=driver.build_paper_reference
 class BudgetedBuildup:
  def __init__(self,**kwargs):self.op_point=kwargs['op_point']
  def run(self):
   nonlocal calls
   calls+=1
   if calls>350000 or time.monotonic()-started>2700:raise RuntimeError('exploration call/time budget exhausted')
   op=self.op_point
   values=np.asarray(compiled_fn([float(op.velocity),float(op.alpha),float(op.beta),float(op.p),float(op.q),float(op.r)])).ravel()
   return dict(F_b=values[:3].tolist(),M_b=values[3:].tolist())
 try:
  doc,digest=read(submission)
  if digest!=result['submission_sha256']:raise ValueError('input changed during read')
  verified=verify(doc);verified['submission_sha256']=digest;g=verified['evaluator_geometry'];shape=prepare_symmetric_airfoils(connect_shape(adapt(build(g['spatial_xyz_m'],g['triangles'],g['material_uv_m'],doc['name']))))
  write(output/'submitted-design.json',doc);write(output/'input-receipt.json',verified)
  result.update(input_verification=dict(submission_sha256=digest,status=verified['status']),symmetric_airfoil_definition=shape['symmetric_airfoil_definition'],chain_merging=shape['chain_merging'],cross_plane_connection=shape['cross_plane_connection'],canonical_surface_definition=shape['canonical_surface_definition'],name=doc['name'],verified_launch=verified['launch'],surface_check=shape['surface_check'],tip_handling=shape['multiwing_tip_handling'])
  launch=prepare_launch(verified,shape);result['canonical_launch']=launch
  compiled_fn,compile_wall_s=compile_shape(shape);result.update(compiled_function_sha256=hashlib.sha256(compiled_fn.serialize().encode()).hexdigest(),compile_wall_seconds=compile_wall_s,mode='ASB local induced drag, UV-connected wing continuation, symmetric Kulfan paper, v1.0 spanwise friction and stack-edge drag, precompiled')
  write(output/'geometry.json',dict(sections=shape['sections'],surface_check=shape['surface_check'],source_coordinate_shift_m=shape['source_coordinate_shift_m'],source_to_aerodynamic_rotation_matrix=shape['source_to_aerodynamic_rotation_matrix'],properties=shape['properties'],submitted_properties=shape['submitted_properties']))
  driver.build_paper_reference=lambda ignored:shape;driver.asb.AeroBuildup=BudgetedBuildup
  with(output/'run.log').open('w')as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):driver.run('verified-multiwing-geometry',dt,rtol,output,'RK45','whole-airplane',launch)
  native=json.loads((output/'result.json').read_text());write(output/'native-driver-result.json',native)
  audit=first_frame_audit(output,verified,shape);write(output/'initial-state-audit.json',audit)
  done=native['outcome']=='detected-first-thickness-envelope-contact'
  result.update(flight=native,status='completed-exploratory-flight'if done else'simulation-unresolved',native_outcome=native['outcome'],initial_state_audit=audit,distance_m=native['horizontal_displacement_m']if done else None,flight_time_s=native['completed_flight_time_s']if done else None,first_contact=native['first_contact_check'])
 except Exception as e:result.update(status='simulation-unresolved',reason=repr(e),traceback=traceback.format_exc())
 finally:driver.asb.AeroBuildup=original;driver.build_paper_reference=oldbuild
 result.update(integrated_air_audit=INTEGRATED_AIR_AUDIT,calls=calls,wall_seconds=time.monotonic()-started,physical_validation='incomplete; branch continuation is a declared heuristic; no formal score',artifacts_sha256={p.name:sha(p)for p in output.iterdir()if p.is_file()and p.name!='result.json'})
 write(output/'result.json',result);return result
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('submission',type=Path);a.add_argument('--output',type=Path,required=True);a.add_argument('--dt',type=float,default=.01);a.add_argument('--rtol',type=float,default=1e-6);args=a.parse_args();r=execute(args.submission,args.output,args.dt,args.rtol);print(json.dumps({k:r.get(k)for k in ['status','name','distance_m','flight_time_s','wall_seconds','reason','model_id','mode']},ensure_ascii=False),flush=True);sys.exit(0 if r['status']=='completed-exploratory-flight'else 4)
