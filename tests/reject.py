"""Run with the pinned evaluator environment from the project root."""
from pathlib import Path
import concurrent.futures,json,sys,subprocess,tempfile
kit=Path(__file__).resolve().parents[1]/'kit'
def check(case):
    key,change=case
    obj=json.loads(raw)
    change(obj)
    design=root/(key+'.json')
    design.write_text(json.dumps(obj))
    proc=subprocess.run([sys.executable,'-I',str(kit/'validate.py'),str(design)],capture_output=True,text=True,timeout=100)
    assert proc.returncode==2 and json.loads(proc.stdout)['status']=='invalid-input',key
    return key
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
    with tempfile.TemporaryDirectory()as tmp:
        root=Path(tmp)
        raw=(kit/'examples/stable.json').read_text()
        good=subprocess.run([sys.executable,'-I',str(kit/'validate.py'),str(kit/'examples/stable.json')],check=True,capture_output=True,text=True)
        assert json.loads(good.stdout)['status']=='input-replay-verified'
        with concurrent.futures.ThreadPoolExecutor(3)as pool:print('Rejected',list(pool.map(check,cases.items())))
