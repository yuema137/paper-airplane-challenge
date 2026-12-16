"""Uniform-solid reference material, using existing mesh/Boolean libraries.

Canonical generator pilot only, not a released arbitrary-design intake.
End caps are part of the declared loft construction, not repair of user meshes.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import trimesh


def solid_properties(mesh,density):
    if not np.isfinite(density) or density<=0:
        raise ValueError('density must be evaluator-selected and positive')
    if not mesh.is_volume:
        raise ValueError('material must be a closed positive oriented solid')
    if len(mesh.split()) != 1:
        raise ValueError('airplane material must be connected')
    props=mesh.mass_properties
    inertia=np.asarray(props.inertia)*density
    if np.linalg.eigvalsh(inertia)[0]<=0:
        raise ValueError('nonpositive inertia')
    return {'density_kg_m3':density,'volume_m3':float(props.volume),
            'mass_kg':float(props.mass*density),
            'center_geometry_m':np.asarray(props.center_mass).tolist(),
            'inertia_geometry_kg_m2':inertia.tolist(),
            'mesh_vertices':len(mesh.vertices),'mesh_faces':len(mesh.faces),
            'vertices_sha256':hashlib.sha256(np.asarray(mesh.vertices,dtype='<f8').tobytes()).hexdigest(),
            'faces_sha256':hashlib.sha256(np.asarray(mesh.faces,dtype='<i8').tobytes()).hexdigest()}


def canonical_material(plane,chord_resolution=36):
    parts=[]
    for part in plane.wings+plane.fuselages:
        is_wing=hasattr(part,'symmetric')
        kwargs={'mesh_symmetric':False,'chordwise_resolution':chord_resolution} if is_wing else {}
        vertices,faces=part.mesh_body(method='tri',**kwargs)
        mesh=trimesh.Trimesh(vertices,faces,process=False)
        mesh.merge_vertices(digits_vertex=12)
        mesh.update_faces(mesh.nondegenerate_faces(height=1e-14))
        mesh.remove_unreferenced_vertices()
        if not mesh.is_watertight:
            if is_wing:
                raise ValueError('generated wing is not closed')
            # The official fuselage surface omits its planar end disks.
            # Permit the declared convex end caps, not arbitrary hole filling.
            counts=np.bincount(mesh.edges_unique_inverse,minlength=len(mesh.edges_unique))
            boundary=mesh.edges_unique[counts==1]
            x=mesh.vertices[np.unique(boundary),0]
            limits=np.array([s.xyz_c[0] for s in part.xsecs])
            if not np.all((abs(x-limits[0])<1e-10)|(abs(x-limits[-1])<1e-10)):
                raise ValueError('unexpected non-end boundary')
            fan,inserted=trimesh.repair.stitch(mesh,insert_vertices=True)
            mesh=trimesh.Trimesh(np.vstack([mesh.vertices,inserted]),
                                 np.vstack([mesh.faces,fan]),process=True)
        mesh.fix_normals(multibody=True)
        if not mesh.is_volume:
            raise ValueError('generated part is not a positive closed volume')
        parts.append(mesh)
        if is_wing and part.symmetric:
            reflected=mesh.copy()
            reflected.apply_transform(np.diag([1.,-1.,1.,1.]))
            parts.append(reflected)
    material=trimesh.boolean.union(parts,engine='manifold')
    if not material.is_volume:
        raise ValueError('Boolean union is not a valid volume')
    return material


def analytic_controls():
    density=1000.
    lengths=np.array([.02,.03,.04])
    box=trimesh.creation.box(extents=lengths)
    p=solid_properties(box,density)
    expected_mass=float(np.prod(lengths)*density)
    expected_I=expected_mass/12*np.diag([lengths[1]**2+lengths[2]**2,
        lengths[0]**2+lengths[2]**2,lengths[0]**2+lengths[1]**2])
    assert abs(p['mass_kg']/expected_mass-1)<1e-12
    assert np.max(abs(np.array(p['inertia_geometry_kg_m2'])-expected_I))<1e-18
    shifted=box.copy();shifted.apply_translation([lengths[0]/2,0,0])
    joined=trimesh.boolean.union([box,shifted],engine='manifold')
    u=solid_properties(joined,density)
    assert abs(u['mass_kg']/(1.5*expected_mass)-1)<1e-6
    assert u['mass_kg']<2*expected_mass
    moved=joined.copy();moved.apply_translation([.123,-.07,.05])
    m=solid_properties(moved,density)
    assert abs(m['mass_kg']/u['mass_kg']-1)<1e-12
    assert np.max(abs(np.asarray(m['inertia_geometry_kg_m2'])-u['inertia_geometry_kg_m2']))<1e-15
    rotation=trimesh.transformations.rotation_matrix(.4,[1,2,3])
    rotated=joined.copy();rotated.apply_transform(rotation)
    r=solid_properties(rotated,density)
    expected=rotation[:3,:3]@np.asarray(u['inertia_geometry_kg_m2'])@rotation[:3,:3].T
    assert np.max(abs(np.asarray(r['inertia_geometry_kg_m2'])-expected))<1e-15
    open_box=box.copy();open_box.update_faces(np.arange(len(box.faces)-1))
    rejected=False
    try:solid_properties(open_box,density)
    except ValueError:rejected=True
    assert rejected
    return {'box':p,'overlap_union':u,'translation_invariant':True,
            'rotation_tensor_covariance':True,'open_mesh_rejected':True}


if __name__=='__main__':
    from run_glider3d import geometry
    root=Path(__file__).resolve().parent/'runs'
    root.mkdir(exist_ok=True)
    controls=analytic_controls()
    plane=geometry(.15)
    mesh=canonical_material(plane)
    properties=solid_properties(mesh,1000.)
    result={'status':'uniform-material-geometry-pilot','density_note':'1000 kg/m3 is an analytic control choice, not an approved real material',
        'controls':controls,'reference_properties':properties}
    (root/'material-geometry-controls.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
