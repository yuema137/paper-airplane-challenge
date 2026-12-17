"""Example-first ideal-sheet dart replay. No collision/thickness certification.

Run with python3; requires only numpy. All generated artifacts stay here.
The corner clipping/reflection construction follows ../dart_geometry_control.py,
but each moving child is explicitly rotated about a directed 3D hinge.
"""
from pathlib import Path
import copy
import hashlib
import json
import math
import numpy as np

ROOT = Path(__file__).resolve().parent
PAPER = ROOT.parent
TOL = 1e-9


def area(uv):
    return abs(float(np.sum(uv[:, 0]*np.roll(uv[:, 1], -1)
                            - uv[:, 1]*np.roll(uv[:, 0], -1))/2))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def serialize(pieces):
    return [{'id': p['id'], 'half': p['half'], 'uv': p['uv'].tolist(),
             'xyz': p['xyz'].tolist()} for p in pieces]


def rotate(xyz, origin, axis, angle):
    a = np.asarray(axis, float); a /= np.linalg.norm(a)
    v = xyz-np.asarray(origin)
    t = math.radians(angle)
    return (np.asarray(origin)+v*math.cos(t)+np.cross(a, v)*math.sin(t)
            + np.outer(v@a, a)*(1-math.cos(t)))


def clip(piece, normal, offset, positive):
    """Same affine UV/world interpolation as the existing dart constructor."""
    uv, xyz = piece['uv'], piece['xyz']
    values = xyz@normal-offset
    out = []
    for i in range(len(uv)):
        j = (i+1) % len(uv); a, b = values[i], values[j]
        inside_a = a >= -1e-13 if positive else a <= 1e-13
        inside_b = b >= -1e-13 if positive else b <= 1e-13
        if inside_a:
            out.append((uv[i], xyz[i]))
        if inside_a != inside_b:
            t = a/(a-b)
            out.append((uv[i]+t*(uv[j]-uv[i]), xyz[i]+t*(xyz[j]-xyz[i])))
    clean = []
    for pair in out:
        if not clean or np.linalg.norm(pair[0]-clean[-1][0]) > 1e-12:
            clean.append(pair)
    if len(clean) > 2 and np.linalg.norm(clean[0][0]-clean[-1][0]) < 1e-12:
        clean.pop()
    if len(clean) < 3:
        return None
    u = np.array([p[0] for p in clean])
    if area(u) < 1e-15:
        return None
    return {**piece, 'uv': u, 'xyz': np.array([p[1] for p in clean])}


def check_state(pieces, expected_area=.210*.297, *, require_edge_connected=False):
    """Facewise isometry plus all material vertex-on-edge seam incidences."""
    if not pieces:raise ValueError('trim removed all material')
    uv = np.vstack([p['uv'] for p in pieces])
    xyz = np.vstack([p['xyz'] for p in pieces])
    metric = seam = 0.; incidence = 0
    neighbors = {p['id']: set() for p in pieces}
    edge_neighbors = {p['id']: set() for p in pieces}
    owner = [p['id'] for p in pieces for _ in p['uv']]
    for p in pieces:
        u, x = p['uv'], p['xyz']
        metric = max(metric, float(np.max(abs(np.sum((u[:, None]-u)**2, axis=-1)
                                                - np.sum((x[:, None]-x)**2, axis=-1)))))
        for i in range(len(u)):
            j = (i+1) % len(u); e = u[j]-u[i]; ee = e@e
            ts = (uv-u[i])@e/ee
            distance = np.linalg.norm(uv-(u[i]+ts[:, None]*e), axis=1)
            ids = np.flatnonzero((ts >= -1e-10)&(ts <= 1+1e-10)&(distance < 1e-11))
            for k in ids:
                incidence += 1
                seam = max(seam, float(np.linalg.norm(xyz[k]-(x[i]+ts[k]*(x[j]-x[i])))))
                neighbors[p['id']].add(owner[k])
            if require_edge_connected:
                hits={}
                for k in ids:hits.setdefault(owner[k],[]).append(ts[k])
                for other,positions in hits.items():
                    if (max(positions)-min(positions))*math.sqrt(ee)>1e-12:
                        edge_neighbors[p['id']].add(other)
                        edge_neighbors[other].add(p['id'])
    if require_edge_connected:neighbors=edge_neighbors
    seen = set(); pending = [pieces[0]['id']]
    while pending:
        q = pending.pop()
        if q not in seen:
            seen.add(q); pending.extend(neighbors[q]-seen)
    total = sum(area(p['uv']) for p in pieces)
    if abs(total-expected_area) > 1e-12 or total<=0 or len(seen) != len(pieces):
        raise ValueError('material area/connectivity failed')
    if metric > 1e-12 or seam > TOL:
        raise ValueError('face isometry or material junction continuity failed')
    return {'material_area_m2': total, 'material_connected': True,
            'max_squared_metric_error_m2': metric, 'max_seam_gap_m': seam,
            'vertex_on_edge_incidences': incidence}


def frame(pieces, title, creases=(), operation=None):
    uv, xyz, faces, ids = [], [], [], []
    for p in pieces:
        start = len(uv)
        uv.extend([[.105-v[1], v[0]] for v in p['uv']])
        xyz.extend(p['xyz'].tolist())
        for j in range(1, len(p['uv'])-1):
            faces.append([start, start+j, start+j+1]); ids.append(p['id'])
    # Explicitly classify triangulation edges: render only true crease edges as
    # folds. U means M/V is not asserted as an absolute final FOLD angle.
    edges = sorted({tuple(sorted((a, b))) for f in faces for a, b in zip(f, f[1:]+f[:1])})
    kinds = []; sources = []; assignments = []
    points = np.array(uv)
    for a, b in edges:
        x, y = points[[a, b]]
        boundary = any(abs(x[d]-v) < 1e-11 and abs(y[d]-v) < 1e-11
                       for d, v in [(0, 0.), (0, .210), (1, 0.), (1, .297)])
        matching = []
        for c in creases:
            u, v = np.array(c['material_uv_public_m']); delta = v-u; dd = delta@delta
            t = (np.array([x, y])-u)@delta/dd
            gap = np.linalg.norm(np.array([x, y])-(u+t[:, None]*delta), axis=1)
            if max(gap) < 1e-10 and min(t) >= -1e-9 and max(t) <= 1+1e-9:
                matching.append(c['operation_id'])
        kind = 'paper_boundary' if boundary else 'true_crease' if matching else 'triangulation_or_partition'
        kinds.append(kind); sources.append(sorted(set(matching)))
        assignments.append('B' if boundary else 'U' if matching else 'F')
    result = {'frame_title': title, 'frame_unit': 'm', 'frame_classes': ['foldedForm'],
            'vertices_coords': xyz, 'faces_vertices': faces,
            'edges_vertices': [list(e) for e in edges], 'edges_assignment': assignments,
            'op:edges_kind': kinds, 'op:edges_crease_operation_ids': sources,
            'op:material_uv_m': uv, 'op:faces_material_region_ids': ids,
            'op:state_digest': digest(serialize(pieces))}
    if operation is not None:
        result['op:operation'] = operation
        result['op:moving_face_indices'] = [i for i, identity in enumerate(ids)
                                            if identity in operation.get('resolved_region_ids', [])]
    return result


def replay(second_angle=22.5, omit_hidden_layer=False):
    pieces = []
    for half in [1, -1]:
        u = np.array([[0., 0.], [.297, 0.], [.297, half*.105], [0., half*.105]])
        if half < 0:
            u = u[::-1]
        pieces.append({'id': 'sheet/right' if half == 1 else 'sheet/left',
                       'half': half, 'uv': u, 'xyz': np.column_stack([u, np.zeros(4)])})
    logs = []; creases = []; frames = [frame(pieces, 'A4 initial; centerline partition is not a cut')]

    def operation(name, half, origin, axis, angle, cut=None, whole=False):
        nonlocal pieces
        before = digest(serialize(pieces)); split_map = []; ready = []; selected = []
        for p in pieces:
            if p['half'] != half:
                ready.append(p); continue
            if cut is None:
                ready.append(p); selected.append(p['id']); continue
            n, off = cut
            children = []
            for moving in [False, True]:
                child = clip(p, np.asarray(n), off, moving)
                if child is None:
                    continue
                child['id'] = p['id']+'/'+name+('~move' if moving else '~stay')
                children.append(child); ready.append(child)
                if moving:
                    selected.append(child['id'])
            if abs(sum(area(c['uv']) for c in children)-area(p['uv'])) > 1e-12:
                raise ValueError('split lost or duplicated material')
            split_map.append({'parent': p['id'], 'children': [c['id'] for c in children]})
        expected = list(selected)
        if omit_hidden_layer and name == 'right-corner-2':
            hidden = [q for q in selected if 'right-corner-1~move' in q]
            if not hidden:
                raise AssertionError('negative control did not find a hidden layer')
            selected.remove(hidden[0])
        if set(selected) != set(expected):
            raise ValueError('selected_layers_mismatch: omitted previously folded hidden layer')
        # Rotation is legal only if every moving/stationary material junction is
        # on this world axis. Post-rotation seam checks also cover T junctions.
        hinge_refs = []; hinge_segments = []
        origin = np.asarray(origin); axis = np.asarray(axis, float)
        axis /= np.linalg.norm(axis)
        fixed_axis_error = 0.
        for p in ready:
            if p['id'] not in selected:
                continue
            x = p['xyz']; normal = np.cross(x[1]-x[0], x[2]-x[0])
            if np.linalg.norm(normal) < 1e-14:
                # Clipping can insert collinear boundary points.
                for k in range(2, len(x)):
                    normal = np.cross(x[1]-x[0], x[k]-x[0])
                    if np.linalg.norm(normal) > 1e-14:
                        break
            normal /= np.linalg.norm(normal)
            velocity = angle*np.cross(axis, x.mean(axis=0)-origin)
            sign = 1 if velocity@normal >= 0 else -1
            for j, v in enumerate(x):
                distance = np.linalg.norm(np.cross(v-origin, axis))
                if distance < 1e-10:
                    hinge_refs.append({'region_id': p['id'], 'vertex_local': j,
                                       'material_uv_internal_m': p['uv'][j].tolist()})
                    moved = rotate(v[None], origin, axis, angle)[0]
                    fixed_axis_error = max(fixed_axis_error, float(np.linalg.norm(moved-v)))
                k = (j+1) % len(x)
                if distance < 1e-10 and np.linalg.norm(np.cross(x[k]-origin, axis)) < 1e-10:
                    segment = {'operation_id': name, 'moving_region_id': p['id'],
                               'material_uv_public_m': [[.105-u[1], u[0]] for u in p['uv'][[j, k]]],
                               'axis_segment_world_before_m': x[[j, k]].tolist(),
                               'delta_fold_angle_deg': sign*abs(angle),
                               'motion_toward_material_front': sign > 0,
                               'mountain_valley_motion': 'valley' if sign > 0 else 'mountain',
                               'scope': 'incremental motion relative to this material face; not absolute final crease angle'}
                    hinge_segments.append(segment); creases.append(segment)
            p['xyz'] = rotate(p['xyz'], origin, axis, angle)
        pieces = ready
        checks = check_state(pieces)
        checks['max_axis_point_displacement_m'] = fixed_axis_error
        logs.append({'id': name, 'kind': 'hinge_rotate', 'input_state_digest': before,
                     'selected_material_half': half,
                     'selection_rule': 'all_regions_of_half' if cut is None else 'all_current_positive_halfspace_layers_of_half',
                     'selection_plane': None if cut is None else {'normal': list(cut[0]), 'offset_m': cut[1]},
                     'resolved_region_ids': selected, 'expected_region_ids': expected,
                     'axis_world_origin_m': origin.tolist(), 'axis_world_direction': axis.tolist(),
                     'hinge_material_references': hinge_refs,
                     'hinge_material_segments': hinge_segments,
                     'delta_angle_deg': angle, 'angle_convention': 'right hand about directed world axis',
                     'split_lineage': split_map, 'checks': checks,
                     'output_state_digest': digest(serialize(pieces))})
        frames.append(frame(pieces, name, creases, logs[-1]))

    operation('center-precrease', 1, [0, 0, 0], [1, 0, 0], 180)
    operation('center-unfold', 1, [0, 0, 0], [1, 0, 0], -180)
    for number, angle in [(1, 45.), (2, second_angle)]:
        a = math.radians(angle)
        for half, label in [(1, 'right'), (-1, 'left')]:
            axis = [math.cos(a), half*math.sin(a), 0.]
            normal = [-math.sin(a), half*math.cos(a), 0.]
            operation(f'{label}-corner-{number}', half, [0, 0, 0], axis, half*180., (normal, 0.))
    operation('center-close', 1, [0, 0, 0], [1, 0, 0], 180)
    before = digest(serialize(pieces))
    for p in pieces:
        p['xyz'] = rotate(p['xyz'], [0, 0, 0], [1, 0, 0], -90)+[0, 0, -.025]
    logs.append({'id': 'stand-body', 'kind': 'whole_sheet_rigid_pose',
                 'input_state_digest': before, 'axis_world_direction': [1, 0, 0],
                 'axis_world_origin_m': [0, 0, 0],
                 'resolved_region_ids': [p['id'] for p in pieces],
                 'delta_angle_deg': -90, 'translation_m': [0, 0, -.025],
                 'checks': check_state(pieces), 'output_state_digest': digest(serialize(pieces))})
    frames.append(frame(pieces, 'stand-body', creases, logs[-1]))
    for half, label in [(1, 'right'), (-1, 'left')]:
        operation(label+'-wing-open', half, [0, 0, 0], [1, 0, 0], -half*90., ([0., 0., 1.], 0.))
    return pieces, logs, frames


def sample_material(pieces, uv_public):
    values = []; maximum_disagreement = 0.
    for public in uv_public:
        q = np.array([public[1], .105-public[0]])
        candidates = []
        for p in pieces:
            u, x = p['uv'], p['xyz']
            for j in range(1, len(u)-1):
                indices = [0, j, j+1]; triangle = u[indices]
                mat = (triangle[1:]-triangle[0]).T
                if abs(np.linalg.det(mat)) < 1e-16:
                    continue
                b, c = np.linalg.solve(mat, q-triangle[0]); a = 1-b-c
                if min(a, b, c) >= -1e-9:
                    candidates.append(np.array([a, b, c])@x[indices])
        if not candidates:
            raise ValueError('target material point not covered by replay')
        maximum_disagreement = max(maximum_disagreement,
                                   max(float(np.linalg.norm(c-candidates[0])) for c in candidates))
        values.append(candidates[0])
    if maximum_disagreement > TOL:
        raise ValueError('material point has inconsistent spatial images')
    return np.array(values)


def compare_final(pieces, target):
    # Both material maps are affine on convex cells. Their difference is affine
    # on the common subdivision; a norm maximum is attained at a cell vertex.
    # Those vertices are input vertices and crossings of the two edge sets.
    expected = np.array(target['file_frames'][0]['vertices_coords'])
    predicted = sample_material(pieces, target['vertices_coords'])
    error = float(np.max(np.linalg.norm(predicted-expected, axis=1)))
    if error > TOL:
        raise ValueError(f'final_material_mismatch: max vertex error {error:.6g} m')
    ref_pieces = []
    for i, face in enumerate(target['faces_vertices']):
        uv = np.array(target['vertices_coords'])[face]
        ref_pieces.append({'id': str(i), 'uv': np.column_stack([uv[:, 1], .105-uv[:, 0]]),
                           'xyz': expected[face]})
    queries = []; replay_values = []
    for p in pieces:
        for j in range(1, len(p['uv'])-1):
            ids = [0, j, j+1]
            for u, x in zip(p['uv'][ids], p['xyz'][ids]):
                queries.append([.105-u[1], u[0]]); replay_values.append(x)
            u = p['uv'][ids].mean(axis=0)
            queries.append([.105-u[1], u[0]]); replay_values.append(p['xyz'][ids].mean(axis=0))
    reverse_error = float(np.max(np.linalg.norm(sample_material(ref_pieces, queries)-replay_values, axis=1)))
    if reverse_error > TOL:
        raise ValueError('final_material_mismatch: reverse material samples')
    def edges(regions):
        return [(p['uv'][j], p['uv'][(j+1) % len(p['uv'])])
                for p in regions for j in range(len(p['uv']))]
    overlay = [u for p in pieces+ref_pieces for u in p['uv']]
    for a, b in edges(pieces):
        for c, d in edges(ref_pieces):
            mat = np.column_stack([b-a, c-d])
            if abs(np.linalg.det(mat)) < 1e-16:
                continue  # Collinear overlap endpoints are already included.
            t, s = np.linalg.solve(mat, c-a)
            if min(t, s) >= -1e-10 and max(t, s) <= 1+1e-10:
                overlay.append(a+t*(b-a))
    points = np.unique(np.round(np.array(overlay), 13), axis=0)
    public_points = np.column_stack([.105-points[:, 1], points[:, 0]])
    overlay_error = float(np.max(np.linalg.norm(sample_material(pieces, public_points)
                                                -sample_material(ref_pieces, public_points), axis=1)))
    if overlay_error > TOL:
        raise ValueError('final_material_mismatch: common subdivision vertices')
    return {'status': 'pass', 'coordinate_pose': 'same canonical pose; no registration required',
            'max_target_vertex_error_m': error, 'max_reverse_vertex_centroid_error_m': reverse_error,
            'common_subdivision_vertex_count': len(points), 'max_common_subdivision_error_m': overlay_error,
            'target_vertex_count': len(expected), 'tolerance_m': TOL,
            'scope': 'convex affine material cells compared at all common subdivision vertices, numerically within tolerance'}


def main():
    target_path = PAPER/'examples/dart-keel.fold'
    target = json.loads(target_path.read_text())
    pieces, operations, frames = replay()
    match = compare_final(pieces, target)
    negatives = []
    for name in ['wrong_second_crease_angle', 'omitted_hidden_layer', 'substituted_flight_final']:
        try:
            if name == 'wrong_second_crease_angle':
                wrong, _, _ = replay(second_angle=20.)
                compare_final(wrong, target)
            elif name == 'omitted_hidden_layer':
                replay(omit_hidden_layer=True)
            else:
                changed = copy.deepcopy(target)
                changed['file_frames'][0]['vertices_coords'][0][1] += .001
                compare_final(pieces, changed)
        except ValueError as exc:
            negatives.append({'control': name, 'rejected': True, 'reason': str(exc)})
        else:
            raise AssertionError('negative accepted: '+name)
    # Use the already conforming reference material triangulation, populated by
    # replay interpolation, so the artifact fits the existing material checker.
    material_fold = copy.deepcopy(target)
    material_fold['file_creator'] = 'example-first dart hinge replay on conforming reference material mesh'
    material_fold['file_frames'][0]['vertices_coords'] = sample_material(pieces, target['vertices_coords']).tolist()
    material_fold['op:scope'] = 'ideal sheet replay; collision/layer order/finite thickness not certified'
    material_fold['op:final_replay_state_digest'] = digest(serialize(pieces))
    # Reclassify edges on the 50-vertex flight material mesh using the genuine
    # crease segments accumulated by the replay. Do not use triangle edges as
    # folds and do not assume intermediate frame indices match the flight mesh.
    last = frames[-1]
    segments = []
    for e, kind, source in zip(last['edges_vertices'], last['op:edges_kind'], last['op:edges_crease_operation_ids']):
        if kind == 'true_crease':
            segments.append({'material_uv_public_m': [last['op:material_uv_m'][i] for i in e],
                             'operation_id': ','.join(source)})
    public = np.array(material_fold['vertices_coords'])
    display_regions = [{'id': str(i), 'half': 0, 'uv': np.column_stack([public[f, 1], .105-public[f, 0]]),
                        'xyz': np.array(material_fold['file_frames'][0]['vertices_coords'])[f]}
                       for i, f in enumerate(material_fold['faces_vertices'])]
    classified = frame(display_regions, 'final-flight-mesh-classification', segments)
    # frame() duplicates cell vertices. Transfer the classification by UV pair
    # onto the unmodified conforming flight-mesh vertex indices.
    by_pair = {}
    for e, kind in zip(classified['edges_vertices'], classified['op:edges_kind']):
        pair = tuple(sorted(tuple(np.round(classified['op:material_uv_m'][i], 13)) for i in e))
        by_pair[pair] = kind
    final_edges = sorted({tuple(sorted((a, b))) for f in material_fold['faces_vertices']
                          for a, b in zip(f, f[1:]+f[:1])})
    final_kinds = [by_pair[tuple(sorted(tuple(np.round(public[i], 13)) for i in e))] for e in final_edges]
    material_fold['edges_vertices'] = [list(e) for e in final_edges]
    material_fold['edges_assignment'] = ['B' if k == 'paper_boundary' else 'U' if k == 'true_crease' else 'F' for k in final_kinds]
    material_fold['op:edges_kind'] = final_kinds
    outputs = {
        'dart-replay.frames.fold': {'file_spec': 1.2, 'file_creator': 'dart hinge replay',
                                   'file_classes': ['singleModel', 'diagrams'], **frames[0],
                                   'file_frames': frames[1:]},
        'dart-replay.final.fold': material_fold,
        'dart-replay.ui.json': {
            'schema': 'openphysics:dart-replay-ui-v0', 'units': 'm',
            'warning': 'states use frame-local vertices and faces; only final_flight_mesh matches reference 50-vertex indices',
            'rendering': {'true_crease': 'draw as crease', 'paper_boundary': 'draw as paper edge',
                          'triangulation_or_partition': 'hide in crease display',
                          'mountain_valley_motion': 'per-layer incremental motion, not absolute final FOLD angle'},
            'states': frames,
            'final_flight_mesh': {'vertices_coords': material_fold['file_frames'][0]['vertices_coords'],
                                  'material_uv_m': material_fold['vertices_coords'],
                                  'faces_vertices': material_fold['faces_vertices'],
                                  'edges_vertices': material_fold['edges_vertices'],
                                  'edges_kind': final_kinds,
                                  'edges_assignment': material_fold['edges_assignment']}},
        'dart-replay.operations.json': {'schema': 'openphysics:dart-replay-v0',
                                        'units': 'm', 'operations': operations},
        'dart-replay.receipt.json': {
            'status': 'supported-dart-replay-control-passed', 'operation_count': len(operations),
            'reference_path': '../examples/dart-keel.fold',
            'reference_sha256': hashlib.sha256(target_path.read_bytes()).hexdigest(),
            'replayer_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'verified': ['deterministic directed-axis rigid operations', 'resolved all-layer halfspace selection',
                         'split area conservation and lineage', 'material area and connectivity',
                         'per-region isometry', 'material vertex-on-edge C0 seams',
                         'canonical final material correspondence', 'three negative controls'],
            'unverified': ['continuous collision avoidance', 'physically admissible overlapping layer order',
                           'finite paper thickness and bend radius', 'aero adapter geometry binding',
                           'universal folding operation coverage', 'flight performance'],
            'final_material_match': match, 'negative_controls': negatives,
            'max_step_seam_gap_m': max(s['checks']['max_seam_gap_m'] for s in operations),
            'max_step_squared_metric_error_m2': max(s['checks']['max_squared_metric_error_m2'] for s in operations),
            'final_region_count': len(pieces), 'final_state_digest': digest(serialize(pieces))}}
    for name, document in outputs.items():
        (ROOT/name).write_text(json.dumps(document, indent=2)+'\n')
    print(json.dumps(outputs['dart-replay.receipt.json'], indent=2))


if __name__ == '__main__':
    main()
