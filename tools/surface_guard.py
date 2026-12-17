"""Local preflight for v0.1 shapes, before zero-tip regularization."""
import numpy as np
from shapely.geometry import Polygon
from shapely import union_all

class UnresolvedCoverage(ValueError):
    pass

def audit(shape):
    groups=[]
    def locate(n,p):
        for g in groups:
            if np.linalg.norm(np.cross(g['n'],n))<1e-8 and abs(g['n']@(p-g['o']))<1e-8:
                return g
        return None
    def poly(g,t):
        return Polygon((t-g['o'])@g['basis'])
    for tri in np.asarray(shape['midsurface_xyz'])[shape['faces']]:
        a,b,c=tri
        n=np.cross(b-a,c-a)
        if not np.isfinite(n).all() or np.linalg.norm(n)<1e-14:
            raise UnresolvedCoverage('Bad source triangle')
        n/=np.linalg.norm(n)
        g=locate(n,a)
        if g is None:
            u=(b-a)/np.linalg.norm(b-a)
            g=dict(n=n,o=a,basis=np.column_stack([u,np.cross(n,u)]),paper=[],strips=[],area=0.)
            groups.append(g)
        g['paper'].append(poly(g,tri))
    for wing in shape['airplane'].wings:
        chord,_,n=wing.patch_frame
        a,b=wing.xsecs
        v,w=np.asarray(a.xyz_le),np.asarray(b.xyz_le)
        g=locate(n,v)
        if g is None:raise UnresolvedCoverage('Aerodynamic plane lacks paper')
        t=np.array([v,w,w+b.chord*chord,v+a.chord*chord])
        if not np.isfinite(t).all() or np.max(abs((t-g['o'])@g['n']))>2e-8:
            raise UnresolvedCoverage('Off-plane section')
        g['strips'].append(poly(g,t))
        g['area']+=float(wing.area())
    report=[]
    for g in groups:
        src=union_all(g['paper'],grid_size=1e-9)
        dst=union_all(g['strips'],grid_size=1e-9)
        tol=max(1e-8,src.area*1e-4)
        overlap=sum(p.area for p in g['strips'])-dst.area
        mismatch=src.symmetric_difference(dst).area
        residual=abs(src.area-g['area'])
        errors=np.array([abs(overlap),mismatch,residual])
        if not np.isfinite(errors).all():raise UnresolvedCoverage('Nonfinite area')
        report.append(dict(physical_m2=src.area,applied_m2=g['area'],duplicate_m2=max(0.,overlap),
                           mismatch_m2=mismatch,tolerance_m2=tol,ok=bool(errors.max()<=tol)))
    if not report:raise UnresolvedCoverage('Empty surface')
    return report

def require_coverage(shape):
    try:
        rows=audit(shape)
    except Exception as exc:
        raise UnresolvedCoverage('Unable to verify plane coverage: '+str(exc)) from exc
    if not all(r['ok'] for r in rows):
        raise UnresolvedCoverage('Aerodynamic surface mismatch: '+str([r for r in rows if not r['ok']]))
    return rows


def check_partitions(engine, shape):
    """Inspect the actual span strips used to compile each nonzero force term."""
    shape = engine.prepare_symmetric_airfoils(engine.connect_shape(engine.adapt(shape)))
    adapt = engine.adapt
    checks = []
    def checked(partition, *args, **kwargs):
        checks.append(require_coverage(partition))
        return adapt(partition, *args, **kwargs)
    engine.adapt = checked
    try:
        engine.compile_shape(shape)
    finally:
        engine.adapt = adapt
    if not checks:
        raise UnresolvedCoverage('Missing force partitions')
    return checks


def inspect_design(source):
    """Rebuild the actual v0.1 strips from a trusted local copy of the design."""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory
    kit = Path(__file__).resolve().parents[1] / 'kit'
    sys.path.insert(0, str(kit))
    from preflight import check
    from warm_session import ReplaySession
    check()
    with TemporaryDirectory() as cache:
        session = ReplaySession(kit/'runtime/baseline', adapter=kit/'origin_adapter.py',
                                font_cache=Path(cache))
        doc, digest = session.engine.read(source)
        g = session.runner.verify(doc)['evaluator_geometry']
        shape = session.engine.build(g['spatial_xyz_m'], g['triangles'], g['material_uv_m'], 'guard')
        planes = require_coverage(shape)
        partitions = check_partitions(session.engine, shape)
        return dict(status='coverage-checked', source_sha256=digest, planes=planes,
                    force_partitions=partitions)


if __name__ == '__main__':
    import argparse
    import json
    from pathlib import Path
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('design',type=Path)
    args=cli.parse_args()
    try:
        print(json.dumps(inspect_design(args.design),allow_nan=False,indent=2))
    except Exception as exc:
        print(json.dumps(dict(status='unresolved',reason=str(exc),score_m=None)))
        raise SystemExit(1)
