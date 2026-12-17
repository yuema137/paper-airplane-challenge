"""Research only. Origin-aligned grid with 8 nm boundary simplification."""
import inspect
def install(engine):
    canonical=engine.build.__globals__
    fn=canonical['plane_wings']
    code=inspect.getsource(fn)
    old='anchor=np.min(np.concatenate(projected),axis=0);grid=1e-9'
    new='anchor=np.zeros(2);grid=1e-9'
    assert code.count(old)==1
    marker='.simplify(grid,preserve_topology=True)'
    assert code.count(marker)==1
    code=code.replace(marker,'.simplify(8e-9,preserve_topology=True)')
    ns=dict(fn.__globals__)
    exec(compile(code.replace(old,new),'private_origin_plane_wings','exec'),ns)
    canonical['plane_wings']=ns['plane_wings']
    return dict(before=old,after=new,simplification_m=8e-9,scope='Diagnostic only. No forces averaged.')
