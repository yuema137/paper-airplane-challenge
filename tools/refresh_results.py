"""Rebuild docs/results.json from fresh evaluate.py outputs of the current kit.

    python tools/refresh_results.py OUTPUT_ROOT

OUTPUT_ROOT/<key>/ must be an evaluate.py result folder for docs/inputs/<key>.json.
Draws, inputs and covers are kept; distances, durations, score, awards,
validity and the kit digest are replaced. v0.1 numbers are not kept.
"""
from pathlib import Path
import csv,hashlib,json,math,sys
ROOT=Path(__file__).resolve().parents[1]

def main(out):
    out=Path(out);path=ROOT/'docs/results.json';data=json.loads(path.read_text())
    version=json.loads((ROOT/'kit/BINDING.json').read_text())['version'].split('-v')[-1]
    pack=ROOT/'docs'/f'paper-airplanes-v{version}.zip';frames=0
    for key,r in data['records'].items():
        run=out/key;res=json.loads((run/'result.json').read_text())
        if res['status']!='complete':raise ValueError(key+': '+res['status'])
        if hashlib.sha256((ROOT/'docs/inputs'/(key+'.json')).read_bytes()).hexdigest()!=res['source_sha256']:raise ValueError(key+': input mismatch')
        awards=json.loads((run/'awards.json').read_text())
        durations=[];draws=[]
        for i in range(1,6):
            prof=json.loads((run/'trials'/str(i)/'profile.json').read_text());durations.append(prof['flight_time_s'])
            draw=json.loads((run/'trials'/str(i)/'draw.json').read_text())['noise'];draws.append(draw)
            with (run/'trials'/str(i)/'flight/trajectory.csv').open()as f:frames+=sum(1 for _ in f)-1
        if draws!=r['draws']:raise ValueError(key+': release draws differ')
        r.update(distances=res['distances_m'],durations=durations,score=res['score_m'],details=awards['projects'],
                 badges=awards['awarded'],model_validity=res['model_validity'],advisory=res['advisory'])
        r.pop('review_hold',None)
        assert abs(math.fsum(r['distances'])/5-r['score'])<1e-9
    data.update(version=version,competition_kit_sha256=hashlib.sha256(pack.read_bytes()).hexdigest(),
                reference_kit_sha256=hashlib.sha256(pack.read_bytes()).hexdigest(),full_saved_frame_count=frames,
                maximum_flight_time_s=100,
                reference_note=f'All reference flights were rerun with evaluator v{version} (stack-aware drag, yawed-wing aspect ratio, orientation-independent plane grouping). v0.1 scores are not comparable.')
    for k in ('reference_horizon_s','rechecked_at_100s'):data.pop(k,None)
    path.write_text(json.dumps(data,indent=2)+'\n')
    return {k:r['score']for k,r in data['records'].items()}

if __name__=='__main__':print(json.dumps(main(sys.argv[1]),indent=2))
