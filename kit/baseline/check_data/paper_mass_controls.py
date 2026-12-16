"""A4 paper mass/CG/inertia controls, counting material layers separately.

No aerodynamic or crease-force model. The stack case checks mass accounting;
it is not asserted to be a connected finite-thickness folding construction.
"""
import json
from pathlib import Path
import numpy as np


def layer_properties(material_vertices,spatial_vertices,faces,areal_density,thickness):
    uv=np.asarray(material_vertices,dtype=float)
    xyz=np.asarray(spatial_vertices,dtype=float)
    total=0.;first=np.zeros(3);raw=np.zeros((3,3));metric_error=0.
    for face in faces:
        ids=np.asarray(face,dtype=int);u=uv[ids];v=xyz[ids]
        area=abs(np.linalg.det(np.array([u[1]-u[0],u[2]-u[0]])))/2
        if area<=0:raise ValueError('zero material area')
        m=areal_density*area
        c=v.mean(axis=0);d=v-c
        normal=np.cross(v[1]-v[0],v[2]-v[0]);normal/=np.linalg.norm(normal)
        covariance=d.T@d/12+(thickness**2/12)*np.outer(normal,normal)
        total+=m;first+=m*c;raw+=m*(covariance+np.outer(c,c))
        for i,j in [(0,1),(1,2),(2,0)]:
            a=float(np.dot(u[i]-u[j],u[i]-u[j]));b=float(np.dot(v[i]-v[j],v[i]-v[j]))
            metric_error=max(metric_error,abs(a-b)/max(a,1e-30))
    center=first/total
    covariance_total=raw-total*np.outer(center,center)
    inertia=np.trace(covariance_total)*np.eye(3)-covariance_total
    return {'material_area_m2':total/areal_density,'mass_kg':total,'center_m':center.tolist(),
        'inertia_about_center_kg_m2':inertia.tolist(),'max_squared_edge_metric_relative_error':metric_error}


def rectangle(width,height,z,u_offset=0.,spatial_reflect=False):
    uv=np.array([[u_offset,0.],[u_offset+width,0.],[u_offset+width,height],[u_offset,height]])
    x=uv[:,0]-u_offset
    if spatial_reflect:x=width-x
    xyz=np.column_stack([x,uv[:,1],np.full(4,z)])
    return uv,xyz,[[0,1,2],[0,2,3]]


if __name__=='__main__':
    width,height,sigma,thickness=.210,.297,.080,110e-6
    u,v,f=rectangle(width,height,0.)
    flat=layer_properties(u,v,f,sigma,thickness)
    expected_mass=width*height*sigma
    expected_I=expected_mass/12*np.diag([height**2+thickness**2,
        width**2+thickness**2,width**2+height**2])
    assert abs(flat['mass_kg']-expected_mass)<1e-15
    assert np.max(abs(np.asarray(flat['inertia_about_center_kg_m2'])-expected_I))<1e-18
    ul,vl,fl=rectangle(width/2,height,-thickness/2)
    ur,vr,fr=rectangle(width/2,height,thickness/2,u_offset=width/2,spatial_reflect=True)
    uv=np.vstack([ul,ur]);xyz=np.vstack([vl,vr]);faces=fl+[[i+4 for i in a] for a in fr]
    stack=layer_properties(uv,xyz,faces,sigma,thickness)
    stack_expected=expected_mass/12*np.diag([height**2+(2*thickness)**2,
        (width/2)**2+(2*thickness)**2,(width/2)**2+height**2])
    assert abs(stack['mass_kg']-expected_mass)<1e-15
    assert np.max(abs(np.asarray(stack['inertia_about_center_kg_m2'])-stack_expected))<1e-18
    projected_union_wrong_mass=sigma*width/2*height
    result={'status':'paper-material-accounting-controls','candidate_paper':{
        'areal_density_kg_m2':sigma,'thickness_m':thickness,
        'nominal_apparent_bulk_density_kg_m3':sigma/thickness,
        'note':'Navigator Universal 80 gsm / 110 um candidate, not an approved universal A4 material'},
        'flat_A4':flat,'two_layer_stack_accounting_only':stack,
        'stack_is_folding_or_collision_certificate':False,
        'wrong_projected_union_mass_kg':projected_union_wrong_mass,
        'correct_total_material_mass_kg':expected_mass,
        'layer_mass_conservation_passed':True,'analytic_inertia_controls_passed':True}
    root=Path(__file__).resolve().parent/'paper-a4';root.mkdir(exist_ok=True)
    (root/'mass-controls.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
