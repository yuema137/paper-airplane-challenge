"""Portable fold replay and fraud controls made from internal A4 constructions.

Run with the project Python from any working directory. No gallery, downloaded
image, saved receipt, simulator, Docker service or writable repository output is
required. Temporary parser inputs are removed automatically.

The checker certifies declared endpoint scope. The final test retains a concrete
swept-motion collision as an explicit scope-gap control, not as physical approval.
"""
import sys
sys.dont_write_bytecode = True
import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE/'submission'))
import verify_submission as checker
from fold_collisions import find_transverse_intersections, check_no_transverse_intersections

AREA = .210*.297
MASS = AREA*.080
LAUNCH = dict(speed_m_s=5., elevation_deg=0., attitude_quaternion_wxyz=[1.,0.,0.,0.], angular_velocity_body_rad_s=[0.,0.,0.])


def pose(name='pose', angle=0., translation=(0.,0.,0.)):
    return dict(id=name, kind='whole_sheet_rigid_pose',
                resolved_region_ids=['sheet/right','sheet/left'],
                axis_world_origin_m=[0.,0.,0.], axis_world_direction=[0.,0.,1.],
                delta_angle_deg=float(angle), translation_m=list(translation))


def centre_fold(angle=90.):
    return dict(id='centre',kind='hinge_rotate',selected_material_half=1,
                selection_rule='all_regions_of_half',selection_plane=None,
                resolved_region_ids=['sheet/right'],axis_world_origin_m=[0.,0.,0.],
                axis_world_direction=[1.,0.,0.],delta_angle_deg=float(angle))


def flat_space(u,v):
    return [v,.105-u,0.]


def grid_map(us=(0.,.105,.210),vs=(0.,.297),mapping=flat_space):
    uv=[[u,v]for v in vs for u in us];faces=[];n=len(us)
    for j in range(len(vs)-1):
        for i in range(n-1):
            a=j*n+i;faces.extend([[a,a+1,a+n+1],[a,a+n+1,a+n]])
    return dict(material_uv_m=uv,spatial_xyz_m=[mapping(u,v)for u,v in uv],triangles=faces)


def doc(operations,material=None):
    return dict(schema='openphysics:paper-submission-v0',name='Portable A4 fold control',
                launch=copy.deepcopy(LAUNCH),operations=copy.deepcopy(operations),
                final_material_map=copy.deepcopy(material if material is not None else grid_map()))


def folded_doc(angle=90.):
    theta=math.radians(angle)
    def mapping(u,v):
        y=.105-u
        return [v,y*math.cos(theta),y*math.sin(theta)]if u<=.105 else [v,y,0.]
    return doc([centre_fold(angle)],grid_map(mapping=mapping))


def stacked_crossfold_doc():
    second=dict(id='cross',kind='hinge_rotate',selected_material_half=0,
                selection_rule='all_current_positive_halfspace_layers_of_half',
                selection_plane=dict(normal=[1.,0.,0.],offset_m=.200),
                resolved_region_ids=['sheet/right/cross~move','sheet/left/cross~move'],
                axis_world_origin_m=[.200,0.,0.],axis_world_direction=[0.,1.,0.],delta_angle_deg=90.)
    def mapping(u,v):
        return [v,-abs(.105-u),0.]if v<=.200 else [.200,-abs(.105-u),-(v-.200)]
    return doc([centre_fold(180.),second],grid_map(vs=(0.,.200,.297),mapping=mapping))


def packed_cells(pieces):
    """Conform internal test cells into one material mesh, without gallery code.

    This is test packaging only. All rectangular positive controls above have
    independently specified expected coordinates and analytic areas/masses.
    """
    points=np.unique(np.round(np.vstack([p['uv']for p in pieces]),13),axis=0)
    uv=[];xyz=[];faces=[];lookup={}
    def vertex(u,x):
        public=tuple(map(float,np.round([.105-u[1],u[0]],13)))
        if public in lookup:
            i=lookup[public]
            if np.linalg.norm(np.array(xyz[i])-x)>1e-9:raise AssertionError('inconsistent test material map')
            return i
        i=len(uv);lookup[public]=i;uv.append(list(public));xyz.append(list(map(float,x)));return i
    for p in pieces:
        u,x=p['uv'],p['xyz'];boundary=[]
        for i in range(len(u)):
            j=(i+1)%len(u);edge=u[j]-u[i];t=(points-u[i])@edge/(edge@edge)
            distance=abs((points[:,0]-u[i,0])*edge[1]-(points[:,1]-u[i,1])*edge[0])
            ids=np.flatnonzero((t>=-1e-10)&(t<1-1e-10)&(distance<1e-12))
            for k in ids[np.argsort(t[ids])]:boundary.append(vertex(points[k],x[i]+t[k]*(x[j]-x[i])))
        center=vertex(u.mean(axis=0),x.mean(axis=0))
        for a,b in zip(boundary,boundary[1:]+boundary[:1]):
            if a!=b:faces.append([center,a,b])
    return dict(material_uv_m=uv,spatial_xyz_m=xyz,triangles=faces)


def two_corner_doc(second_angle=-150.):
    """Two disjoint original-paper corner flaps; valid hinges and material seams."""
    a,b=.200,.085;n=math.hypot(a,b)
    normal=[-b/n,a/n,0.];axis=[a/n,b/n,0.];offset=(.105-b)*a/n
    first=dict(id='front',kind='hinge_rotate',selected_material_half=0,
               selection_rule='all_current_positive_halfspace_layers_of_half',
               selection_plane=dict(normal=normal,offset_m=offset),
               resolved_region_ids=['sheet/right/front~move'],axis_world_origin_m=[0.,.020,0.],
               axis_world_direction=axis,delta_angle_deg=110.)
    second=dict(id='rear',kind='hinge_rotate',selected_material_half=0,
                selection_rule='all_current_positive_halfspace_layers_of_half',
                selection_plane=dict(normal=[normal[0],-normal[1],0.],offset_m=offset),
                resolved_region_ids=['sheet/left/front~stay/rear~move'],
                material_region_prefixes=['sheet/right/front~stay','sheet/left/front~stay'],
                axis_world_origin_m=[0.,-.020,0.],axis_world_direction=[axis[0],-axis[1],0.],
                delta_angle_deg=float(second_angle))
    operations=[pose(),first,second];pieces,_=checker.replay(operations)
    return doc(operations,packed_cells(pieces)),pieces


class PortableFolds(unittest.TestCase):
    def accepted(self,d,area=AREA):
        receipt=checker.verify(copy.deepcopy(d))
        self.assertEqual(receipt['status'],'input-replay-verified')
        self.assertIsNone(receipt['flight_score'])
        self.assertAlmostEqual(receipt['properties']['material_area_m2'],area,delta=2e-12)
        self.assertAlmostEqual(receipt['properties']['mass_kg'],area*.080,delta=2e-13)
        return receipt

    def rejected(self,d,reason=None):
        with self.assertRaises(ValueError)as caught:checker.verify(copy.deepcopy(d))
        if reason:self.assertIn(reason,str(caught.exception))

    def test_flat_independent_material_map(self):
        self.accepted(doc([pose()]))

    def test_fold90_and180_keep_all_material_mass(self):
        for angle in [90.,-90.,180.,-180.]:
            with self.subTest(angle=angle):self.accepted(folded_doc(angle))

    def test_origin_can_move_along_same_hinge_line(self):
        d=folded_doc();d['operations'][0]['axis_world_origin_m']=[.500,0.,0.]
        self.accepted(d)

    def test_whole_pose_rotation_translation_matches_independent_map(self):
        shift=(.12,-.03,.05)
        def mapping(u,v):
            x,y,z=flat_space(u,v);return[-y+shift[0],x+shift[1],z+shift[2]]
        self.accepted(doc([pose(angle=90.,translation=shift)],grid_map(mapping=mapping)))

    def test_stacked_layers_both_move_and_mass_is_not_merged(self):
        self.accepted(stacked_crossfold_doc())

    def test_trim_then_fold_has_analytic_retained_mass(self):
        op=dict(id='cut',kind='trim',normal=[1.,0.,0.],offset_m=.200)
        fold=centre_fold();fold['resolved_region_ids']=['sheet/right/cut~keep']
        def mapping(u,v):return[v,0.,.105-u]if u<=.105 else[v,.105-u,0.]
        self.accepted(doc([op,fold],grid_map(vs=(0.,.200),mapping=mapping)),area=.210*.200)

    def test_trim_cuts_every_stacked_layer(self):
        op=dict(id='cut',kind='trim',normal=[1.,0.,0.],offset_m=.200)
        self.accepted(doc([centre_fold(180.),op],grid_map(vs=(0.,.200),mapping=lambda u,v:[v,-abs(.105-u),0.])),area=.210*.200)

    def test_remote_hinge_and360_endpoint_identity_cannot_hide_detachment(self):
        for angle in [90.,360.,-360.]:
            d=folded_doc(angle);d['operations'][0]['axis_world_origin_m']=[0.,.010,0.]
            with self.subTest(angle=angle):self.rejected(d,'off hinge axis')

    def test_skip_hidden_layer_is_rejected_even_with_adjusted_claimed_ids(self):
        d=stacked_crossfold_doc();d['operations'][1]['resolved_region_ids'].pop()
        self.rejected(d,'selected layers differ')
        d=stacked_crossfold_doc();op=d['operations'][1];op['material_region_prefixes']=['sheet/right'];op['resolved_region_ids']=['sheet/right/cross~move']
        self.rejected(d,'off hinge axis')

    def test_false_region_names_and_partial_path_prefixes(self):
        for key,value in [('resolved_region_ids',['invented']),('material_region_prefixes',['sheet/r']),('material_region_prefixes',[]),('material_region_prefixes',['sheet/right','sheet/right'])]:
            d=folded_doc();d['operations'][0][key]=value
            with self.subTest(key=key,value=value):self.rejected(d)

    def test_fold_translation_and_pose_layer_selection_are_not_allowed(self):
        d=folded_doc();d['operations'][0]['translation_m']=[0.,0.,.001];self.rejected(d,'hinge cannot translate')
        d=doc([pose()]);d['operations'][0]['material_region_prefixes']=['sheet/right'];self.rejected(d,'whole pose fields mismatch')

    def test_boolean_or_nonunit_fold_parameters(self):
        mutations=[('selected_material_half',True),('selected_material_half',1.),('axis_world_direction',[2.,0.,0.]),('axis_world_direction',[True,0.,0.]),('delta_angle_deg',True),('delta_angle_deg',360.001)]
        for key,value in mutations:
            d=folded_doc();d['operations'][0][key]=value
            with self.subTest(key=key,value=value):self.rejected(d)

    def test_wrong_fold_angle_and_forged_rigid_final_map(self):
        d=folded_doc();d['operations'][0]['delta_angle_deg']=45.;self.rejected(d)
        d=doc([pose()])
        for p in d['final_material_map']['spatial_xyz_m']:p[2]+=.001
        self.rejected(d)

    def test_material_identity_cannot_be_mirrored_while_shape_looks_same(self):
        d=doc([pose()])
        for p in d['final_material_map']['material_uv_m']:p[0]=.210-p[0]
        # Restore positive UV orientation while preserving the forged identity.
        for f in d['final_material_map']['triangles']:f[1],f[2]=f[2],f[1]
        self.rejected(d)

    def test_duplicate_missing_and_boolean_faces_are_rejected(self):
        base=folded_doc()
        for mode in ['duplicate','missing','boolean-index']:
            d=copy.deepcopy(base);faces=d['final_material_map']['triangles']
            if mode=='duplicate':faces.append(faces[0].copy())
            elif mode=='missing':faces.pop()
            else:faces[0][0]=True
            with self.subTest(mode=mode):self.rejected(d)

    def test_boolean_material_coordinate_is_rejected(self):
        for key in ['material_uv_m','spatial_xyz_m']:
            d=doc([pose()]);d['final_material_map'][key][0][0]=False
            with self.subTest(key=key):self.rejected(d)

    def test_trimmed_material_cannot_reappear_in_final_claim(self):
        d=doc([dict(id='cut',kind='trim',normal=[1.,0.,0.],offset_m=.200)])
        self.rejected(d)

    def test_trim_cannot_select_only_one_stack_layer_or_use_nonunit_normal(self):
        for extra in [dict(selected_material_half=1),dict(normal=[2.,0.,0.])]:
            d=doc([dict(id='cut',kind='trim',normal=[1.,0.,0.],offset_m=.200)])
            d['operations'][0].update(extra)
            with self.subTest(extra=extra):self.rejected(d)

    def test_removing_fold_connection_cannot_create_two_separate_grains(self):
        d=folded_doc(180.);d['operations'].append(dict(id='cut-out-crease',kind='trim',normal=[0.,1.,0.],offset_m=-.025))
        self.rejected(d,'material area/connectivity failed')

    def test_self_reported_mass_distance_and_air_coefficients_are_rejected(self):
        for key,value in [('mass_kg',.001),('distance_m',200),('areal_density_kg_m2',.001),('lift_coefficient',10),('solver','candidate code')]:
            d=doc([pose()]);d[key]=value
            with self.subTest(key=key):self.rejected(d,'submission fields mismatch')

    def test_duplicate_and_excessive_operations(self):
        self.rejected(doc([pose(),pose()]),'unique short operation id')
        self.rejected(doc([pose(name='p'+str(i))for i in range(65)]),'operation budget')

    def test_two_real_a4_corner_flaps_cross_and_are_rejected(self):
        d,pieces=two_corner_doc(-150.);w=find_transverse_intersections(pieces)
        self.assertTrue(w);self.assertGreater(w[0]['intersection_length_m'],.001)
        self.rejected(d,'final paper surfaces cross transversely')

    def test_no_crossing_neighbouring_corner_configuration_is_accepted(self):
        d,pieces=two_corner_doc(-90.);self.assertFalse(find_transverse_intersections(pieces));self.accepted(d)

    def test_crossing_check_rotates_and_translates_with_the_paper(self):
        d,pieces=two_corner_doc(-150.);axis=np.array([1.,2.,3.]);axis/=np.linalg.norm(axis)
        op=dict(id='reframe',kind='whole_sheet_rigid_pose',resolved_region_ids=[p['id']for p in pieces],axis_world_origin_m=[0.,0.,0.],axis_world_direction=axis.tolist(),delta_angle_deg=37.,translation_m=[.12,-.03,.05]);d['operations'].append(op)
        transformed,_=checker.replay(d['operations']);d['final_material_map']=packed_cells(transformed)
        a=find_transverse_intersections(pieces)[0];b=find_transverse_intersections(transformed)[0]
        self.assertAlmostEqual(a['intersection_length_m'],b['intersection_length_m'],delta=1e-11)
        self.rejected(d,'final paper surfaces cross transversely')

    def test_coplanar_stack_and_shared_crease_are_not_transverse_crossings(self):
        self.accepted(folded_doc(180.));self.accepted(folded_doc(90.))
        horizontal=dict(id='flat',xyz=np.array([[-1.,-1.,0.],[1.,-1.,0.],[1.,1.,0.],[-1.,1.,0.]]))
        touching=dict(id='touch',xyz=np.array([[1.,-.5,-1.],[1.,.5,-1.],[1.,.5,1.],[1.,-.5,1.]]))
        self.assertFalse(find_transverse_intersections([horizontal,touching]))

    def test_parser_rejects_duplicate_nonfinite_and_deep_json(self):
        cases=['{"name":1,"name":2}','{"x":NaN}','{"x":1e10000}','['*17+'0'+']'*17]
        with tempfile.TemporaryDirectory()as folder:
            path=Path(folder)/'input.json'
            for raw in cases:
                path.write_text(raw)
                with self.subTest(raw=raw[:24]),self.assertRaises(ValueError):checker.read(path)

    def test_declared_endpoint_scope_exposes_continuous_motion_gap(self):
        # The final -180degree endpoint has no strict transverse intersection,
        # but the exact same hinge path passes through the rejected -150 state.
        final,final_cells=two_corner_doc(-180.);middle,middle_cells=two_corner_doc(-150.)
        self.assertFalse(find_transverse_intersections(final_cells))
        self.assertGreater(find_transverse_intersections(middle_cells)[0]['intersection_length_m'],.001)
        receipt=self.accepted(final)
        self.assertIn('continuous folding motion',receipt['final_surface_check']['remaining_collision_checks'])
        self.assertTrue(any('continuous folding collisions' in p for p in receipt['pending']))


if __name__=='__main__':
    unittest.main(verbosity=2)
