"""Describe visible centre-of-mass path shapes, not body attitude or flight quality.

Input is the DEMO payload trial: states=[t, north, east, down, qx,qy,qz,qw].
Coordinates are metres and seconds. Tags concern only the saved prefix, including
an unresolved flight. Closed projected paths suppress arch labels. Loop awards belong to stunt_events,
while these deliberately conservative geometric rules are UI descriptors,
not a physics validation or an optimum-design score.
"""
import math

SIMPLIFY_M = 0.025
ARCH_HEIGHT_M = 0.15
MIN_DURATION_S = 0.15
# An S must have two visible lobes, both in absolute metres and relative scale.
S_MIN_CHORD_M = 1.0
S_MIN_LOBE_M = 0.20
S_MIN_LOBE_FRACTION = 0.08
S_MIN_BEND_DEG = 45.
S_MAX_BEND_DEG = 140.
S_MAX_NET_TURN_DEG = 35.
S_MAX_BACKTRACK_FRACTION = 0.05
S_MIN_LOBE_SEPARATION_FRACTION = 0.25


def _distance(a, b):
    return math.hypot(a[1]-b[1], a[2]-b[2])


def _simplify(points, tolerance=SIMPLIFY_M):
    """Iterative Ramer-Douglas-Peucker; retain original times at vertices."""
    if len(points) < 3:
        return points[:]
    keep={0,len(points)-1}; stack=[(0,len(points)-1)]
    while stack:
        first,last=stack.pop();a,b=points[first],points[last]
        dx,dy=b[1]-a[1],b[2]-a[2];den=dx*dx+dy*dy
        maximum,index=0.,None
        for i in range(first+1,last):
            p=points[i]
            f=max(0.,min(1.,((p[1]-a[1])*dx+(p[2]-a[2])*dy)/den)) if den else 0.
            error=math.hypot(p[1]-a[1]-f*dx,p[2]-a[2]-f*dy)
            if error>maximum:maximum,index=error,i
        if maximum>tolerance:
            keep.add(index);stack.extend([(first,index),(index,last)])
    return [points[i]for i in sorted(keep)]


def _turns(points):
    result=[]
    for i in range(1,len(points)-1):
        a,b,c=points[i-1:i+2]
        u=(b[1]-a[1],b[2]-a[2]);v=(c[1]-b[1],c[2]-b[2])
        result.append((i,math.atan2(u[0]*v[1]-u[1]*v[0],u[0]*v[0]+u[1]*v[1])))
    return result


def _has_closed_excursion(points):
    """Exclude closed side-view excursions without issuing a circle award.

    This includes flattened ellipses which the old decorative circle rule did
    not recognize. An ordinary forward-moving arch remains open.
    """
    p=_simplify(points);turns=dict(_turns(p))
    for start in range(len(p)-3):
        signed=absolute=length=0.
        xmin=xmax=p[start][1];ymin=ymax=p[start][2]
        for end in range(start+1,len(p)):
            length+=_distance(p[end-1],p[end])
            if end>=start+2:
                angle=turns.get(end-1,0.);signed+=angle;absolute+=abs(angle)
            xmin=min(xmin,p[end][1]);xmax=max(xmax,p[end][1])
            ymin=min(ymin,p[end][2]);ymax=max(ymax,p[end][2])
            if end-start<3 or p[end][0]-p[start][0]<MIN_DURATION_S:continue
            if xmax-xmin<.5 or ymax-ymin<ARCH_HEIGHT_M:continue
            diagonal=math.hypot(xmax-xmin,ymax-ymin)
            if (_distance(p[start],p[end])<=.2*diagonal
                and length>=1.65*diagonal
                and abs(signed)>=math.radians(150)
                and abs(signed)>=.7*absolute):return True
    return False


def _arches(points):
    """Hysteresis on height rejects reversals smaller than 15 cm."""
    if len(points)<3:return []
    initial=extreme=points[0];direction=0;peaks=[];last_valley=initial
    for point in points[1:]:
        h=point[2]
        if direction==0:
            if h-initial[2]>=ARCH_HEIGHT_M:direction=1;extreme=point
            elif initial[2]-h>=ARCH_HEIGHT_M:direction=-1;extreme=point
        elif direction>0:
            if h>extreme[2]:extreme=point
            elif extreme[2]-h>=ARCH_HEIGHT_M:
                if extreme[2]-last_valley[2]>=ARCH_HEIGHT_M:
                    # Require actual travel in the side view, not a vertical bob.
                    left=[p for p in points if last_valley[0]<=p[0]<=point[0]]
                    width=max(p[1]for p in left)-min(p[1]for p in left)
                    if width>=.5:
                        peaks.append((extreme,point))
                direction=-1;extreme=point
        else:
            if h<extreme[2]:extreme=point
            elif h-extreme[2]>=ARCH_HEIGHT_M:
                last_valley=extreme;direction=1;extreme=point
    if len(peaks)==1:
        return [dict(kind='Single arch',time_s=peaks[0][1][0],value=1,unit='count',view='side')]
    if len(peaks)>=2:
        return [dict(kind='Wave',time_s=peaks[1][1][0],value=1,unit='count',view='side')]
    return []


def _s_shapes(points):
    p=_simplify(points,.035);runs=[]
    for index,angle in _turns(p):
        if abs(angle)<math.radians(3):continue
        sign=1 if angle>0 else -1
        if runs and runs[-1]['sign']==sign:
            runs[-1]['angle']+=angle;runs[-1]['last']=index
        else:runs.append(dict(sign=sign,angle=angle,first=index,last=index))
    found=[];last_end=-1
    for a,b in zip(runs,runs[1:]):
        if min(abs(a['angle']),abs(b['angle']))<math.radians(S_MIN_BEND_DEG):continue
        if max(abs(a['angle']),abs(b['angle']))>math.radians(S_MAX_BEND_DEG):continue
        if abs(a['angle']+b['angle'])>math.radians(S_MAX_NET_TURN_DEG):continue
        first,last=max(0,a['first']-1),min(len(p)-1,b['last']+1)
        if first<=last_end:continue
        sub=p[first:last+1];chord=_distance(sub[0],sub[-1]);length=sum(_distance(u,v)for u,v in zip(sub,sub[1:]))
        if chord<S_MIN_CHORD_M or chord<.625*length or sub[-1][0]-sub[0][0]<MIN_DURATION_S:continue
        dx,dy=sub[-1][1]-sub[0][1],sub[-1][2]-sub[0][2]
        offsets=[(dx*(q[2]-sub[0][2])-dy*(q[1]-sub[0][1]))/chord for q in sub]
        positive=max(offsets);negative=-min(offsets)
        required=max(S_MIN_LOBE_M,S_MIN_LOBE_FRACTION*chord)
        if min(positive,negative)<required:continue
        progress=[(dx*(q[1]-sub[0][1])+dy*(q[2]-sub[0][2]))/chord for q in sub]
        backtrack=sum(max(0.,u-v)for u,v in zip(progress,progress[1:]))/chord
        if backtrack>S_MAX_BACKTRACK_FRACTION:continue
        separation=abs(progress[offsets.index(positive)]-progress[offsets.index(-negative)])/chord
        if separation<S_MIN_LOBE_SEPARATION_FRACTION:continue
        found.append(dict(kind='S-shaped flight',time_s=sub[-1][0],value=1,unit='count',view='top',
                          chord_m=chord,lobe_positive_m=positive,lobe_negative_m=negative,
                          minimum_lobe_fraction=min(positive,negative)/chord,
                          bend_angles_deg=[math.degrees(a['angle']),math.degrees(b['angle'])],
                          backtrack_fraction=backtrack,lobe_separation_fraction=separation));last_end=last
    return found


def events(trial):
    """Return conservative projected-path events in chronological order.

    Does not mutate trial. Invalid/nonfinite samples and non-increasing times are
    rejected as a whole so gaps cannot be silently bridged into fictional shapes.
    """
    states=trial.get('states',[]) if isinstance(trial,dict) else []
    if not isinstance(states,(list,tuple)) or len(states)<5:return []
    try:
        rows=[tuple(float(v)for v in s[:4])for s in states]
        if any(len(s)!=4 or not all(math.isfinite(v)for v in s)for s in rows):return []
        if any(b[0]<=a[0]for a,b in zip(rows,rows[1:])):return []
    except (TypeError,ValueError,OverflowError):return []
    if rows[-1][0]-rows[0][0]<MIN_DURATION_S:return []
    side=[(s[0],s[1],-s[3])for s in rows]
    top=[(s[0],s[1],s[2])for s in rows]
    arches=[] if _has_closed_excursion(side) else _arches(side)
    return sorted(arches+_s_shapes(top),key=lambda e:(e['time_s'],e['view'],e['kind']))
