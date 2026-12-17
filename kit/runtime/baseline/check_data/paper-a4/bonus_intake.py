"""One verified design and at most three distinct launch states for bonus trials.

This module prepares inputs. It awards no bonus and performs no flight. The
caller retains one returned design_identity while evaluating its unique trials.
There is deliberately no cross-submission budget ledger.
"""
import argparse,copy,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'submission'),str(ROOT)]
import verify_submission as checker
from launch_rules import validate_launch,parse_launch_json_float
from paper_mass_controls import layer_properties

MAX_EXPERIMENTS=3
IDENTITY_SCHEME='verified-material-map-and-operations-v1'

def _canonical_bytes(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('utf-8')

def _hash(value):return hashlib.sha256(_canonical_bytes(value)).hexdigest()

def _clean(value,*,numeric_float=False):
    if isinstance(value,dict):return {k:_clean(v,numeric_float=numeric_float)for k,v in value.items()}
    if isinstance(value,list):return [_clean(v,numeric_float=numeric_float)for v in value]
    if type(value)in(int,float):
        if value==0:return 0. if numeric_float or isinstance(value,float)else 0
        return float(value)if numeric_float else value
    return value

def _identity(design,verified):
    geometry=verified['evaluator_geometry']
    properties=layer_properties(geometry['material_uv_m'],geometry['spatial_xyz_m'],geometry['triangles'],.080,110e-6)
    geometry_sha=_hash(geometry)
    normalized_geometry_sha=_hash(_clean(geometry))
    operations_sha=_hash(_clean(design['operations'],numeric_float=True))
    definition=dict(scheme=IDENTITY_SCHEME,canonical_geometry_sha256=normalized_geometry_sha,
                    operations_sha256=operations_sha,areal_density_kg_m2=.080,thickness_m=110e-6)
    return {**definition,'design_id':_hash(definition),'evaluator_geometry_sha256':geometry_sha,
            'material_area_m2':float(properties['material_area_m2']),
            'mass_kg':float(properties['mass_kg'])}

def _normalized_launch(raw):
    checked=validate_launch(copy.deepcopy(raw))
    q=[float(x)for x in checked['attitude_quaternion_wxyz']]
    first=next(x for x in q if x!=0)
    if first<0:q=[-x for x in q]
    launch=_clean(dict(speed_m_s=checked['speed_m_s'],elevation_deg=checked['elevation_deg'],
                       attitude_quaternion_wxyz=q,angular_velocity_body_rad_s=[0.,0.,0.]))
    return launch,_hash(launch)

def prepare(design,launches=None):
    """Return deduplicated standard inputs from one verified source design.

    An omitted launch list uses the design's own launch. An explicit list replaces
    it. Duplicate aliases do not create experiments. The three-experiment budget
    counts distinct normalized launch states, including quaternion sign aliases.
    """
    if not isinstance(design,dict):raise ValueError('bonus intake requires one standard design object')
    original=copy.deepcopy(design)
    verified=checker.verify(original)
    identity=_identity(original,verified)
    requested=[original['launch']]if launches is None else launches
    if not isinstance(requested,list)or not requested:raise ValueError('launches must be a nonempty list')
    unique={};trials=[];duplicates=[]
    for index,raw in enumerate(requested,1):
        launch,key=_normalized_launch(raw)
        if key in unique:
            duplicates.append(dict(request_index=index,duplicate_of=unique[key],launch_id=key))
            continue
        if len(trials)>=MAX_EXPERIMENTS:raise ValueError('bonus experiment budget is at most3 distinct launch states')
        number=len(trials)+1;unique[key]=number
        trial=copy.deepcopy(original);trial['launch']=launch
        trials.append(dict(trial_index=number,request_index=index,launch_id=key,launch=launch,
                           submission_canonical_sha256=_hash(trial),submission=trial))
    return dict(status='bonus-inputs-prepared',flight_score=None,bonus_awarded=None,
                design_identity=identity,budget=dict(limit=MAX_EXPERIMENTS,requested=len(requested),
                    unique_experiments=len(trials),duplicates_removed=len(duplicates),scope='this intake only; no cross-submission ledger'),
                deduplication='validated normalized numbers, signed-zero cleanup, q and -q canonicalized, explicit zero spin; no launch rounding',
                trials=trials,duplicates=duplicates)

def verify_trial_identity(design,expected_identity):
    """Reverify an independently executed trial before combining its evidence."""
    verified=checker.verify(copy.deepcopy(design));actual=_identity(design,verified)
    if actual['design_id']!=expected_identity.get('design_id'):
        raise ValueError('bonus trials must use the same verified design and operation sequence')
    return verified

def read_launches(path):
    """Bounded strict JSON list reader, retaining exact decimal speed tokens."""
    with Path(path).open('rb')as stream:raw=stream.read(4_000_001)
    if len(raw)>4_000_000:raise ValueError('launch JSON byte budget')
    text=raw.decode('utf-8');depth=0;quoted=False;escaped=False
    for char in text:
        if quoted:
            if escaped:escaped=False
            elif char=='\\':escaped=True
            elif char=='"':quoted=False
        elif char=='"':quoted=True
        elif char in '[{':
            depth+=1
            if depth>16:raise ValueError('launch JSON nesting budget')
        elif char in ']}':depth-=1
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('duplicate launch JSON key')
            result[key]=value
        return result
    def integer(token):
        if len(token)>16:raise ValueError('launch JSON integer budget')
        return int(token)
    def floating(token):
        if len(token)>40:raise ValueError('launch JSON float budget')
        return parse_launch_json_float(token)
    return json.loads(text,object_pairs_hook=pairs,parse_int=integer,parse_float=floating,
                      parse_constant=lambda token:(_ for _ in ()).throw(ValueError('finite launch JSON numbers required')))

def _write_packet(prepared,output):
    output=Path(output)
    if output.exists()and(not output.is_dir()or any(output.iterdir())):raise ValueError('bonus output directory must be new or empty')
    output.mkdir(parents=True,exist_ok=True)
    files=[]
    for trial in prepared['trials']:
        filename=f'trial-{trial["trial_index"]:02d}.json'
        raw=(json.dumps(trial['submission'],indent=2,ensure_ascii=True,allow_nan=False)+'\n').encode('utf-8')
        with (output/filename).open('xb')as stream:stream.write(raw)
        files.append({k:v for k,v in trial.items()if k!='submission'}|
                     dict(filename=filename,submission_file_sha256=hashlib.sha256(raw).hexdigest()))
    receipt={k:v for k,v in prepared.items()if k!='trials'};receipt['trials']=files
    receipt['intake_source_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with (output/'manifest.json').open('x',encoding='utf-8')as stream:
        json.dump(receipt,stream,indent=2,ensure_ascii=True,allow_nan=False);stream.write('\n')
    return receipt

def write_bundle(design,launches,output):
    return _write_packet(prepare(design,launches),output)

def main(argv=None):
    parser=argparse.ArgumentParser(description='Prepare one verified design with at most3 distinct bonus launch states.')
    parser.add_argument('design',type=Path);parser.add_argument('--launches',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args(argv)
    try:
        design,sha=checker.read(args.design)
        prepared=prepare(design,read_launches(args.launches)if args.launches else None)
        prepared['source_design_file_sha256']=sha
        receipt=_write_packet(prepared,args.output)
    except (ValueError,KeyError,TypeError,IndexError,OSError,OverflowError,RecursionError)as ex:
        print(json.dumps(dict(status='invalid-bonus-input',reason=str(ex)),ensure_ascii=True));return 2
    print(json.dumps(dict(status=receipt['status'],design_id=receipt['design_identity']['design_id'],budget=receipt['budget']),ensure_ascii=True));return 0

if __name__=='__main__':raise SystemExit(main())
