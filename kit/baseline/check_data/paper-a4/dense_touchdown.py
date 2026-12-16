"""Conservative first-contact screening on SciPy RK45 dense polynomials.

This encloses the stored polynomial, not the exact differential-equation solution.
All binary64 arithmetic is rounded outward with nextafter. Contact or a possible
tangency before the event's time bracket makes the flight unresolved.
"""
import math
import numpy as np

def down(x):return np.nextafter(x,-np.inf)
def up(x):return np.nextafter(x,np.inf)
def point(x):
    a=np.asarray(x,dtype=float)
    return a,a
def add(a,b):return down(a[0]+b[0]),up(a[1]+b[1])
def neg(a):return -a[1],-a[0]
def mul(a,b):
    p=np.array([a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1]])
    return down(np.min(p,axis=0)),up(np.max(p,axis=0))
def power_product(a,b):
    n=len(a[0])+len(b[0])-1
    lo=np.zeros(n);hi=np.zeros(n)
    for i in range(len(a[0])):
        for j in range(len(b[0])):
            x=mul((a[0][i],a[1][i]),(b[0][j],b[1][j]))
            lo[i+j],hi[i+j]=add((lo[i+j],hi[i+j]),x)
    return lo,hi
def pad(a,n):return np.pad(a[0],(0,n-len(a[0]))),np.pad(a[1],(0,n-len(a[1])))
def bernstein(a,n=None):
    n=a[0].shape[-1]-1 if n is None else n
    widths=[(0,0)]*(a[0].ndim-1)+[(0,n+1-a[0].shape[-1])]
    a=np.pad(a[0],widths),np.pad(a[1],widths)
    lo=np.zeros_like(a[0]);hi=np.zeros_like(a[1])
    for k in range(n+1):
        for j in range(k+1):
            ratio=math.comb(k,j)/math.comb(n,j)
            factor=(down(ratio),up(ratio))
            lo[...,k],hi[...,k]=add((lo[...,k],hi[...,k]),mul((a[0][...,j],a[1][...,j]),factor))
    return lo,hi
def split(b):
    lo,hi=b;lo=lo.copy();hi=hi.copy();n=lo.shape[-1]-1
    ll=[lo[...,0]];lh=[hi[...,0]];rl=[lo[...,-1]];rh=[hi[...,-1]]
    for _ in range(n):
        lo,hi=mul(add((lo[...,:-1],hi[...,:-1]),(lo[...,1:],hi[...,1:])),point(.5))
        ll.append(lo[...,0]);lh.append(hi[...,0]);rl.append(lo[...,-1]);rh.append(hi[...,-1])
    return (np.stack(ll,axis=-1),np.stack(lh,axis=-1)),(np.stack(rl[::-1],axis=-1),np.stack(rh[::-1],axis=-1))

def restrict_prefix(b,x):
    """Enclose polynomial restricted from [0,1] to [0,x], with x interval."""
    lo,hi=b;lo=lo.copy();hi=hi.copy();ll=[lo[...,0]];lh=[hi[...,0]]
    for _ in range(lo.shape[-1]-1):
        lo,hi=add(mul((lo[...,:-1],hi[...,:-1]),add(point(1.),neg(x))),mul((lo[...,1:],hi[...,1:]),x))
        ll.append(lo[...,0]);lh.append(hi[...,0])
    return np.stack(ll,axis=-1),np.stack(lh,axis=-1)

def _coeff(interpolant):
    if type(interpolant).__name__!='RkDenseOutput' or interpolant.Q.shape!=(13,4):
        raise ValueError('only thirteen-state RK45 quartic dense output is supported')
    q=mul(point(interpolant.Q),point(interpolant.h))
    return (np.c_[interpolant.y_old,q[0]],np.c_[interpolant.y_old,q[1]])

def _norm_and_rot(c):
    q=[(c[0][i],c[1][i])for i in range(6,10)]
    xx,yy,zz,ww=[power_product(x,x)for x in q]
    norm=add(add(xx,yy),add(zz,ww))
    # Third row of the normalized xyzw quaternion rotation, times norm^2.
    rx=mul(add(power_product(q[0],q[2]),neg(power_product(q[3],q[1]))),point(2.))
    ry=mul(add(power_product(q[1],q[2]),power_product(q[3],q[0])),point(2.))
    rz=add(add(ww,zz),neg(add(xx,yy)))
    return norm,(rx,ry,rz)

def check_first_contact(solution,vertices,*,method='RK45',event_time=None,time_tolerance_s=1e-10,max_nodes=20000,max_depth=48):
    """Return a JSON-safe decision. No failed or uncertain check earns a score."""
    report=dict(status='unresolved',scope='stored RK45 dense polynomial with outward-rounded Bernstein bounds',
        exact_ODE_enclosure=False,event_time_tolerance_s=time_tolerance_s,checked_intervals=0,
        subdivisions=0,fast_radius_exclusions=0,vertex_exclusions=0)
    try:
        if method!='RK45':raise ValueError('method has no first-contact dense-polynomial checker')
        if solution.sol is None:raise ValueError('missing dense output')
        v=np.unique(np.asarray(vertices,float),axis=0)
        if v.ndim!=2 or v.shape[1]!=3 or len(v)==0 or not np.isfinite(v).all():raise ValueError('invalid collision vertices')
        r2=point(np.zeros(len(v)))
        for k in range(3):r2=add(r2,mul(point(v[:,k]),point(v[:,k])))
        radius=up(np.sqrt(np.max(r2[1])))
        stop=float(solution.t[-1])
        if event_time is not None:
            if not math.isfinite(event_time)or abs(event_time-stop)>time_tolerance_s:raise ValueError('event does not match integration endpoint')
            stop=max(float(solution.t[0]),event_time-time_tolerance_s)
            report['event_time_bracket_s']=[stop,event_time+time_tolerance_s]
        report['prefix_end_s']=stop
        for interp in solution.sol.interpolants:
            if interp.t_old>=stop:break
            c=_coeff(interp)
            h=(-c[1][2],-c[0][2]);hb=bernstein(h)
            end=min(stop,float(interp.t))
            # Division encloses its own rounded reciprocal as well.
            ratio=mul(add(point(end),neg(point(interp.t_old))),(down(1./interp.h),up(1./interp.h)))
            if not 0<=ratio[0]<=ratio[1] or ratio[0]>1+1e-12:raise ValueError('dense-output interval mismatch')
            ratio=(max(0.,float(ratio[0])),float(ratio[1]))
            hb=restrict_prefix(hb,ratio)
            if not np.isfinite(hb).all():raise ValueError('nonfinite enclosure')
            if np.min(hb[0])>radius:
                qb=restrict_prefix(bernstein((c[0][6:10],c[1][6:10])),ratio)
                if np.isfinite(qb).all()and np.any(np.all(qb[0]>0,axis=-1)|np.all(qb[1]<0,axis=-1)):
                    report['fast_radius_exclusions']+=1;report['checked_intervals']+=1;continue
            norm,rot=_norm_and_rot(c);nb=restrict_prefix(bernstein(norm),ratio)
            common=neg(power_product((c[0][2],c[1][2]),norm))
            lo=np.repeat(common[0][None,:],len(v),axis=0);hi=np.repeat(common[1][None,:],len(v),axis=0)
            for k in range(3):
                term=pad(rot[k],len(common[0]))
                a=mul((term[0][None,:],term[1][None,:]),point(v[:,k,None]))
                lo,hi=add((lo,hi),neg(a))
            # Convert each vertex polynomial once, then use de Casteljau.
            gap=restrict_prefix(bernstein((lo,hi)),ratio)
            stack=[(gap,nb,0)]
            while stack:
                gap,normb,depth=stack.pop();report['subdivisions']+=1
                if report['subdivisions']>max_nodes:raise ValueError('Bernstein work budget exhausted')
                if not np.isfinite(gap).all()or not np.isfinite(normb).all():raise ValueError('nonfinite Bernstein enclosure')
                if np.min(normb[0])>0 and np.min(gap[0])>0:
                    report['vertex_exclusions']+=1;continue
                if np.any(gap[1][...,0]<0)or np.any(gap[1][...,-1]<0):raise ValueError('earlier ground penetration enclosed')
                if depth>=max_depth:raise ValueError('possible earlier contact or tangency')
                gl,gr=split(gap);nl,nr=split(normb)
                stack.append((gr,nr,depth+1));stack.append((gl,nl,depth+1))
            report['checked_intervals']+=1
        report['status']='clear-prefix' if event_time is not None else 'clear-through-end'
        report['reason']='all checked polynomial vertex gaps strictly positive before the event bracket' if event_time is not None else 'all checked polynomial vertex gaps strictly positive'
    except (ValueError,ArithmeticError,IndexError,AttributeError,TypeError)as e:
        report['reason']=str(e)
    return report
