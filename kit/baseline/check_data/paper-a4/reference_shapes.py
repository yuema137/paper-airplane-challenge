"""Three unoptimized full-A4, isometric, frozen-shape reference geometries.

Creases are ideal zero-width hinges in the midsurface. Thickness is retained
in flat-facet material moments and the collision envelope. Finite-radius
crease geometry and forming-path certification are not implemented here.
"""
import sys
from pathlib import Path
import numpy as np
import aerosandbox as asb
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from paper_mass_controls import layer_properties


def build_paper_reference(name,sigma=.080,thickness=110e-6):
    chord,span=.210,.297
    if name=='flat':
        breaks=[-span/2,span/2]
        def section(s):return [s,0.]
        wing_sections=[(0.,0.),(span/2,0.)]
    elif name=='V20':
        phi=np.radians(10.);breaks=[-span/2,0.,span/2]
        def section(s):return [s*np.cos(phi),abs(s)*np.sin(phi)]
        wing_sections=[(0.,0.),(span/2*np.cos(phi),span/2*np.sin(phi))]
    elif name=='winglets60':
        edge=.15*span;inner=span/2-edge;phi=np.radians(60.)
        breaks=[-span/2,-inner,inner,span/2]
        def section(s):
            if abs(s)<=inner:return [s,0.]
            d=abs(s)-inner
            return [np.sign(s)*(inner+d*np.cos(phi)),d*np.sin(phi)]
        wing_sections=[(0.,0.),(inner,0.),(inner+edge*np.cos(phi),edge*np.sin(phi))]
    else:raise ValueError(name)
    uv=[];xyz=[]
    for s in breaks:
        y,z=section(s)
        uv.extend([[0.,s+span/2],[chord,s+span/2]])
        xyz.extend([[0.,y,z],[chord,y,z]])
    faces=[]
    for i in range(len(breaks)-1):
        a=2*i;faces.extend([[a,a+1,a+3],[a,a+3,a+2]])
    uv=np.array(uv);xyz=np.array(xyz);faces=np.array(faces)
    properties=layer_properties(uv,xyz,faces,sigma,thickness)
    assert abs(properties['mass_kg']-sigma*chord*span)<1e-12
    assert properties['max_squared_edge_metric_relative_error']<1e-12
    # The rectangular section is paper thickness, not a scaled solid airfoil.
    ratio=thickness/chord
    # A fixed dense parameterization prevents input point count changing the
    # library's rectangle-to-Kulfan conversion. It does not validate that fit.
    x=np.linspace(1.,0.,101)
    profile=asb.Airfoil(name='paper-rectangle-canonical202',coordinates=np.vstack([
        np.column_stack([x,np.full_like(x,ratio/2)]),
        np.column_stack([x[::-1],np.full_like(x,-ratio/2)])]))
    plane=asb.Airplane(name='A4-'+name,xyz_ref=properties['center_m'],wings=[
        asb.Wing(name='Full A4 paper',symmetric=True,xsecs=[
            asb.WingXSec(xyz_le=[0.,y,z],chord=chord,twist=0.,airfoil=profile)
            for y,z in wing_sections])])
    # Surface-height support must include both sides of each material facet.
    envelope=[]
    for face in faces:
        p=xyz[face]
        normal=np.cross(p[1]-p[0],p[2]-p[0]);normal/=np.linalg.norm(normal)
        envelope.extend(p+thickness/2*normal);envelope.extend(p-thickness/2*normal)
    return {'name':name,'airplane':plane,'material_uv':uv,'midsurface_xyz':xyz,
            'faces':faces,'collision_vertices':np.array(envelope),'properties':properties,
            'sigma_kg_m2':sigma,'thickness_m':thickness,
            'crease_geometry':'ideal zero-width crease; local finite-radius bend unresolved'}
