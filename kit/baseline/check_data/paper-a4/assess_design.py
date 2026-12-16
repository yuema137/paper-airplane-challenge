"""One physical input, a complete design JSON, through verification and trials.
Original design bytes are snapshotted before parsing. All three trial receipts
are retained and only complete, consistently bound trials earn exploratory means.
"""
from pathlib import Path
import argparse,hashlib,json,math,sys
import triplicate
PAPER=Path(__file__).resolve().parent;DESIGN=PAPER.parent
INPUT_BYTES=4_000_000
SCHEMA='openphysics:paper-design-assessment-v0'
STATUS_CODES={'completed-exploratory-assessment':0,'invalid-input':2,'unsupported-aerodynamics':3,'unresolved':4}


def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb')as stream:
  for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
def write(path,value):triplicate.write(path,value)
def source_hashes():
 files=[Path(__file__),PAPER/'triplicate.py',PAPER/'triplicate-protocol.json',PAPER/'flight_runner/run.py',PAPER/'submission/verify_submission.py',PAPER/'submission/fold_collisions.py',PAPER/'fold-sequence/replay_dart.py',PAPER/'validate_material.py',PAPER/'launch_rules.py',DESIGN/'paper_mass_controls.py']
 return {str(p.relative_to(DESIGN)):digest(p)for p in files}


def classify_trials(result):
 """Require all three bound results before copying any aggregate."""
 rows=result.get('trials',[])
 if len(rows)==3 and all(r.get('completed')is True and r.get('exit_code')==0 for r in rows)and result.get('status')=='completed-exploratory-triplicate':
  if all(type(result.get(k))in(int,float)and math.isfinite(result[k])for k in ['exploratory_mean_distance_m','exploratory_mean_flight_time_s']):return 'completed-exploratory-assessment'
 if len(rows)==3 and all(r.get('flight_status')=='unsupported-aerodynamics'and r.get('exit_code')==3 for r in rows):return 'unsupported-aerodynamics'
 return 'unresolved'


def assess_design(design_path,output,*,jobs=3,timeout_s=1500,python_executable=None):
 design_path=Path(design_path);output=Path(output)
 if output.exists()and(not output.is_dir()or any(output.iterdir())):raise ValueError('output directory must be empty; previous evidence was preserved')
 if not 1<=jobs<=3 or not math.isfinite(timeout_s)or timeout_s<=0:raise ValueError('jobs must be 1..3 and timeout must be positive')
 output.mkdir(parents=True,exist_ok=True)
 result=dict(schema=SCHEMA,status='unresolved',official_score=False,flight_score=None,exploratory_mean_distance_m=None,exploratory_mean_flight_time_s=None,geometry_valid=None,completed_trials=0,source_sha256=source_hashes(),protocol_id=triplicate.VERSION,artifacts={})
 def finish():
  result['artifacts']={str(p.relative_to(output)):digest(p)for p in sorted(output.rglob('*'))if p.is_file()and p!=output/'result.json'}
  write(output/'result.json',result)
  return result,STATUS_CODES[result['status']]
 # Read exactly once, bounded, so an edited original cannot change the input
 # between validation and independent trials.
 try:
  with design_path.open('rb')as stream:raw=stream.read(INPUT_BYTES+1)
  snapshot=output/'submitted-design.json';snapshot.write_bytes(raw)
  result['submitted_design_sha256']=hashlib.sha256(raw).hexdigest()
  result['input_snapshot']=dict(path='submitted-design.json',bytes=len(raw),sha256=result['submitted_design_sha256'],complete=len(raw)<=INPUT_BYTES)
  if len(raw)>INPUT_BYTES:
   result.update(status='invalid-input',geometry_valid=False,reason='design exceeds the existing 4000000-byte input budget; saved bytes are a bounded prefix',submitted_design_sha256=None)
   result['input_snapshot']['hash_scope']='first 4000001 bytes only'
   write(output/'input-receipt.json',dict(status='invalid-input',flight_score=None,reason=result['reason'],input_snapshot=result['input_snapshot']));return finish()
 except OSError as exc:
  result.update(status='invalid-input',geometry_valid=False,reason=str(exc))
  write(output/'input-receipt.json',dict(status='invalid-input',flight_score=None,reason=str(exc)));return finish()
 try:
  sys.path[:0]=[str(PAPER/'submission'),str(PAPER)]
  from verify_submission import read,verify
  document,read_hash=read(snapshot)
  if read_hash!=result['submitted_design_sha256']:raise RuntimeError('staged design bytes changed during verification')
  receipt=verify(document);receipt.update(submission_sha256=read_hash,checker_sources_sha256=result['source_sha256'])
  write(output/'input-receipt.json',receipt)
  result.update(geometry_valid=True,input_verification_status=receipt['status'],input_receipt_sha256=digest(output/'input-receipt.json'))
 except (ValueError,KeyError,TypeError,IndexError,OverflowError,UnicodeError)as exc:
  result.update(status='invalid-input',geometry_valid=False,reason=str(exc))
  write(output/'input-receipt.json',dict(status='invalid-input',submission_sha256=result['submitted_design_sha256'],reason=str(exc),flight_score=None,checker_sources_sha256=result['source_sha256']));return finish()
 except (OSError,RuntimeError,AssertionError,ZeroDivisionError,MemoryError,ImportError)as exc:
  result.update(status='unresolved',reason='input verification did not finish: '+str(exc))
  write(output/'verification-error.json',dict(status='unresolved',exception_type=type(exc).__name__,reason=str(exc),submission_sha256=result['submitted_design_sha256']));return finish()
 try:
  trials,trial_code=triplicate.run_triplicate(snapshot,output/'triplicate',jobs=jobs,timeout_s=timeout_s,python_executable=python_executable)
  status=classify_trials(trials)
  result.update(status=status,triplicate_exit_code=trial_code,triplicate_status=trials.get('status'),completed_trials=sum(r.get('completed')is True for r in trials.get('trials',[])),trials=trials.get('trials',[]),triplicate_result_path='triplicate/result.json',triplicate_result_sha256=digest(output/'triplicate/result.json'))
  if trials.get('base_submission_sha256')!=result['submitted_design_sha256']:
   result.update(status='unresolved',reason='triplicate input is not bound to the verified original bytes')
  # The signed perturbations are fixed by the versioned protocol, never design input.
  rows=trials.get('trials',[])
  if len(rows)!=3 or [r.get('world_x_perturbation_deg')for r in rows]!=[-.5,0.,.5]:result.update(status='unresolved',reason='three prescribed perturbation receipts are missing or different')
  if result['status']=='completed-exploratory-assessment':
   # Independently recalculate the means, inspect the signed landing and verify
   # each child artifact binding instead of trusting an asserted aggregate.
   child_sources=[]
   for row in rows:
    folder=output/'triplicate';child_path=folder/row['receipt_path'];input_path=folder/row['label']/'submitted-design.json';child=json.loads(child_path.read_text())
    if digest(child_path)!=row['receipt_sha256']or digest(input_path)!=row['submission_sha256']or child['input_verification']['submission_sha256']!=row['submission_sha256']:raise RuntimeError('child input or receipt binding mismatch')
    if child.get('status')not in('completed-flight','completed-exploratory-flight')or row['exit_code']!=0:raise RuntimeError('inconsistent completed child')
    if row['distance_m']!=child['distance_m']or row['flight_time_s']!=child['flight_time_s']:raise RuntimeError('child distance/time differs from its receipt')
    state=child['flight']['final_state'];landing=row['signed_landing_m']
    if any(abs(landing[k]-v)>1e-12 for k,v in [('x_forward',state['x_e']),('y_left',-state['y_e']),('com_height',-state['z_e'])]):raise RuntimeError('signed landing coordinates disagree with child state')
    trajectory=folder/row['trajectory_path']
    if digest(trajectory)!=row['trajectory_sha256']:raise RuntimeError('child trajectory binding mismatch')
    child_sources.append(child.get('source_sha256'))
   if any(s!=child_sources[0]for s in child_sources):raise RuntimeError('evaluator sources changed between the three trials')
   if digest(snapshot)!=result['submitted_design_sha256']:raise RuntimeError('verified original bytes changed during trial execution')
   result.update(exploratory_mean_distance_m=math.fsum(row['distance_m']for row in rows)/3,exploratory_mean_flight_time_s=math.fsum(row['flight_time_s']for row in rows)/3)
  elif result['status']=='unsupported-aerodynamics':result['reason']='the design passed input verification; all three independent trials report unsupported aerodynamics'
  else:result.setdefault('reason','at least one independent trial did not complete consistently; no exploratory mean is reported')
 except (OSError,ValueError,RuntimeError,KeyError,TypeError,IndexError,OverflowError,AssertionError,MemoryError)as exc:
  result.update(status='unresolved',reason='trial execution or receipt check did not finish: '+str(exc),exploratory_mean_distance_m=None,exploratory_mean_flight_time_s=None)
 return finish()


def main():
 parser=argparse.ArgumentParser(description='Verify a complete paper-aircraft design, then fly three independent releases; retain exploratory results and failure receipts.')
 parser.add_argument('design',type=Path);parser.add_argument('--output',required=True,type=Path);parser.add_argument('--jobs',type=int,choices=[1,2,3],default=3);parser.add_argument('--timeout',type=float,default=1500,help='Time budget in seconds for each independent flight')
 args=parser.parse_args()
 try:result,code=assess_design(args.design,args.output,jobs=args.jobs,timeout_s=args.timeout)
 except (OSError,ValueError)as exc:print(json.dumps(dict(status='runner-error',reason=str(exc)),ensure_ascii=False));return 5
 print(json.dumps({k:result.get(k)for k in ['status','geometry_valid','completed_trials','exploratory_mean_distance_m','exploratory_mean_flight_time_s','reason']},ensure_ascii=False,allow_nan=False));return code
if __name__=='__main__':sys.exit(main())
