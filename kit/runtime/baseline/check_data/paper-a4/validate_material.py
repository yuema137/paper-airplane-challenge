"""Small material-coverage/metric checker for the draft two-frame FOLD subset.

This checks material identity and moments, not collisions, crease thickness,
folding-path reachability, aerodynamics or a completed-flight score.
"""
from fractions import Fraction
from pathlib import Path
import copy,hashlib,json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from paper_mass_controls import layer_properties
from launch_rules import validate_launch


def _remaining_boundary_matches(material,edges,retained_material):
    """Compare oriented material boundary chains, including holes and T-junctions.

    The retained convex cells come from the evaluator's fold/trim replay. Their
    interior edges cancel. All exposed submitted edges must match that chain,
    and every retained exposed edge must also be present in the submission.
    """
    chains=[];reference_area=0.
    for polygon in retained_material:
        u=np.asarray(polygon,dtype=float)
        if u.ndim!=2 or u.shape[1]!=2 or len(u)<3 or not np.all(np.isfinite(u)):
            raise ValueError('invalid evaluator retained material')
        signed=float(np.sum(u[:,0]*np.roll(u[:,1],-1)-u[:,1]*np.roll(u[:,0],-1))/2)
        if signed<=0:raise ValueError('invalid evaluator retained orientation')
        reference_area+=signed
        chains.extend((a,b,1.) for a,b in zip(u,np.roll(u,-1,axis=0)))
    for oriented in edges.values():
        if len(oriented)==1:
            i,j=oriented[0];chains.append((np.asarray(material[i],float),np.asarray(material[j],float),-1.))
    if not chains:raise ValueError('missing retained material boundary')
    starts=np.asarray([a for a,b,w in chains]);ends=np.asarray([b for a,b,w in chains]);weights=np.asarray([w for a,b,w in chains])
    delta=ends-starts;tol=2e-11
    # Every geometric segment sees zero coefficient in the chain difference.
    # This rejects omitted or duplicated material even inside a folded stack.
    for a,b,_ in chains:
        e=b-a;length=float(np.linalg.norm(e))
        if length<=tol:continue
        unit=e/length
        rel0=starts-a;rel1=ends-a
        collinear=(abs(rel0[:,0]*unit[1]-rel0[:,1]*unit[0])<=tol)&(abs(rel1[:,0]*unit[1]-rel1[:,1]*unit[0])<=tol)
        t0=rel0@unit;t1=rel1@unit
        lo=np.maximum(np.minimum(t0,t1),0.);hi=np.minimum(np.maximum(t0,t1),length)
        ids=np.flatnonzero(collinear&(hi-lo>tol))
        events=[(0.,0.),(length,0.)]
        for i in ids:
            coefficient=weights[i]*(1. if t1[i]>t0[i] else -1.)
            events.extend([(float(lo[i]),coefficient),(float(hi[i]),-coefficient)])
        events.sort();value=0.;previous=0.
        for position,change in events:
            if position-previous>tol and abs(value)>.25:
                raise ValueError('submitted material boundary differs from replayed cuts')
            value+=change;previous=position
    return reference_area


def check(doc, *, retained_material=None):
    width,height=Fraction('0.210'),Fraction('0.297')
    if doc.get('frame_unit')!='m':raise ValueError('material units must be m')
    uv=doc['vertices_coords'];frames=doc['file_frames'];faces=doc['faces_vertices']
    if len(frames)!=1:raise ValueError('this pilot expects one folded frame')
    frame=frames[0]
    if frame.get('frame_parent')!=0 or frame.get('frame_inherit') is not True:
        raise ValueError('folded topology must inherit the material frame')
    if 'faces_vertices' in frame and frame['faces_vertices']!=faces:
        raise ValueError('folded frame cannot replace material faces')
    xyz=frame['vertices_coords']
    if len(xyz)!=len(uv):raise ValueError('material correspondence lost')
    if not faces or len(uv)>10000 or len(faces)>20000:raise ValueError('pilot data budget')
    material=[]
    for point in uv:
        if len(point)!=2:raise ValueError('material points must be 2D')
        p=[Fraction(str(x)) for x in point]
        if not (0<=p[0]<=width and 0<=p[1]<=height):raise ValueError('material outside A4')
        material.append(p)
    space=np.asarray(xyz,dtype=float)
    if space.shape!=(len(uv),3) or not np.all(np.isfinite(space)):
        raise ValueError('finite 3D folded points required')
    twice_area=Fraction(0);edges={}
    for face in faces:
        if len(face)!=3 or any(type(i) is not int or i<0 or i>=len(uv) for i in face):
            raise ValueError('triangular face indices required')
        a,b,c=[material[i] for i in face]
        signed=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if signed<=0:raise ValueError('material faces must have positive orientation')
        twice_area+=signed
        for i,j in zip(face,face[1:]+face[:1]):
            edges.setdefault(tuple(sorted((i,j))),[]).append((i,j))
    if retained_material is None and twice_area!=2*width*height:raise ValueError('material area must be one complete A4')
    for pair,oriented in edges.items():
        if len(oriented)==2:
            if oriented[0]!=oriented[1][::-1]:raise ValueError('internal edge orientations disagree')
        elif len(oriented)==1:
            a,b=[material[i] for i in oriented[0]]
            correct=((a[1]==b[1]==0 and b[0]>a[0]) or
                (a[0]==b[0]==width and b[1]>a[1]) or
                (a[1]==b[1]==height and b[0]<a[0]) or
                (a[0]==b[0]==0 and b[1]<a[1]))
            if retained_material is None and not correct:raise ValueError('unpaired edge is not an A4 boundary')
        else:raise ValueError('edge incidence invalid')
    if retained_material is not None:
        expected_area=_remaining_boundary_matches(material,edges,retained_material)
        if not 0<expected_area<=float(width*height)+1e-12 or abs(float(twice_area)/2-expected_area)>1e-12:
            raise ValueError('submitted material area differs from replayed cuts')
    # Recenter before moment integration; a harmless file-origin translation
    # must not change inertia through subtraction of large raw moments.
    anchor=space[0].copy();relative=space-anchor
    if not np.all(np.isfinite(relative)):raise ValueError('coordinate difference overflow')
    props=layer_properties(uv,relative,faces,.080,110e-6)
    props['center_m']=(np.array(props['center_m'])+anchor).tolist()
    if props['max_squared_edge_metric_relative_error']>1e-10:
        raise ValueError('folded material was stretched')
    launch=validate_launch(doc.get('op:launch'))
    return {'checked':['A4 material coverage' if retained_material is None else 'retained A4 material matches replayed cuts','shared material topology','face edge metric','mass and complete inertia','approved launch conditions'],
            'next_checks':['thick-layer collision','folding path','aerodynamics','flight'],
            'properties':props,'launch':launch}


if __name__=='__main__':
    root=Path(__file__).resolve().parent;rows=[]
    for name in ['flat','V20','winglets60']:
        p=root/'examples'/(name+'.fold');raw=p.read_bytes();d=json.loads(raw)
        rows.append({'example':name,'sha256':hashlib.sha256(raw).hexdigest(),**check(d)})
    baseline=json.loads((root/'examples/flat.fold').read_text());negative=[]
    for name in ['duplicate-material','stretched-face','new-topology']:
        d=copy.deepcopy(baseline)
        if name=='duplicate-material':d['faces_vertices'].append(d['faces_vertices'][0])
        elif name=='stretched-face':d['file_frames'][0]['vertices_coords'][0][0]+=.001
        else:d['file_frames'][0]['faces_vertices']=[[0,1,2]]
        try:check(d)
        except ValueError as e:negative.append({'control':name,'rejected':True,'reason':str(e)})
        else:raise AssertionError('negative control accepted: '+name)
    for name,fields in [('launch-overspeed',{'speed_m_s':40.00001}),
        ('launch-angle-range',{'elevation_deg':90.00001}),
        ('launch-spin',{'angular_velocity_body_rad_s':[0.,0.,1e-100]}),
        ('launch-quaternion-zero',{'attitude_quaternion_wxyz':[0.,0.,0.,0.]}),
        ('launch-extra-physics',{'attack_angle_deg':0.})]:
        d=copy.deepcopy(baseline);d['op:launch'].update(fields)
        try:check(d)
        except ValueError as e:negative.append({'control':name,'rejected':True,'reason':str(e)})
        else:raise AssertionError('negative control accepted: '+name)
    translated=copy.deepcopy(baseline)
    translated['file_frames'][0]['vertices_coords']=(np.array(translated['file_frames'][0]['vertices_coords'])+
                                                    np.array([1e5,-1e5,1e5])).tolist()
    p0=check(baseline)['properties'];pt=check(translated)['properties']
    inertia_error=float(np.max(abs(np.array(p0['inertia_about_center_kg_m2'])-
                                  pt['inertia_about_center_kg_m2'])))
    assert inertia_error<1e-13
    result={'status':'material-and-metric-pilot','positive':rows,'negative':negative}
    result['large_origin_translation_control']={'shift_m':[1e5,-1e5,1e5],
                                               'max_inertia_change_kg_m2':inertia_error}
    (root/'material-validator-controls.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'positive_count':len(rows),'negative_rejected_count':len(negative)},indent=2))
