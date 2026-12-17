"""Strict non-coplanar final-sheet crossing checks for replayed convex cells.

This only detects a segment inside both convex cell interiors. Coincident sheets,
shared crease edges, tangency, finite thickness and the swept motion are outside
this check. No triangle submitted by the candidate is used here.
"""
import numpy as np

def _plane_section(triangle,distances,direction,anchor):
    points=[]
    for i in range(len(triangle)):
        j=(i+1)%len(triangle);a=distances[i];b=distances[j]
        if a==0:points.append(triangle[i])
        if (a<0<b)or(b<0<a):points.append(triangle[i]+a/(a-b)*(triangle[j]-triangle[i]))
    if len(points)<2:return None
    points=np.asarray(points);ts=(points-anchor)@direction
    lo=int(np.argmin(ts));hi=int(np.argmax(ts))
    return float(ts[lo]),float(ts[hi]),points[lo],points[hi]

def find_transverse_intersections(pieces,*,limit=16,tolerance=1e-9):
    """Return strict interior crossing witnesses, ignoring coplanar contacts.

    Every replay cell is convex and affine-isometric. A proper crossing requires vertices strictly on both sides
    of the other's plane and a positive common open section interval. The same
    world-coordinate tolerance as seam checks is used for both conditions.
    """
    cells=[];owners=[];normals=[]
    for owner,piece in enumerate(pieces):
        xyz=np.asarray(piece['xyz'],float)
        cross=np.cross(xyz[1:-1]-xyz[0],xyz[2:]-xyz[0])
        lengths=np.linalg.norm(cross,axis=1);best=int(np.argmax(lengths))
        diameter=float(np.max(np.linalg.norm(xyz[:,None]-xyz[None,:],axis=2)))
        if lengths[best]<=tolerance*diameter:continue
        cells.append(xyz);owners.append(owner);normals.append(cross[best]/lengths[best])
    if len(cells)<2:return []
    owners=np.asarray(owners);normals=np.asarray(normals)
    low=np.asarray([t.min(axis=0)for t in cells]);high=np.asarray([t.max(axis=0)for t in cells]);witnesses=[]
    for i in range(len(cells)-1):
        ids=np.flatnonzero((np.arange(len(cells))>i)&(owners!=owners[i])&
                           np.all(high>=low[i]-tolerance,axis=1)&np.all(low<=high[i]+tolerance,axis=1))
        if not len(ids):continue
        for j in ids:
            j=int(j)
            db=(cells[j]-cells[i][0])@normals[i]
            da=(cells[i]-cells[j][0])@normals[j]
            if not (db.min()<-tolerance and db.max()>tolerance and da.min()<-tolerance and da.max()>tolerance):continue
            direction=np.cross(normals[i],normals[j]);length=np.linalg.norm(direction)
            if length==0:continue
            direction/=length;anchor=cells[i][0]
            section_a=_plane_section(cells[i],da,direction,anchor)
            section_b=_plane_section(cells[j],db,direction,anchor)
            if section_a is None or section_b is None:continue
            lo=max(section_a[0],section_b[0]);hi=min(section_a[1],section_b[1])
            if hi-lo<=2*tolerance:continue
            midpoint=(lo+hi)/2
            s=(midpoint-section_a[0])/(section_a[1]-section_a[0])
            point=section_a[2]+s*(section_a[3]-section_a[2])
            witnesses.append(dict(cell_pair=[int(owners[i]),int(owners[j])],region_pair=[pieces[int(owners[i])]['id'],pieces[int(owners[j])]['id']],
                                  intersection_length_m=float(hi-lo),point_m=point.tolist()))
            if len(witnesses)>=limit:return witnesses
    return witnesses

def check_no_transverse_intersections(pieces,*,tolerance=1e-9):
    witnesses=find_transverse_intersections(pieces,limit=1,tolerance=tolerance)
    if witnesses:
        pair=witnesses[0]['cell_pair']
        raise ValueError(f'final paper surfaces cross transversely (replayed material regions {pair[0]} and {pair[1]})')
    return {'strict_final_transverse_crossing_detected':False,
            'tolerance_m':tolerance,
            'scope':'open-interior transverse intersections of non-coplanar replayed convex material cells',
            'remaining_collision_checks':['coplanar layer order and thickness','tangential or edge contacts','continuous folding motion','features or intersections below declared geometric tolerance']}
