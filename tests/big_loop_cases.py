import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import numpy as np
from big_loop import measure,width,fit
from shapely.geometry import Polygon

def run(q,yaw=0,count=1):
    x,h=np.array(q).T
    t=np.arange(len(x),dtype=float)
    pos=np.column_stack([x*np.cos(yaw),x*np.sin(yaw),-h])
    return measure(t,pos,[(k*(len(t)-1)/count,(k+1)*(len(t)-1)/count)for k in range(count)])

def ellipse(d,e,tilt=0):
    a=np.linspace(0,np.pi*2,129)
    q=np.array([d*np.cos(a),e*np.sin(a)]).T*.5
    q[-1]=q[0]
    return q@np.array([[np.cos(tilt),np.sin(tilt)],[-np.sin(tilt),np.cos(tilt)]])

for yaw in (0,.6,1.5707963267948966,2.41):
    e=run(ellipse(.39,.29,.7),yaw)
    assert len(e)==1 and e[0]['big'] and abs(e[0]['width_m']-.29)<.001
    assert not run(ellipse(.55,.08,.78),yaw)[0]['big']
    assert not run(ellipse(.4,.4)[:-5],yaw)
    for d in [.19999,.2,.20001]:
        box=[[0,0],[.5,0],[.5,d],[0,d],[0,0]]
        assert run(box,yaw)[0]['big']==(d>.2)
    q=ellipse(.4,.4)
    assert len(run(np.vstack([q,q[1:]]),yaw,2))==2
    assert not run([[-10,-10],[0,0],[.08,0],[.08,.08],[0,.08],[0,0],[.01,-2]],yaw)[0]['big']
for i in range(100):
    p=np.random.default_rng(i).normal(size=(50,2))
    h=np.array(Polygon(p).convex_hull.exterior.coords)
    normals=np.diff(h,axis=0)[:,::-1]*[-1,1]
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    assert abs(width(p)-np.ptp(h@normals.T,axis=0).min())<1e-10
print('Four azimuths, flat/open/closed loops, entry tails, double loops, threshold and 100 caliper comparisons passed.')
