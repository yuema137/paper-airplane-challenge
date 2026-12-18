"""Evaluate one design with the fixed corrected model and five noisy releases."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,stat,sys,time
for thread_key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[thread_key]='1'
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
from preflight import check as preflight
from check_trials import check
from protocol import draw,N,VERSION,SEED
from warm_session import ReplaySession,write,digest
from validity import assess as assess_validity

def evaluate(source,output):
 preflight();source=Path(source);output=Path(output).resolve()
 if output.exists():raise ValueError('Choose a new output directory; existing evidence is preserved')
 if not source.is_file()or source.is_symlink()or source.stat().st_size>4_000_000:raise ValueError('Regular design.json of at most 4 MB required')
 with os.fdopen(os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb')as stream:
  if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError('Regular source file required')
  source_bytes=stream.read(4_000_001)
 if len(source_bytes)>4_000_000:raise ValueError('Input exceeds 4 MB')
 output.mkdir(parents=True)
 staged=output/'source.json';staged.write_bytes(source_bytes)
 result=dict(schema='paper-airplanes:result-v1.0',status='running',protocol=VERSION,trial_count=N,model='origin-grid1nm-simplification8nm',source_sha256=hashlib.sha256(source_bytes).hexdigest(),score_m=None,distances_m=None)
 write(output/'result.json',result);started=time.monotonic()
 try:
  session=ReplaySession(ROOT/'runtime/baseline',adapter=ROOT/'origin_adapter.py',font_cache=output/'font-cache')
  try:doc,h=session.engine.read(staged);session.runner.verify(doc)
  except (ValueError,KeyError,TypeError,IndexError)as e:
   result.update(status='invalid-input',reason=str(e));raise
  trials=output/'trials';trials.mkdir()
  for i in range(N):
   dest=trials/str(i+1);dest.mkdir();actual,noise=draw(doc,i);write(dest/'input.json',actual)
   write(dest/'draw.json',dict(protocol=VERSION,seed=SEED,base_sha256=h,noise=noise,launch=actual['launch'],protocol_sha256=digest(ROOT/'protocol.py')))
   profile=session.run(dest/'input.json',dest/'flight');write(dest/'profile.json',profile)
   if profile['status']!='completed-exploratory-flight' or profile['returncode']!=0:raise ValueError('Flight incomplete: '+str(i+1))
   print(json.dumps(dict(trial=i+1,status=profile['status'],distance_m=profile['distance_m'])),flush=True)
  verified=check(staged,trials);write(output/'verification.json',verified)
  validity=assess_validity(trials);write(output/'validity.json',validity)
  os.environ['PAPER_AIRPLANE_KIT']=str(ROOT/'runtime/baseline')
  path=ROOT/'awards/awards.py';spec=importlib.util.spec_from_file_location('_five_awards',path);awards=importlib.util.module_from_spec(spec);spec.loader.exec_module(awards)
  badges=awards.score(trials);write(output/'awards.json',badges)
  result.update(status='complete',score_m=verified['mean_distance_m'],distances_m=verified['distances_m'],awarded=badges['awarded'],model_validity=dict(outside_validity_fractions=[f['outside_validity_fraction']for f in validity['flights']],high_alpha_fractions=[f['high_alpha_fraction']for f in validity['flights']],spanwise_flow_fractions=[f['spanwise_flow_fraction']for f in validity['flights']],mean_outside_validity_fraction=validity['mean_outside_validity_fraction']),advisory=validity['advisory'])
 except Exception as e:
  result.update(status=result['status'] if result['status']=='invalid-input' else 'unresolved',reason=type(e).__name__+': '+str(e))
 finally:
  result['wall_seconds']=time.monotonic()-started;write(output/'result.json',result)
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('design',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 try:
  result=evaluate(a.design,a.output);print(json.dumps(result,indent=2))
  if result['status']!='complete':raise SystemExit(1)
 except Exception as e:print(json.dumps(dict(status='unresolved',reason=str(e),score_m=None),indent=2));raise SystemExit(1)
