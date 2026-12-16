"""Four explicitly folded full-A4 references, with independent material checks.

One continuous exposed-wing approximation per design; layers/keel still count
in all masses and inertia, but keel/slot aerodynamic interaction is omitted.
"""
import json,hashlib
from pathlib import Path
import numpy as np
import aerosandbox as asb
from validate_material import check
ROOT=Path(__file__).resolve().parent
CONFIGS={'dart-keel':{'h':.025,'opening_deg':90.,'tip_width':0.,'tip_fold_deg':0.,'label':'Standard dart paper aircraft'},
 'wide-dart10':{'h':.010,'opening_deg':90.,'tip_width':0.,'tip_fold_deg':0.,'label':'Wide dart paper aircraft'},
 'V-dart25':{'h':.025,'opening_deg':80.,'tip_width':0.,'tip_fold_deg':0.,'label':'Paper aircraft with slight dihedral'},
 'tip-dart25':{'h':.025,'opening_deg':90.,'tip_width':.015,'tip_fold_deg':60.,'label':'Wingtip-fold paper aircraft'}}

def conform(uv,xyz,faces,title,*,digits=13):
    uv=np.asarray(uv);xyz=np.asarray(xyz);points=np.unique(np.round(uv,digits),axis=0);outuv=[];outxyz=[];outfaces=[];lookup={}
    def vertex(u,x):
        public=np.round([.105-u[1],u[0]],digits);key=tuple(public)
        if key in lookup:
            i=lookup[key]
            if np.linalg.norm(np.array(outxyz[i])-x)>1e-10:raise ValueError('noncontinuous map')
            return i
        i=len(outuv);lookup[key]=i;outuv.append(public.tolist());outxyz.append(x.tolist());return i
    for face in faces:
        u=uv[face];x=xyz[face];boundary=[]
        for i,j in [(0,1),(1,2),(2,0)]:
            delta=u[j]-u[i];length=np.dot(delta,delta);t=(points-u[i])@delta/length
            cross=np.abs((points[:,0]-u[i,0])*delta[1]-(points[:,1]-u[i,1])*delta[0])
            ids=np.where((t>=-1e-10)&(t<1-1e-10)&(cross<1e-13))[0]
            for k in ids[np.argsort(t[ids])]:boundary.append(vertex(points[k],x[i]+t[k]*(x[j]-x[i])))
        c=vertex(u.mean(axis=0),x.mean(axis=0))
        for a,b in zip(boundary,boundary[1:]+boundary[:1]):
            if a!=b:outfaces.append([c,a,b])
    base=json.loads((ROOT/'examples/flat.fold').read_text())
    doc={k:base[k]for k in ['file_spec','file_creator','file_classes','frame_unit','frame_classes','op:launch']}
    doc.update({'file_title':title,'vertices_coords':outuv,'faces_vertices':outfaces,'file_frames':[{'frame_parent':0,'frame_inherit':True,'frame_classes':['foldedForm'],'vertices_coords':outxyz}],
      'op:geometry_scope':'ideal isometric thin-sheet map; finite-thickness layer separation unresolved'})
    return doc

def export_variants():
    rawpath=ROOT/'aero-audit/dart-variants-independent-audit.json';raw=json.loads(rawpath.read_text());rows=[]
    for item in raw['rows']:
        name=item['parameters']['name'];doc=conform(item['raw_material_uv_m'],item['raw_spatial_xyz_m'],item['raw_triangles'],CONFIGS[name]['label'])
        result=check(doc);path=ROOT/'examples'/(name+'.fold');path.write_text(json.dumps(doc,ensure_ascii=False,indent=2))
        rows.append({'design':name,'fold_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'vertex_count':len(doc['vertices_coords']),'face_count':len(doc['faces_vertices']),'checks':result})
    (ROOT/'design-variants-material-checks.json').write_text(json.dumps({'raw_audit_sha256':hashlib.sha256(rawpath.read_bytes()).hexdigest(),'rows':rows},indent=2))
    return rows

def build_reference(name):
    c=CONFIGS[name];doc=json.loads((ROOT/'examples'/(name+'.fold')).read_text());props=check(doc)['properties']
    uv=np.array(doc['vertices_coords']);xyz=np.array(doc['file_frames'][0]['vertices_coords']);faces=np.array(doc['faces_vertices'])
    b=.105-c['h'];stations=[0.,b]
    if c['tip_width']:stations=[0.,b-c['tip_width'],b]
    d=np.radians(90-c['opening_deg']);tip=np.radians(c['tip_fold_deg']);xsecs=[]
    for s in stations:
        y=s*np.cos(d);z=s*np.sin(d)
        if c['tip_width'] and s>b-c['tip_width']:
            inner=b-c['tip_width'];delta=s-inner;y=inner+delta*np.cos(tip);z=delta*np.sin(tip)
        leading=(c['h']+s)/np.tan(np.radians(22.5));ch=.297-leading;x=np.linspace(1.,0.,101);ratio=110e-6/ch
        profile=asb.Airfoil(name='paper-rectangle-canonical202',coordinates=np.vstack([np.column_stack([x,np.full_like(x,ratio/2)]),np.column_stack([x[::-1],np.full_like(x,-ratio/2)])]))
        xsecs.append(asb.WingXSec(xyz_le=[leading,y,z],chord=ch,airfoil=profile))
    plane=asb.Airplane(name=name+' exposed-wing approximation',xyz_ref=props['center_m'],wings=[asb.Wing(name='exposed folded wing',symmetric=True,xsecs=xsecs)])
    envelope=[]
    for face in faces:
        p=xyz[face];n=np.cross(p[1]-p[0],p[2]-p[0]);n/=np.linalg.norm(n);envelope.extend(p+55e-6*n);envelope.extend(p-55e-6*n)
    return {'name':name,'airplane':plane,'material_uv':uv,'midsurface_xyz':xyz,'faces':faces,'collision_vertices':np.array(envelope),'properties':props,'sigma_kg_m2':.080,'thickness_m':110e-6,'crease_geometry':'explicit full-A4 folds; ideal thin-sheet creases, finite-thickness layer separation unresolved'}

if __name__=='__main__':
    print(json.dumps([{'design':r['design'],'mass_g':r['checks']['properties']['mass_kg']*1000,'faces':r['face_count']}for r in export_variants()],indent=2))
