"""Experimental companion to v0.1. Input: trusted sampled COM positions and turn intervals."""
import math
import numpy as np
from shapely.geometry import Polygon, LineString
from shapely import STRtree

def fit(p):
    """Horizontal direction of the least-squares vertical plane. Integrate over path length."""
    w=np.linalg.norm(np.diff(p,axis=0),axis=1)
    if not w.sum():return None
    w/=w.sum()
    a,b=p[:-1,:2],p[1:,:2]
    m=(a+b)/2
    m=m-w@m
    cov=(m.T*w)@m+(((b-a).T*w)@(b-a))/12
    values,vectors=np.linalg.eigh(cov)
    if values[1]-values[0]<=1e-12*max(values[1],1e-16):return None
    return vectors[:,-1]

def width(q):
    """Rotating calipers, testing every hull-edge normal, lengths in metres."""
    hull=Polygon(q).convex_hull
    if hull.geom_type!='Polygon':return 0.
    h=np.array(hull.exterior.coords)[:-1]
    # Minimum width is attained perpendicular to some hull edge.
    edges=np.roll(h,-1,axis=0)-h
    normals=np.column_stack((-edges[:,1],edges[:,0]))
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    # Advance the antipodal support vertex in the same order as the edges.
    j=0;best=math.inf
    for i,n in enumerate(normals):
        def dist(k):return abs(float((h[k%len(h)]-h[i])@n))
        if i==0:j=int(np.argmax(np.abs((h-h[i])@n)))
        while dist(j+1)>dist(j):j+=1
        best=min(best,dist(j))
    return best

def project(p,u):
    return np.column_stack((p[:,:2]@u,-p[:,2]))

def crossing(p,u,i,j):
    """Recompute both endpoints on the original 3-D segments, without adding a chord."""
    q=project(p[[i,i+1,j,j+1]],u)
    a,b,c,d=q
    matrix=np.column_stack([b-a,c-d])
    if abs(np.linalg.det(matrix))<1e-15:return None
    x,y=np.linalg.solve(matrix,c-a)
    if min(x,y)<-1e-8 or max(x,y)>1+1e-8:return None
    x,y=np.clip([x,y],0,1)
    part=np.vstack([p[i]+x*(p[i+1]-p[i]),p[i+1:j+1],p[j]+y*(p[j+1]-p[j])])
    return part,x,y

def pairs_for(q):
    # Buffer only the bounding-box search to catch endpoint contacts to roundoff.
    seg=[LineString([x,y]) for x,y in zip(q,q[1:])]
    pairs=STRtree(seg).query(seg,predicate='dwithin',distance=1e-11).T
    return sorted((int(i),int(j)) for i,j in pairs if j-i>=3)

def measure(t,p,intervals):
    """Count at most one simple projected loop for each accepted Vertical loop event."""
    t=np.asarray(t,float); p=np.asarray(p,float)
    if p.shape!=(len(t),3) or not np.isfinite(p).all() or not np.isfinite(t).all() or not np.all(np.diff(t)>0):
        raise ValueError('Invalid trajectory')
    p=p-p[0]
    found=[];last=-math.inf
    for start,end in intervals:
        a=max(0,np.searchsorted(t,start,side='right')-1)
        b=min(len(t)-1,np.searchsorted(t,end))
        u=fit(p[a:b+1])
        if u is None:continue
        q=project(p[a:b+1],u)
        pairs=pairs_for(q)
        candidates=[]
        for i,j in pairs:
            if j-i<3:continue
            i+=a;j+=a
            v=u
            for _ in range(24):
                hit=crossing(p,v,i,j)
                if hit is None:
                    # As the plane turns the intersection can move to adjacent
                    # segments. Follow the closest pair and refit to convergence.
                    nearby=pairs_for(project(p[a:b+1],v))
                    if not nearby:break
                    l,r=min(nearby,key=lambda lr:abs(lr[0]+a-i)+abs(lr[1]+a-j))
                    i,j=l+a,r+a
                    hit=crossing(p,v,i,j)
                    if hit is None:break
                part,x,y=hit
                w=fit(part)
                if w is None:break
                if w@v<0:w=-w
                if np.linalg.norm(v-w)<1e-9:
                    first=t[i]+x*(t[i+1]-t[i]);final=t[j]+y*(t[j+1]-t[j])
                    if first<max(last,start)-1e-8 or final>end+1e-8:break
                    loop=project(part,v)
                    if np.linalg.norm(loop[-1]-loop[0])>1e-8:break
                    loop[-1]=loop[0]
                    poly=Polygon(loop)
                    if not poly.is_valid or poly.area<1e-12:break
                    size=width(loop)
                    candidates.append(dict(start=float(first),end=float(final),width_m=size,
                        azimuth_deg=math.degrees(math.atan2(v[1],v[0]))%180,
                        big=round(size,12)>.2,xy=loop.tolist()))
                    break
                v=w
        if candidates:
            best=max(candidates,key=lambda x:x['width_m'])
            found.append(best);last=best['end']
    return found
