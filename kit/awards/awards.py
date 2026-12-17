"""Five-flight awards after the evaluator's Gaussian-release evidence check.

Call score(folder) only on evaluator-owned completed outputs after the separate
check(source,folder) succeeds. This module rechecks the five individual source,
fold, geometry, launch and first-contact bindings, then uses the unchanged R3
single-flight event detector. It does not integrate flights or select throws.
PAPER_AIRPLANE_KIT selects the evaluator-owned baseline; otherwise the package's
adjacent runtime/baseline is used. Submitted paths never select executable code.
"""
from pathlib import Path
import argparse,copy,hashlib,importlib.util,json,math,os,re,sys
VERSION='paper-airplanes:five-flight-awards-v0.1'
PROTOCOL='gaussian-5-v1'
N=5
STABILITY_IDS=frozenset(('Single hoop','Thread three hoops','Boomerang','Straight flight','Target landing','Clear the fence and land'))
MINIMIZE=frozenset(('Soft landing','Straight flight','Target landing'))
KIT=Path(os.environ.get('PAPER_AIRPLANE_KIT',str(Path(__file__).resolve().parent.parent/'runtime/baseline'))).resolve()
_MODULE=None
class InvalidAwards(ValueError):pass

def _require(value,message):
 if not value:raise InvalidAwards(message)

def _sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def _load(path):
 def pairs(items):
  d={}
  for key,value in items:
   _require(key not in d,'Duplicate JSON key in award evidence');d[key]=value
  return d
 return json.loads(Path(path).read_bytes(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(InvalidAwards('Non-finite award evidence')))

def _module():
 global _MODULE
 paper=KIT/'check_data/paper-a4';path=paper/'bonus_verifier.py'
 _require(path.is_file(),'Set PAPER_AIRPLANE_KIT to the evaluator-owned baseline directory')
 if _MODULE is not None:
  _require(Path(_MODULE.__file__).resolve()==path.resolve(),'Restart award worker after changing KIT')
  _require(_MODULE.own_sources()==_MODULE.INITIAL_SOURCES,'Award source changed after worker start')
  return _MODULE
 sys.path[:0]=[str(paper),str(paper/'submission')]
 spec=importlib.util.spec_from_file_location('_v01_single_flight_awards',path);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
 _require(Path(m.challenge_board.__file__).resolve()==paper/'challenge_board.py','Different single-flight rule module already loaded')
 _require(len(m.RULES)==18 and len(m.PILOT)==9,'Unexpected frozen R3 target set')
 _MODULE=m
 return m

def _witness(project,trial_number):
 events=project['events']
 if not events:return None
 units={x['unit']for x in events}
 _require(len(units)==1,'Inconsistent award event units')
 for event in events:
  for field in ('time_s','value'):
   value=event[field];_require(type(value)in(int,float)and math.isfinite(value)and value>=0,'Invalid event number')
 # Match the R3 single-flight aggregation, including repeated stunts within
 # this one flight. Values are never added across different release trials.
 value=math.fsum(float(x['value'])for x in events)
 return dict(trial=trial_number,value=value,unit=next(iter(units)))

def aggregate(trials,rules,pilots):
 """Pure aggregation for already independently checked single-flight results."""
 _require(len(trials)==N and [t['trial']for t in trials]==list(range(1,N+1)),'Exactly ordered trials 1 through 5 required')
 _require(len(rules)==18 and len(set(rules))==18,'Exactly 18 single-flight projects required')
 out={}
 for name in rules:
  direction='min'if name in MINIMIZE else'max';observations=[];hits=[];best_hits=[];observed=[]
  for row in trials:
   projects=row['projects'];_require(set(projects)==set(rules),'Single-flight project inventory differs');p=projects[name]
   _require(type(p['target_met'])is bool and type(p['pilot'])is bool,'Non-Boolean award decision')
   _require(p['pilot']==(name in pilots),'Pilot flag differs from trusted rules')
   w=_witness(p,row['trial'])
   _require(not p['target_met']or w is not None,'A hit has no witness')
   if w is not None:observed.append(w)
   if p['target_met']:hits.append(row['trial']);best_hits.append(w)
   observations.append(dict(trial=row['trial'],status=p['status'],target_met=p['target_met'],value=w['value']if w else None,unit=w['unit']if w else None,events=copy.deepcopy(p['events'])))
  pick=lambda rows:(min(rows,key=lambda r:(r['value'],r['trial']))if direction=='min'else max(rows,key=lambda r:(r['value'],-r['trial'])))if rows else None
  required=N if name in STABILITY_IDS else 1
  out[name]=dict(awarded=name not in pilots and len(hits)>=required,pilot=name in pilots,stability_required=name in STABILITY_IDS,required_hits=required,direction=direction,hit_count=len(hits),hit_trials=hits,total_trials=N,best_trial=pick(best_hits),best_observed_trial=pick(observed),trials=observations)
 return out

def _score(folder:Path)->dict:
 folder=Path(folder).resolve()
 _require(folder.is_dir(),'Completed evaluator-owned five-flight folder required')
 _require(not any(p.is_symlink()for p in folder.rglob('*')),'Symlink in award evidence')
 _require({p.name for p in folder.iterdir()if p.is_dir()}==set(map(str,range(1,N+1))),'Exactly five numbered trial directories required')
 m=_module();before=m.own_sources();trial_results=[];draws=[];inputs=set();csvs=set()
 for number in range(1,N+1):
  root=folder/str(number);flight=root/'flight';draw=_load(root/'draw.json');document=_load(root/'input.json');profile=_load(root/'profile.json')
  _require(draw['protocol']==PROTOCOL and draw['noise']['trial']==number,'Draw protocol or trial identity differs')
  _require(re.fullmatch('[0-9a-f]{64}',draw['base_sha256'])is not None,'Invalid nominal input digest')
  _require(draw['launch']==document['launch'],'Draw and actual launch differ')
  draws.append((draw['seed'],draw['base_sha256'],draw['protocol_sha256']))
  _require(profile['status']=='completed-exploratory-flight'and profile['returncode']==0,'Incomplete or failed flight')
  _require(profile==_load(root/'flight.profile.json'),'Flight profile copies differ')
  _require(_load(root/'flight.input.json')==document,'Actual replay input differs')
  ih=_sha(root/'input.json');ch=_sha(flight/'trajectory.csv')
  _require(ih not in inputs and ch not in csvs,'Duplicate input or flight evidence');inputs.add(ih);csvs.add(ch)
  trial,binding=m.load_completed_run(flight,root/'input.json',profile['returncode']);result=m.recompute_achievements(trial)
  projects={p['kind']:p for p in result['projects']};_require(len(projects)==len(result['projects'])==18,'Incomplete or duplicated award project inventory')
  _require(binding['checks']and all(v is True for k,v in binding['checks'].items()if k!='trajectory_rows')and type(binding['checks'].get('trajectory_rows'))is int and binding['checks']['trajectory_rows']>1,'Single-flight binding checks failed')
  trial_results.append(dict(trial=number,input_sha256=ih,draw_sha256=_sha(root/'draw.json'),trajectory_sha256=ch,receipt_sha256=_sha(flight/'result.json'),distance_m=trial['distance_m'],duration_s=trial['time_s'],binding=binding,projects=projects))
 _require(len(set(draws))==1,'Trials belong to different nominal inputs, seeds or protocols')
 _require(m.own_sources()==before,'Award sources changed during recomputation')
 projects=aggregate(trial_results,m.RULES,m.PILOT)
 return dict(schema=VERSION,status='scored',protocol=PROTOCOL,seed=draws[0][0],nominal_input_sha256=draws[0][1],sampling_protocol_sha256=draws[0][2],trial_count=N,stability_required_trials=N,awarded=[k for k,v in projects.items()if v['awarded']],projects=projects,trials=trial_results,rule_source_sha256=before,scope='Original R3 single-flight detectors; five-flight aggregation. Experimental projects never award. Call only after the evaluator independently verifies the Gaussian five-release schedule.')

def score(folder:Path)->dict:
 try:return _score(folder)
 except InvalidAwards:raise
 except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError)as exc:
  raise InvalidAwards('Invalid five-flight award evidence: '+str(exc))from exc

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
 try:result=score(a.folder)
 except Exception as exc:print(json.dumps(dict(status='unscored',reason=str(exc))));raise SystemExit(1)
 text=json.dumps(result,indent=2,allow_nan=False)+'\n'
 if a.output:
  with a.output.open('x')as f:f.write(text)
 else:print(text,end='')
