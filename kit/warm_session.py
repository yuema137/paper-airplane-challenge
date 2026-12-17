"""Warm trusted-interpreter flight exploration. No evaluator/scoring code edits."""
from pathlib import Path
import copy,hashlib,importlib.metadata,importlib.util,json,os,shutil,sys,threading,time

ACTIVE=None

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):Path(path).write_text(json.dumps(value,indent=2,allow_nan=False,default=str)+'\n')
def load_module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module);return module

class ReplaySession:
 """One trusted kit and optional trusted adapter per process, sequential flights.

 ``kit`` is the public archive's baseline directory. ``font_cache`` can be an
 existing operator-owned Matplotlib cache. Candidate adapter paths are chosen
 by the researcher, never taken from a submitted design.
 """
 def __init__(self,kit,*,adapter=None,font_cache=Path('/tmp/light-glider-mpl')):
  global ACTIVE
  if ACTIVE is not None:raise RuntimeError('Use one ReplaySession per process; launch a separate process for another kit/model')
  started=time.monotonic();self.kit=Path(kit).resolve();self.adapter=Path(adapter).resolve()if adapter else None
  if not(self.kit/'check_data/paper-a4/flight_runner/run.py').is_file():raise ValueError('Use the baseline directory of the trusted public kit')
  ACTIVE=self
  self.cache=Path(font_cache).resolve();self.cache.mkdir(parents=True,exist_ok=True)
  os.environ.update(MPLBACKEND='Agg',MPLCONFIGDIR=str(self.cache),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
  fonts=importlib.metadata.distribution('matplotlib').locate_file('matplotlib/mpl-data/fonts/ttf')
  from xml.sax.saxutils import escape
  config=self.cache/'fast-fonts.conf';config.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>'+escape(str(fonts))+'</dir><cachedir>'+escape(str(self.cache/'fontconfig'))+'</cachedir></fontconfig>');os.environ['FONTCONFIG_FILE']=str(config)
  self.font_cache_before={f.name:digest(f)for f in self.cache.glob('fontlist-*.json')}
  # This occurs before flight_runner creates per-flight MPLCONFIGDIR values.
  # Once imported, Matplotlib's font manager is retained in this interpreter.
  import aerosandbox
  self.runner=load_module('_fast_trusted_flight',self.kit/'check_data/paper-a4/flight_runner/run.py')
  self.engine=self.runner.import_engine();self.runner.import_engine=lambda:self.engine
  self.adapter_sha=digest(self.adapter)if self.adapter else None
  self.adapter_audit=None
  if self.adapter:
   module=load_module('_fast_trusted_adapter',self.adapter);self.adapter_audit=module.install(self.engine)
  self.profile={};self.lock=threading.RLock();self.count=0
  original_compile=self.engine.compile_shape
  def measured_compile(shape):
   start=time.monotonic();result=original_compile(shape);self.profile['compile_wall_s']=time.monotonic()-start;return result
  self.engine.compile_shape=measured_compile
  original_solve=self.engine.driver.solve_ivp
  def measured_solve(*args,**kwargs):
   start=time.monotonic();result=original_solve(*args,**kwargs);self.profile.update(integration_wall_s=time.monotonic()-start,nfev=result.nfev,accepted_steps=len(result.t)-1);return result
  self.engine.driver.solve_ivp=measured_solve
  original_execute=self.engine.execute
  def measured_execute(*args,**kwargs):
   start=time.monotonic();result=original_execute(*args,**kwargs);self.profile.update(engine_wall_s=time.monotonic()-start,engine_reported_calls=result.get('calls'),driver_wall_s=result.get('flight',{}).get('wall_seconds'));return result
  self.engine.execute=measured_execute
  self.startup_wall_s=time.monotonic()-started
  self.identity=dict(kit=str(self.kit),fast_replay_sha256=digest(__file__),runner_sha256=digest(self.kit/'check_data/paper-a4/flight_runner/run.py'),adapter_sha256=self.adapter_sha,font_cache_before=self.font_cache_before,startup_wall_s=self.startup_wall_s)
  ACTIVE=self
 def run(self,design,output,tilt_deg=0.):
  """Return the normalized native receipt with separate exploration metadata."""
  with self.lock:
   call_started=time.monotonic()
   design=Path(design).resolve();output=Path(output).resolve()
   if output.exists():raise ValueError('Use a new output directory')
   if tilt_deg not in(-.5,0.,.5):raise ValueError('Use one of the public fixed tilts: -.5,0,.5')
   if self.adapter and digest(self.adapter)!=self.adapter_sha:raise RuntimeError('Trusted research adapter changed')
   source,_=self.engine.read(design);self.runner.verify(source);changed=source
   output.parent.mkdir(parents=True,exist_ok=True)
   staged=output.with_name(output.name+'.input.json')
   if staged.exists():raise ValueError('Input evidence already exists')
   write(staged,changed);self.profile={};start=time.monotonic()
   receipt,code=self.runner.execute(staged,output)
   elapsed=time.monotonic()-start;self.count+=1
   first=receipt.get('initial_state_audit',{}).get('checks',{})
   result=dict(status=receipt['status'],returncode=code,distance_m=receipt.get('distance_m'),flight_time_s=receipt.get('flight_time_s'),reason=receipt.get('reason'),tilt_deg=tilt_deg,total_wall_s=time.monotonic()-call_started,native_execute_wall_s=elapsed,input_and_staging_wall_s=start-call_started,session_startup_wall_s=self.startup_wall_s,session_flight_number=self.count,timings=dict(self.profile),actual_release_checks=first,all_release_checks_pass=bool(first)and all(first.values()),compiled_function_sha256=receipt.get('compiled_function_sha256'),scope='Research warm replay; original native verification, integration and contact checks; no badge or ensemble score claim')
   if self.adapter:result['adapter']=copy.deepcopy(self.adapter_audit)
   write(output.with_name(output.name+'.profile.json'),result)
   return result
