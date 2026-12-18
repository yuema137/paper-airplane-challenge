"""v1.0 stack-aware spanwise skin friction and blunt-edge pressure drag.

The section (strip) model sees only the flow component in each section plane
(chord and normal directions) and a single 110 um sheet. It therefore omits

1. skin friction from the spanwise component of the tangential flow, and
2. pressure drag on the blunt exposed faces of the folded stack: the faces
   normal to the span (spanwise ends) for every layer, and the extra layers
   (2..k) of every edge, whose thickness the single-sheet section ignores.

This module adds exactly those terms, as one fixed CasADi function of the same
state vector [V, alpha, beta, p, q, r] used by the section model. Chordwise
section drag, lift and moments are unchanged.

Formulas (SI, air relative velocity w at each element, geometry axes):

* Flat-plate friction (Hoerner, Fluid-Dynamic Drag, 1965, ch. 2, eqs. for the
  laminar Blasius plate and the Prandtl-Schlichting transitional plate):
      Cf = max(1.328 / sqrt(Re), 0.074 / Re**0.2 - 1742 / Re),  Re >= 1e3
  with Re = (|w_c| L_c + |w_s| L_s) / nu, L_c and L_s the chordwise and
  spanwise extents of the connected footprint containing the element.
  Added force per element of footprint area A (two wetted sides):
      F = 0.5 rho (2 A) Cf |w_t| w_s s_hat,   |w_t| = sqrt(w_c^2 + w_s^2)
  The friction elements cover only the stacked part of each footprint, where
  two or more paper layers overlap (coverage >= 2). Single-sheet regions get
  no spanwise friction, as in v0.1: adding it there made long-glide designs
  switch between flight modes (see kit/MODEL.md).
* Blunt edge face of height h (stack layers exposed at that boundary times
  110 um) and length l, in-plane unit normal n_hat:
      F = 0.5 rho (C_pair / 2) h l |v_n| v_n n_hat
  C_pair = 1.0 is the drag of a front face plus its base, referred to the
  frontal area h l, for a long rectangular section parallel to the flow
  (Hoerner 1965 ch. 3, two-dimensional rectangular sections and blunt bases).
  Each exposed face carries half of the pair value, so a front and rear face
  together give C_pair. For the first layer v_n = (n_hat.s_hat)(s_hat.w),
  the spanwise part only; for layers 2..k v_n = n_hat.w.

Edges that lie on the footprint of another plane (creases into another panel,
T-junctions with a keel) are not exposed and carry no edge drag.
"""
import hashlib
import numpy as np
import casadi as ca
import shapely
from shapely.geometry import Polygon, Point, box
from shapely.ops import polygonize, unary_union

VERSION = 'paper-v1.0-stack-drag-1'
PAPER_THICKNESS_M = 110e-6
C_PAIR = 1.0
CELL_M = .02
RE_FLOOR = 1e3
GRID = 1e-9
COINCIDENT_M = 1e-7
EPS_SPEED_M_S = 1e-6


def plane_frame(n):
    """Same chord/span/normal construction as the section model's plane_wings."""
    n = np.round(np.asarray(n, float), 10); n = n / np.linalg.norm(n)
    mag = np.linalg.norm(n[1:])
    span = np.array([0., n[2], -n[1]]) / mag if mag > 1e-8 else np.array([0., 0., 1.])
    chord = np.cross(span, n); chord /= np.linalg.norm(chord)
    return chord, span, n


def _snap(xy):
    return np.round(np.asarray(xy) / GRID) * GRID


def _areal(geom):
    """Keep only the polygonal part of an overlay result (drop lines and points)."""
    parts = [q for q in shapely.get_parts(geom) if q.geom_type in ('Polygon', 'MultiPolygon') and q.area > 0]
    if not parts:
        return Polygon()
    return parts[0] if len(parts) == 1 else shapely.union_all(parts, grid_size=GRID)


def stack_geometry(groups):
    """Per plane: footprint union, and the superlevel sets of layer coverage."""
    planes = []
    for g in groups:
        chord, span, n = plane_frame(g['n'])
        d = float(np.median(np.concatenate(g['triangles']) @ n))
        tris = [Polygon(_snap(np.c_[t @ chord, t @ span])) for t in g['triangles']]
        tris = [p for p in tris if p.area > 1e-14]
        # Superlevel sets S_k = {coverage >= k}, built by adding one triangle
        # at a time: S_k <- S_k U (S_(k-1) n t), with S_0 the whole plane.
        # Exact set operations on a 1 nm grid; no point-in-polygon tests.
        levels = []
        for t in tris:
            levels.append(Polygon())
            for k in range(len(levels) - 1, -1, -1):
                below = t if k == 0 else _areal(shapely.intersection(levels[k - 1], t, grid_size=GRID))
                levels[k] = _areal(shapely.union(levels[k], below, grid_size=GRID))
        levels = [L for L in levels if L.area > 1e-12]
        paper = sum(p.area for p in tris); counted = sum(L.area for L in levels)
        if not np.isclose(paper, counted, rtol=1e-4, atol=1e-10):
            raise ValueError('stack coverage does not reproduce the paper area')
        planes.append(dict(chord=chord, span=span, n=n, d=d, levels=levels, layers=len(levels)))
    return planes


def _parts(geom):
    return [p for p in shapely.get_parts(geom) if p.geom_type == 'Polygon' and p.area > 1e-14]


def _on_other_plane(x, index, planes):
    for j, q in enumerate(planes):
        if j == index or abs(float(q['n'] @ x) - q['d']) > COINCIDENT_M:
            continue
        if q['levels'][0].distance(Point(float(x @ q['chord']), float(x @ q['span']))) <= COINCIDENT_M:
            return True
    return False


def elements(groups):
    """Deterministic skin cells and edge segments in the aerodynamic frame."""
    planes = stack_geometry(groups)
    skin = []; edges = []
    for index, P in enumerate(planes):
        c, s, n, d = P['chord'], P['span'], P['n'], P['d']
        to3 = lambda u, v: u * c + v * s + d * n
        # Spanwise friction only where two or more layers overlap (S_2); the
        # Reynolds lengths stay those of the whole connected footprint.
        stacked = P['levels'][1] if len(P['levels']) > 1 else Polygon()
        for part in _parts(P['levels'][0]):
            u0, v0, u1, v1 = part.bounds
            Lc, Ls = u1 - u0, v1 - v0
            if stacked.is_empty:
                continue
            spart = _areal(shapely.intersection(part, stacked, grid_size=GRID))
            if spart.is_empty:
                continue
            for i in range(int(np.floor(u0 / CELL_M)), int(np.ceil(u1 / CELL_M))):
                for j in range(int(np.floor(v0 / CELL_M)), int(np.ceil(v1 / CELL_M))):
                    cell = spart.intersection(box(i * CELL_M, j * CELL_M, (i + 1) * CELL_M, (j + 1) * CELL_M))
                    if cell.area <= 1e-12:
                        continue
                    centroid = cell.centroid
                    skin.append(dict(x=to3(centroid.x, centroid.y), chord=c, span=s,
                                     area=float(cell.area), Lc=float(Lc), Ls=float(Ls)))
        for level, region in enumerate(P['levels'], start=1):
            for part in _parts(region):
                part = shapely.geometry.polygon.orient(part, 1.)
                for ring in [part.exterior, *part.interiors]:
                    xy = np.asarray(ring.coords)
                    for a, b in zip(xy[:-1], xy[1:]):
                        e = b - a; length = float(np.hypot(*e))
                        if length < 1e-10:
                            continue
                        normal = (e[1] * c - e[0] * s) / length
                        pieces = max(1, int(np.ceil(length / CELL_M)))
                        for k in range(pieces):
                            m = a + (k + .5) / pieces * e
                            x = to3(*m)
                            if _on_other_plane(x, index, planes):
                                continue
                            edges.append(dict(x=x, normal=normal, span=s, level=level,
                                              height=PAPER_THICKNESS_M, length=length / pieces))
    return planes, skin, edges


def build_function(groups, xyz_ref, op_point_factory):
    """CasADi function u -> [F_b, M_b] of the added terms only."""
    planes, skin, edges = elements(groups)
    u = ca.MX.sym('state', 6)
    op = op_point_factory(u)
    rho = float(op.atmosphere.density()); nu = float(op.atmosphere.kinematic_viscosity())
    W = ca.vertcat(*op.convert_axes(-u[0], 0, 0, from_axes='wind', to_axes='geometry'))
    O = ca.vertcat(*op.convert_axes(u[3], u[4], u[5], from_axes='body', to_axes='geometry'))
    ref = np.asarray(xyz_ref, float)
    def project(D, R):
        # Air velocity relative to a point: W + (R - ref) x Omega (AeroBuildup convention).
        # d.(r x O) = O.(d x r)
        D = np.asarray(D, float).reshape(-1, 3); R = np.asarray(R, float).reshape(-1, 3) - ref
        return ca.mtimes(ca.DM(D), W) + ca.mtimes(ca.DM(np.cross(D, R)), O)
    F = ca.MX.zeros(3); M = ca.MX.zeros(3)
    def accumulate(f, D, R):
        nonlocal F, M
        D = np.asarray(D, float).reshape(-1, 3); R = np.asarray(R, float).reshape(-1, 3) - ref
        F = F + ca.mtimes(ca.DM(D.T), f)
        M = M + ca.mtimes(ca.DM(np.cross(R, D).T), f)
    if skin:
        X = np.array([e['x'] for e in skin]); C = np.array([e['chord'] for e in skin]); S = np.array([e['span'] for e in skin])
        A = np.array([e['area'] for e in skin]); Lc = np.array([e['Lc'] for e in skin]); Ls = np.array([e['Ls'] for e in skin])
        wc = project(C, X); ws = project(S, X)
        ac = ca.sqrt(wc**2 + EPS_SPEED_M_S**2); as_ = ca.sqrt(ws**2 + EPS_SPEED_M_S**2)
        wt = ca.sqrt(wc**2 + ws**2 + EPS_SPEED_M_S**2)
        Re = ca.fmax((ac * ca.DM(Lc) + as_ * ca.DM(Ls)) / nu, RE_FLOOR)
        cf = ca.fmax(1.328 / ca.sqrt(Re), .074 / Re**.2 - 1742. / Re)
        f = .5 * rho * 2 * ca.DM(A) * cf * wt * ws
        accumulate(f, S, X)
    if edges:
        X = np.array([e['x'] for e in edges]); N = np.array([e['normal'] for e in edges]); S = np.array([e['span'] for e in edges])
        first = np.array([e['level'] == 1 for e in edges])
        V = np.where(first[:, None], (np.sum(N * S, axis=1))[:, None] * S, N)
        h = np.array([e['height'] * e['length'] for e in edges])
        vn = project(V, X)
        f = .5 * rho * (C_PAIR / 2) * ca.DM(h) * ca.sqrt(vn**2 + EPS_SPEED_M_S**2) * vn
        accumulate(f, N, X)
    Fb = op.convert_axes(F[0], F[1], F[2], from_axes='geometry', to_axes='body')
    Mb = op.convert_axes(M[0], M[1], M[2], from_axes='geometry', to_axes='body')
    fn = ca.Function('paper_v1_stack_drag_FM', [u], [ca.vertcat(*Fb, *Mb)])
    summary = dict(version=VERSION, c_pair=C_PAIR, paper_thickness_m=PAPER_THICKNESS_M, cell_m=CELL_M,
                   air_density_kg_m3=rho, kinematic_viscosity_m2_s=nu, skin_elements=len(skin),
                   edge_elements=len(edges), planes=len(planes), max_layers=max(p['layers'] for p in planes),
                   wetted_area_m2=2 * float(sum(e['area'] for e in skin)),
                   exposed_edge_face_area_m2=float(sum(e['height'] * e['length'] for e in edges)),
                   compiled_sha256=hashlib.sha256(fn.serialize().encode()).hexdigest())
    return fn, summary
