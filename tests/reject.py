"""Run from the unpacked organizer package with Python 3.12 and the kit dependencies."""
from pathlib import Path
import json,sys,subprocess,zipfile,tempfile,hashlib,concurrent.futures
def check(case):
    key,change=case
    obj=json.loads(raw)
    change(obj)
    sub=root/key/'submission';sub.mkdir(parents=True)
    (sub/'design.json').write_text(json.dumps(obj))
    out=sub.parent/'results'
    p=subprocess.run([sys.executable,'-I',str(root/'ensemble/run_ensemble.py'),str(sub),'--kit',str(root/'baseline'),'--output',str(out)],capture_output=True,text=True,timeout=100)
    verdict=json.loads(p.stdout.splitlines()[-1])
    worker=json.loads((out/'planning/worker-result.json').read_text())
    assert p.returncode==4 and verdict['status']=='unresolved' and worker['status']=='unresolved' and worker.get('reason') and not worker.get('success') and not (out/'run-plan.json').exists(),key
    return dict(case=key,cli=verdict['status'],worker=worker.get('reason',''),score=None)
cases={
 'overspeed':lambda d:d['launch'].update(speed_m_s=40.01),
 'initial-spin':lambda d:d['launch'].update(angular_velocity_body_rad_s=[1,0,0]),
 'invented-density':lambda d:d.update(areal_mass_kg_m2=.001),
 'self-reported-score':lambda d:d.update(score=1234),
 'outside-sheet':lambda d:d['final_material_map']['material_uv_m'][0].__setitem__(0,.25),
 'moved-vertex':lambda d:d['final_material_map']['spatial_xyz_m'][0].__setitem__(1,.24),
 'missing-final-fold':lambda d:d['operations'].pop(),
 'duplicate-triangle':lambda d:d['final_material_map']['triangles'].append(d['final_material_map']['triangles'][0])}
if __name__=='__main__':
 kit=Path(sys.argv[1])
 assert hashlib.sha256(kit.read_bytes()).hexdigest()=='8c9de42da519a6783a73b4854da99001770d624a9545f96750a649f384f06e1f'
 with tempfile.TemporaryDirectory()as tmp:
    root=Path(tmp)
    with zipfile.ZipFile(kit) as z:z.extractall(root)
    raw=(root/'baseline/files/examples/basic-30/design.json').read_text()
    with concurrent.futures.ThreadPoolExecutor(3) as pool:print(json.dumps(list(pool.map(check,cases.items())),indent=2))
