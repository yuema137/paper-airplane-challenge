"""v1.0 regression: coplanar triangles with opposite roundoff normals form one plane.

At exactly 45 degrees the old largest-component sign rule could give two
coplanar triangles opposite normals and put them in two plane groups, so their
shared footprint was counted twice (37.25 mm2 in a V-Wing wingtip test).
Run in the kit environment: python tests/coplanar_grouping.py
"""
import sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'kit/runtime/baseline/check_data/round2/multisection-pilot'))
from surfaces import planar_groups

def old_planar_groups(xyz,faces):
    groups=[]
    for face in faces:
        t=xyz[face];n=np.cross(t[1]-t[0],t[2]-t[0]);n/=np.linalg.norm(n)
        if n[np.argmax(abs(n))]<0:n=-n
        d=float(n@t[0]);match=next((g for g in groups if np.linalg.norm(g['n']-n)<1e-8 and abs(g['d']-d)<1e-8),None)
        if match is None:match=dict(n=n,d=d,triangles=[]);groups.append(match)
        match['triangles'].append(t)
    return groups

# Plane through the origin with normal (0, 1, -1)/sqrt(2): its two largest
# components tie in magnitude with opposite signs. A sub-1e-12 tilt decides
# which one roundoff makes larger, and hence which sign the old rule chose.
found=False
for eps in (1e-13,3e-13,1e-12):
    a=np.array([0.,.05,.05]);b=np.array([.04,.05,.05]);c=np.array([0.,.06,.06+eps]);d=np.array([.04,.06,.06-eps])
    xyz=np.array([a,b,c,d]);faces=np.array([[0,1,2],[1,3,2]])
    if len(old_planar_groups(xyz,faces))==2:
        found=True
        new=planar_groups(xyz,faces)
        assert len(new)==1 and len(new[0]['triangles'])==2,new
        print(f'eps={eps:g}: old rule split one plane into 2 groups; v1.0 keeps 1')
        break
assert found,'synthetic tie did not reproduce the old split; adjust eps'
# Distinct parallel planes must stay separate; antiparallel coplanar stays merged.
xyz=np.array([[0,0,0],[1,0,0],[0,1,0],[0,0,1e-6],[1,0,1e-6],[0,1,1e-6]],float)
assert len(planar_groups(xyz,np.array([[0,1,2],[3,4,5]])))==2
assert len(planar_groups(xyz,np.array([[0,1,2],[0,2,1]])))==1
print('coplanar grouping controls passed')
