import copy, json, sys
from pathlib import Path
from xml.etree import ElementTree
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from stunts import tally,performances,render_stunts
data=json.loads((root/'docs/results.json').read_text())
rules,board=tally(data,performances(data,[]))
assert len(rules)==18 and sum(d['pilot'] for d in rules.values())==9
assert max(board['Full roll'],key=lambda x:x[0])[:4]==(4,5,1,'basic-30')
t,_,n,k,_=max(board['Inverted flight'],key=lambda x:x[0])
assert round(t,2)==7.74 and n==5 and k=='rapier-v40-e45-p45'
assert not board['Horizontal orbit'] and not board['Vertical loop']
assert max(r[1] for r in board['Clear the fence and land'])==4
row=data['records']['basic-30']
for field in ('awarded','best_trial','hit_count'):
    projects=copy.deepcopy(row['details'])
    projects['Full roll'][field]={'awarded':True,'best_trial':dict(trial=1,value=25),'hit_count':0}[field]
    try:tally(data,[('basic-30',row,projects)])
    except ValueError:continue
    raise AssertionError(field)
grid=render_stunts(data,[]).split('## Medal collection')[1]
assert grid.count('assets/medals/')==19 and 'Big Loop' in grid
for path in (root/'assets/medals').glob('*.svg'):
    assert path.name in grid
    ElementTree.parse(path)
print('18 kit targets and the community bonus, experimental status, single-flight scores and invalid results passed.')
