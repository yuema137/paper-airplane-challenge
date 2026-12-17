import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from types import SimpleNamespace as NS
import numpy as np
from surface_guard import require_coverage,UnresolvedCoverage
x,y,z=np.eye(3)
def strip(y0,y1,w=1):
    return NS(patch_frame=(x,y,z),xsecs=[NS(xyz_le=y*h,chord=w)for h in (y0,y1)],area=lambda:(y1-y0)*w)
def test(wings,expected):
    # Non-centred rectangle with one coincident triangular layer in reverse winding.
    shape=dict(midsurface_xyz=np.array([0*x,x,y,x+y]),faces=np.array([[0,1,2],[1,2,3],[2,1,0]]),airplane=NS(wings=wings))
    try:require_coverage(shape)
    except UnresolvedCoverage:assert not expected
    else:assert expected
test([strip(0,1)],True)
test([strip(0,.4),strip(.4,1)],True)
test([strip(0,.5),strip(0,.5)],False)
test([strip(0,1),strip(0,.1)],False)
test([strip(0,.9)],False)
test([strip(.2,1.2)],False)
print('6 coverage controls passed')

# Proxy-level faults must be detected even with a clean initial surface.
from surface_guard import check_partitions

def proxy_test(bad):
    engine=NS(adapt=lambda shape: shape,connect_shape=lambda s:s,prepare_symmetric_airfoils=lambda s:s)
    old=engine.adapt
    def compile_shape(_):
        strips=[strip(0,1)] if not bad else [strip(0,.5),strip(0,.5)]
        engine.adapt(dict(midsurface_xyz=np.array([0*x,x,y,x+y]),
                          faces=np.array([[0,1,2],[1,2,3]]),
                          airplane=NS(wings=strips)))
    engine.compile_shape=compile_shape
    try:check_partitions(engine,None)
    except UnresolvedCoverage:assert bad
    else:assert not bad
    assert engine.adapt is old
proxy_test(False)
proxy_test(True)
print('Both force partition controls passed')
