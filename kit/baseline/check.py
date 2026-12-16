"""Local OPB-compatible research checker. Run python -I check.py submission."""
import hashlib, json, math, os, stat, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT/'check_data'
PAPER = RUNTIME/'paper-a4'

def stage(src,dst):
    if not stat.S_ISREG(src.lstat().st_mode):
        raise ValueError('Expected regular file: '+src.name)
    with os.fdopen(os.open(src,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW),'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError('Regular file required')
        raw=stream.read(4_000_001)
    if len(raw)>4_000_000:
        raise ValueError('File exceeds 4 MB: '+src.name)
    dst.write_bytes(raw)

def judge(sub,work):
    if not stat.S_ISDIR(sub.lstat().st_mode):
        raise ValueError('Provide a submission directory')
    design=work/'design.json'
    stage(sub/'design.json',design)
    extra=None
    if os.path.lexists(sub/'extra.json'):
        extra=work/'extra.json'
        stage(sub/'extra.json',extra)
    sys.path[:0]=[str(PAPER),str(RUNTIME)]
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
        os.environ[key]='1'
    os.environ['MPLCONFIGDIR']=str(work/'mpl')
    os.environ['MPLBACKEND']='Agg'
    import bonus_batch, medal_rules, triplicate, continuous_guard
    document,_ = triplicate.load_design(design)
    guard = continuous_guard.check(document)
    out=work/'runs'
    summary,code=bonus_batch.run(design,out,extra)
    if code:
        return dict(status=summary['main_status'] if summary['main_status']!='completed-exploratory-assessment' else 'incomplete-bonus',
                    message='Replay incomplete. No score assigned.',flights=summary['flights'])
    distance=summary['main_mean_m']
    if not math.isfinite(distance) or distance<0:raise RuntimeError('Invalid mean')
    results={}
    for i,row in enumerate(summary['flights']):
        receipt=json.loads((out/f'achievement-{i}.json').read_text())
        if set(p['kind'] for p in receipt['projects'])!=set(medal_rules.RULES):
            raise RuntimeError('Challenge list mismatch')
        for p in receipt['projects']:
            results.setdefault(p['kind'],[]).append(dict(status=p['status'],target_met=p['target_met'],events=[{k:e[k] for k in ('time_s','value','unit')} for e in p['events']]))
    trials=json.loads((out/'main/triplicate/result.json').read_text())['trials']
    badges=summary['challenge_badges']
    return dict(valid=True,status='completed-research-replay',score=distance,
                model='uv-connected-symmetric-minturn-v1',
                fold_screen=guard,
                message=f'{distance:.6f} m mean over three releases. {len(badges)} simulation badges.',
                distances_m=[r['distance_m'] for r in trials],design_id=summary['design_id'],
                release_ids=[f['launch_id'] for f in summary['flights']],challenges=results,
                pilot_only=sorted(medal_rules.PILOT),badges=badges,best=summary['best'],
                checker_id=hashlib.sha256((RUNTIME/'manifest.json').read_bytes()).hexdigest())

if __name__=='__main__':
    verdict=dict(valid=False,level=None,milestone=None,score=None,official_score=False)
    try:
        if len(sys.argv)!=2:raise ValueError('Usage: python -I check.py submission')
        with tempfile.TemporaryDirectory(prefix='a4-judge-') as wd:
            verdict.update(judge(Path(sys.argv[1]),Path(wd)))
    except (ValueError,KeyError,IndexError,TypeError,OverflowError,FileNotFoundError,UnicodeError) as exc:
        verdict.update(status='invalid-input',message=str(exc)[:350])
    except Exception as exc:
        verdict.update(status='unresolved',message=(type(exc).__name__+' '+str(exc))[:350])
    print(json.dumps(verdict,ensure_ascii=True,allow_nan=False))
