"""Simulated leaderboard changes stay in memory and are never published."""
from pathlib import Path
import json,sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from tools.leaderboard import records,render
data=json.loads((root/'docs/results.json').read_text())
ref=records(data,[])
assert len(ref)==10 and ref[0][0]>ref[1][0] and ref[2][0]>ref[3][0]
example=dict(issue=1,name='Test #01',author='test',verified=True,speed=15,elevation=20,pitch=15,
             distances=[108,109,110,111,112],input_sha256='0'*64,shape_check='eligible',kit_sha256=data['competition_kit_sha256'],
             model_validity={'mean_outside_validity_fraction':0.0})
new=records(data,[example])
assert len(new)==10 and new[0][0]==110 and new[1:]==ref[:9]
assert records(data,[dict(example,distances=[1]*5)])==ref
assert records(data,[dict(example,distances=[ref[-1][0]]*5)])==ref
assert records(data,[{k:v for k,v in example.items() if k!='model_validity'}])==ref
assert records(data,[dict(example,model_validity={'mean_outside_validity_fraction':0.51})])==ref
for bad in (dict(shape_check='ineligible'),dict(shape_check='cleared-after-review'),dict(shape_check='held-for-review'),dict(shape_check=None),dict(verified=False),dict(distances=[150]*4),dict(kit_sha256='old'),dict(distances=[float('nan')]*5)):
    try:records(data,[dict(example,**bad)])
    except ValueError:continue
    raise AssertionError(bad)
assert render(ref).count('[Replay]')==10
tie=render(records(data,[dict(example,distances=[ref[0][0]-.049]*5)])).splitlines()
assert tie[2].startswith('| 🥇 |') and tie[3].startswith('| 🥇 |') and tie[4].startswith('| 🥉 |')
apart=render(records(data,[dict(example,distances=[ref[0][0]-.051]*5)])).splitlines()
assert apart[3].startswith('| 🥈 |')
print('Top 10, new leader, cutoff, ties, ineligible, incomplete and unverified records passed.')

assert 'docs/inputs/' not in render(ref)
assert render(ref).count('.pdf)') == 10
for cover in {r['cover'] for r in data['records'].values()}:
    guide=root/'assets/guides'/f'{cover}.pdf'
    assert guide.read_bytes().startswith(b'%PDF-'), guide
print('All reference guides are present and leaderboard links point to PDFs.')
