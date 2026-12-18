"""Verify that the published scores, inputs, source kit and download agree."""
from pathlib import Path
import hashlib,json,zipfile,math
root=Path(__file__).resolve().parents[1]
site=root/'docs'
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
data=json.loads((site/'results.json').read_text())
assert data['version']=='1.0' and not data['intake'] and not data['partial']
pack=site/'paper-airplanes-v1.0.zip'
assert digest(pack)==data['competition_kit_sha256']
with zipfile.ZipFile(pack)as z:
    for f in z.namelist():
        assert z.read(f)==(root/'kit'/f).read_bytes(),f
assert (root/'PROBLEM.md').read_bytes()==(site/'problem.md').read_bytes()
records=data['records']
assert len(records)==15 and len({r['cover'] for r in records.values()})==9
for key,r in records.items():
    assert digest(site/'inputs'/(key+'.json'))==r['input_sha256']
    assert len(r['distances'])==len(r['draws'])==len(r['durations'])==5
    assert all(0<t<=100 for t in r['durations'])
    assert abs(math.fsum(r['distances'])/5-r['score'])<1e-9
    for name,d in r['details'].items():
        hits=[t['trial'] for t in d['trials'] if t['target_met']]
        assert hits==d['hit_trials']
        assert (name in r['badges'])==d['awarded']==(not d['pilot'] and len(hits)>=(5 if d['stability_required'] else 1))
print('Verified v1.0 kit, 9 designs, 15 settings and 75 reference flights.')
