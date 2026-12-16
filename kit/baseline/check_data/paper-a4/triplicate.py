"""Three independent CLI flights with frozen world-x attitude perturbations.
The original design geometry and release velocity are preserved. This module
reports exploratory means only after all three verified CLI flights complete.
"""
from pathlib import Path
import argparse,concurrent.futures,copy,hashlib,json,math,os,subprocess,sys
PAPER=Path(__file__).resolve().parent
RUNNER=PAPER/'flight_runner/run.py'
PROTOCOL=PAPER/'triplicate-protocol.json'
VERSION='world-x-roll-half-degree-v0'
TRIALS=(('minus',-.5),('zero',0.),('plus',.5))


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_name(path.name+'.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n');tmp.replace(path)


def perturb_attitude(design,delta_deg):
 """Left product Rx(delta) * q, public quaternion order w,x,y,z."""
 result=copy.deepcopy(design)
 q=result['launch']['attitude_quaternion_wxyz']
 if (not isinstance(q,list)or len(q)!=4 or any(type(v)not in(int,float)or not math.isfinite(v)for v in q)):
  raise ValueError('base attitude must contain four finite numeric components')
 w,x,y,z=q;a=math.radians(delta_deg)/2;c,s=math.cos(a),math.sin(a)
 result['launch']['attitude_quaternion_wxyz']=[c*w-s*x,c*x+s*w,c*y-s*z,c*z+s*y]
 return result


def load_design(path):
 # Existing input reader applies bounded bytes and strict JSON handling.
 sys.path[:0]=[str(PAPER/'submission'),str(PAPER)]
 from verify_submission import read
 return read(Path(path))


def one_trial(item,design,output,python_executable,timeout_s):
 label,delta=item;folder=output/label;folder.mkdir();candidate=folder/'submitted-design.json'
 row=dict(label=label,world_x_perturbation_deg=delta,completed=False,distance_m=None,flight_time_s=None,signed_landing_m=None)
 try:
  changed=perturb_attitude(design,delta);write(candidate,changed);row.update(submission_sha256=sha(candidate),attitude_quaternion_wxyz=changed['launch']['attitude_quaternion_wxyz'])
  command=[python_executable,str(RUNNER),str(candidate),'--output',str(folder/'flight')]
  env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
  with (folder/'stdout.log').open('wb')as stdout,(folder/'stderr.log').open('wb')as stderr:
   process=subprocess.run(command,stdout=stdout,stderr=stderr,timeout=timeout_s,env=env)
  row['exit_code']=process.returncode
  receipt_path=folder/'flight/result.json';row['receipt_path']=str(receipt_path.relative_to(output))
  if not receipt_path.is_file():raise ValueError('flight CLI did not produce result.json')
  row['receipt_sha256']=sha(receipt_path);receipt=json.loads(receipt_path.read_text())
  row['flight_status']=receipt.get('status')
  if process.returncode!=0 or receipt.get('status')not in ('completed-flight','completed-exploratory-flight'):
   row['status']='flight-incomplete';row['reason']=receipt.get('reason',receipt.get('status','unknown'));return row
  distance=receipt.get('distance_m');duration=receipt.get('flight_time_s')
  if any(type(v)not in(int,float)or not math.isfinite(v)or v<0 for v in [distance,duration]):raise ValueError('completed flight has invalid distance/time')
  flight=receipt['flight'];state=flight['final_state'];x,y,z=[float(state[key])for key in ['x_e','y_e','z_e']]
  if not all(math.isfinite(v)for v in [x,y,z]):raise ValueError('completed flight has nonfinite landing coordinates')
  if abs(math.hypot(x,y)-distance)>1e-6*max(1,distance):raise ValueError('distance disagrees with signed landing position')
  submitted=receipt.get('input_verification',{}).get('submission_sha256')
  if submitted!=row['submission_sha256']:raise ValueError('CLI receipt is not bound to the perturbed submission')
  row.update(status='completed',completed=True,distance_m=distance,flight_time_s=duration,signed_landing_m=dict(x_forward=x,y_left=-y,com_height=-z),landing_coordinate_frame='public world: x forward, y left, z up',native_landing_ned_m=dict(x=x,y=y,z=z),trajectory_path=str((folder/'flight/trajectory.csv').relative_to(output)))
  if not (folder/'flight/trajectory.csv').is_file():raise ValueError('completed flight lacks trajectory.csv')
  row['trajectory_sha256']=sha(folder/'flight/trajectory.csv')
 except subprocess.TimeoutExpired:
  row.update(status='timeout',reason=f'independent flight exceeded {timeout_s:g} seconds')
 except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError)as exc:
  row.update(status='run-error',completed=False,distance_m=None,flight_time_s=None,signed_landing_m=None,reason=str(exc))
 finally:write(folder/'triplicate-trial.json',row)
 return row


def run_triplicate(design_path,output,*,python_executable=None,jobs=3,timeout_s=1500):
 """Return (receipt, exit_code). The output must be absent or empty."""
 design_path=Path(design_path);output=Path(output)
 if output.exists()and(not output.is_dir()or any(output.iterdir())):raise ValueError('output directory must be empty; previous files are preserved')
 if not 1<=jobs<=3 or not math.isfinite(timeout_s)or timeout_s<=0:raise ValueError('jobs must be 1..3 and timeout must be positive')
 output.mkdir(parents=True,exist_ok=True)
 protocol=json.loads(PROTOCOL.read_text())
 if protocol.get('id')!=VERSION or protocol.get('axis_world')!=[1,0,0]or protocol.get('perturbations_deg')!=[-.5,0,.5]:raise ValueError('unsupported triplicate protocol')
 base=dict(schema='openphysics:paper-triplicate-result-v0',protocol=protocol,protocol_sha256=sha(PROTOCOL),source_sha256={p.name:sha(p)for p in [Path(__file__),RUNNER]},official_score=False,flight_score=None,status='incomplete-exploratory-triplicate',exploratory_mean_distance_m=None,exploratory_mean_flight_time_s=None,trials=[])
 try:
  design,digest=load_design(design_path);base['base_submission_sha256']=digest
  write(output/'base-submission.json',design);write(output/'protocol.json',protocol)
  python_executable=python_executable or sys.executable
  with concurrent.futures.ThreadPoolExecutor(max_workers=jobs)as pool:
   pending={pool.submit(one_trial,item,design,output,python_executable,timeout_s):item[0]for item in TRIALS}
   for future in concurrent.futures.as_completed(pending):
    base['trials'].append(future.result());base['trials'].sort(key=lambda r:[a for a,_ in TRIALS].index(r['label']));write(output/'result.json',base)
  complete=len(base['trials'])==3 and all(r['completed']for r in base['trials'])
  if complete:
   base.update(status='completed-exploratory-triplicate',exploratory_mean_distance_m=math.fsum(r['distance_m']for r in base['trials'])/3,exploratory_mean_flight_time_s=math.fsum(r['flight_time_s']for r in base['trials'])/3)
  base['completed_trials']=sum(r['completed']for r in base['trials'])
  code=0 if complete else 4
 except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError)as exc:
  base.update(status='invalid-triplicate-input',reason=str(exc),completed_trials=0);code=2
 write(output/'result.json',base);return base,code


def main():
 p=argparse.ArgumentParser(description='Fly one complete design independently at world-x attitude perturbations of -0.5, 0 and +0.5 degrees; report an exploratory mean only when all three complete.')
 p.add_argument('design',type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--jobs',type=int,choices=[1,2,3],default=3,help='Concurrent independent CLI runs; use 1 when an outer batch already runs in parallel');p.add_argument('--timeout',type=float,default=1500,help='Time budget in seconds for each independent run')
 args=p.parse_args()
 try:r,code=run_triplicate(args.design,args.output,jobs=args.jobs,timeout_s=args.timeout)
 except (OSError,ValueError)as exc:print(json.dumps(dict(status='runner-error',reason=str(exc)),ensure_ascii=False));return 5
 print(json.dumps({k:r.get(k)for k in ['status','completed_trials','exploratory_mean_distance_m','exploratory_mean_flight_time_s']},ensure_ascii=False));return code
if __name__=='__main__':sys.exit(main())
