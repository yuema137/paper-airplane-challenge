#!/usr/bin/env python3
"""Research-only English ensemble pilot: trusted 25 C copies, real kit runs.

Accepts a standard submission directory, never submitted scores or trajectories.
aggregate_existing is for evaluator-owned archives; hashes are not authentication
of evidence supplied by a participant. The original English kit is never edited.
"""
from pathlib import Path
import argparse,copy,hashlib,importlib.util,json,math,os,shutil,signal,subprocess,sys,time

HERE=Path(__file__).resolve().parent
DEFAULT_KIT=HERE.parent/'baseline' if (HERE.parent/'baseline').is_dir() else HERE.parent/'arena/fast/kit25'
STABILITY_IDS=('Single hoop','Thread three hoops','Boomerang','Straight flight','Target landing','Clear the fence and land')
SETTINGS=(('25C',0),)
TILTS=[-.5,0.,.5]

def _sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def _write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n');tmp.replace(path)
def _load_local(name):
    spec=importlib.util.spec_from_file_location('_ensemble_'+name,HERE/(name+'.py'))
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module);return module
def _tree(kit):
    entries={}
    for path in sorted(Path(kit).rglob('*')):
        if path.is_symlink():raise ValueError('Trusted kit must not contain symlinks')
        if path.is_file()and'__pycache__'not in path.parts and path.suffix!='.pyc':entries[str(path.relative_to(kit))]=_sha(path)
    digest=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return digest,entries
def _check_manifest(kit):
    manifest=Path(kit)/'check_data/manifest.json';entries=json.loads(manifest.read_text())
    for name,digest in entries.items():
        relative=Path(name)
        if relative.is_absolute()or'..'in relative.parts or _sha(Path(kit)/relative)!=digest:raise ValueError('Trusted manifest mismatch: '+name)
    return _sha(manifest)
def _snapshot_file(source,target):
    if not source.is_file()or source.is_symlink():raise ValueError('A regular '+source.name+' is required')
    with source.open('rb')as stream:raw=stream.read(4_000_001)
    if len(raw)>4_000_000:raise ValueError(source.name+' exceeds 4 MB')
    target.write_bytes(raw);return _sha(target)
def _prepare_setting(source,destination,delta):
    shutil.copytree(source,destination,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    changes=[]
    if delta!=0:raise ValueError('The kit fixes air temperature at 25 C')
    manifest=destination/'check_data/manifest.json'
    entries={str(path.relative_to(destination)):_sha(path)for path in sorted(destination.rglob('*'))if path.is_file()and path!=manifest}
    _write(manifest,entries);fingerprint,files=_tree(destination)
    return dict(temperature_deviation_K=10,source_changes=changes,kit_fingerprint=fingerprint,manifest_sha256=_check_manifest(destination),files=files)

def _call_worker(mode,request,folder,timeout_s):
    folder.mkdir(parents=True,exist_ok=True);_write(folder/'request.json',request)
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',MPLBACKEND='Agg',MPLCONFIGDIR=str(folder/'mpl'))
    # A tiny trusted font config affects only font discovery, never flight physics.
    font_roots=list(Path(sys.executable).absolute().parent.parent.glob('lib/python*/site-packages/matplotlib/mpl-data/fonts/ttf'))
    if font_roots:
        config=folder/'fonts.conf';config.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>'+str(font_roots[0])+'</dir><cachedir>'+str(folder/'font-cache')+'</cachedir></fontconfig>');env['FONTCONFIG_FILE']=str(config)
    command=[sys.executable,'-I','-B',str(Path(__file__).resolve()),'--worker',mode]
    start=time.monotonic();out=folder/'stdout.log';err=folder/'stderr.log'
    with out.open('wb')as stdout,err.open('wb')as stderr:
        process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,env=env,start_new_session=True)
        try:process.communicate(json.dumps(request).encode(),timeout=timeout_s)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL);process.wait();result=dict(status='worker-timeout',success=False)
        else:
            try:result=json.loads(out.read_text().splitlines()[-1])
            except(ValueError,IndexError):result=dict(status='worker-no-result',success=False)
    result.update(worker_exit_code=process.returncode,worker_wall_seconds=time.monotonic()-start,stdout_sha256=_sha(out),stderr_sha256=_sha(err));_write(folder/'worker-result.json',result);return result

def _worker(mode,request):
    kit=Path(request['kit']).resolve();paper=kit/'check_data/paper-a4';sys.path[:0]=[str(paper),str(kit/'check_data')]
    if mode=='plan':
        import bonus_intake,triplicate,medal_rules
        source=Path(request['submission']);document,_=triplicate.load_design(source/'design.json')
        launches=bonus_intake.read_launches(source/'extra.json')if request['include_extra']and(source/'extra.json').exists()else[]
        plan=bonus_intake.prepare(document,[document['launch'],*launches])
        return dict(success=True,status='verified-plan',plan=plan,badge_ids=list(medal_rules.RULES),pilot_ids=sorted(medal_rules.PILOT))
    if mode!='judge':raise ValueError('Unknown private worker mode')
    spec=importlib.util.spec_from_file_location('_trusted_kit_check',kit/'check.py');checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)
    work=Path(request['work']);work.mkdir(parents=True,exist_ok=False)
    verdict=checker.judge(Path(request['submission']),work)
    success=verdict.get('valid')is True and verdict.get('status')=='completed-research-replay'
    return dict(success=success,status=verdict.get('status','unresolved'),verdict=verdict)

def aggregate_existing(output):
    """Recheck evaluator-owned saved flights and aggregate; no asserted scores used.

    The archive must originate from this evaluator. This helper is not a public
    attestation endpoint for uploaded run directories, receipts or trajectories.
    """
    output=Path(output).resolve();plan=json.loads((output/'run-plan.json').read_text());registry=json.loads((output/'settings.json').read_text());reader=_load_local('read_trials');aggregation=_load_local('aggregate');rows=[];failures=[]
    for setting in registry:
        kit=output/setting['kit_path']
        if _tree(kit)[0]!=setting['kit_fingerprint']:raise ValueError('Saved trusted kit changed: '+setting['id'])
        _check_manifest(kit)
        for launch in plan['schedule']['settings'][0]['launches']:
            folder=output/'settings'/setting['id']/'launches'/launch['id'];result_path=folder/'worker-result.json'
            result=json.loads(result_path.read_text())if result_path.exists()else{}
            if result.get('success')is not True:
                failures.append(dict(setting_id=setting['id'],launch_id=launch['id'],status=result.get('status','missing-worker-result')));continue
            try:
                verified=reader.read_trials(folder/'work/runs/main/triplicate',plan['schedule']['design_id'],setting['id'],launch['id'],kit_root=kit,expected_setting_fingerprint=setting['setting_fingerprint'])
                rows.extend(verified)
            except Exception as exc:failures.append(dict(setting_id=setting['id'],launch_id=launch['id'],status='saved-flight-recheck-failed',reason=type(exc).__name__+': '+str(exc)))
    book=aggregation.aggregate(plan['schedule'],rows,badge_ids=plan['badge_ids'],pilot_ids=plan['pilot_ids'],stability_ids=list(STABILITY_IDS),badge_directions={'Soft landing':'min','Straight flight':'min','Target landing':'min'})
    return dict(schema='openphysics:ensemble-pilot-result-v0',official_score=False,status='complete-evaluator-replay'if not failures else'incomplete-evaluator-replay',source_kit_sha256=plan['source_kit_fingerprint'],schedule=plan['schedule'],settings=registry,rows=rows,failures=failures,aggregate=book,scope='Research pilot, fixed 25 C atmosphere, original rigid still-air model; no physical calibration claim.')

def run_ensemble(submission,output,*,kit_root=None,include_extra=True,timeout_s=3600):
    submission=Path(submission).resolve();output=Path(output).resolve();kit=Path(kit_root or DEFAULT_KIT).resolve()
    if not math.isfinite(timeout_s)or timeout_s<=0:raise ValueError('timeout must be finite and positive')
    if output==kit or output.is_relative_to(kit):raise ValueError('Output must be outside the original trusted kit')
    if output.exists():raise ValueError('Use a new output directory; prior evidence is preserved')
    _check_manifest(kit);source_fingerprint,_=_tree(kit);output.mkdir(parents=True)
    snapshot=output/'submission-snapshot';snapshot.mkdir();_snapshot_file(submission/'design.json',snapshot/'design.json')
    if include_extra and(submission/'extra.json').exists():_snapshot_file(submission/'extra.json',snapshot/'extra.json')
    metadata=_call_worker('plan',dict(kit=str(kit),submission=str(snapshot),include_extra=include_extra),output/'planning',min(timeout_s,600))
    if not metadata.get('success'):raise ValueError('Input planning failed; inspect planning worker receipt')
    plan=metadata['plan'];launches=[dict(id=row['launch_id'],role='main'if i==0 else'extra',tilts=TILTS)for i,row in enumerate(plan['trials'])]
    schedule=dict(design_id=plan['design_identity']['design_id'],settings=[dict(id=name,launches=copy.deepcopy(launches))for name,_ in SETTINGS])
    record=dict(schedule=schedule,badge_ids=metadata['badge_ids'],pilot_ids=metadata['pilot_ids'],stability_ids=list(STABILITY_IDS),source_kit_fingerprint=source_fingerprint,input_plan=plan)
    _write(output/'run-plan.json',record);registry=[];reader=_load_local('read_trials')
    for name,delta in SETTINGS:
        destination=output/'settings'/name/'kit';destination.parent.mkdir(parents=True)
        copied=_prepare_setting(kit,destination,delta);description=reader.describe_setting(destination)
        air=description['setting_definition']['atmosphere']['actual_values']
        if abs(air['temperature']-298.15)>1e-7 or abs(air['pressure']-101325)>1e-5:raise ValueError('Expected 25 C at 101325 Pa')
        setting=dict(id=name,kit_path=str(destination.relative_to(output)),**copied,**description);registry.append(setting);_write(output/'settings.json',registry)
        for row in plan['trials']:
            folder=destination.parent/'launches'/row['launch_id'];candidate=folder/'submission';candidate.mkdir(parents=True);_write(candidate/'design.json',row['submission'])
            _call_worker('judge',dict(kit=str(destination),submission=str(candidate),work=str(folder/'work')),folder,timeout_s)
    result=aggregate_existing(output)
    if _tree(kit)[0]!=source_fingerprint:raise RuntimeError('Original trusted kit changed during the run')
    _write(output/'result.json',result)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('submission',nargs='?',type=Path);parser.add_argument('--output',type=Path);parser.add_argument('--kit',type=Path,default=DEFAULT_KIT);parser.add_argument('--main-only',action='store_true');parser.add_argument('--timeout',type=float,default=3600,help='Wall seconds per isolated judge call, including its three tilts');parser.add_argument('--aggregate-existing',type=Path,help='Recheck only evaluator-owned evidence; never accept participant run archives');parser.add_argument('--worker',choices=['plan','judge'],help=argparse.SUPPRESS);args=parser.parse_args()
    try:
        if args.worker:
            result=_worker(args.worker,json.load(sys.stdin));print(json.dumps(result,ensure_ascii=False,allow_nan=False));return 0 if result.get('success')else 4
        if args.aggregate_existing:result=aggregate_existing(args.aggregate_existing)
        else:
            if args.submission is None or args.output is None:parser.error('submission and --output are required')
            result=run_ensemble(args.submission,args.output,kit_root=args.kit,include_extra=not args.main_only,timeout_s=args.timeout)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False));return 0 if result['status']=='complete-evaluator-replay'else 4
    except Exception as exc:
        print(json.dumps(dict(status='unresolved',official_score=False,reason=type(exc).__name__+': '+str(exc)),ensure_ascii=False));return 4
if __name__=='__main__':raise SystemExit(main())
