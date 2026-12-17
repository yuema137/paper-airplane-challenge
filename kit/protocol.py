"""Five reproducible releases. Public body axes are forward, left, up."""
import copy, hashlib, math
from statistics import NormalDist
VERSION='gaussian-5-v1'
N=5
SEED='openphysics-paper-airplane/preview-01'
def error(seed,index,axis,sigma,retry=0):
    blob=f'{VERSION}|{seed}|{index}|{axis}|{retry}'.encode()
    bits=int.from_bytes(hashlib.sha256(blob).digest()[:8],'big')>>12
    return NormalDist().inv_cdf((bits+.5)/2**52)*sigma
def mul(q,r):
    w,x,y,z=q
    a,b,c,d=r
    return [w*a-x*b-y*c-z*d,w*b+x*a+y*d-z*c,w*c-x*d+y*a+z*b,w*d+x*c-y*b+z*a]
def draw(doc,i,seed=SEED):
    if type(i)!=int or not 0<=i<N:raise ValueError('trial index')
    out=copy.deepcopy(doc)
    launch=out['launch']
    elev=launch['elevation_deg']
    if not -90<=elev<=90:raise ValueError('nominal elevation')
    roll=error(seed,i,'roll',3)
    pitch=error(seed,i,'nose',3)
    for retry in range(128):
        throw=error(seed,i,'throw',1,retry)
        if -90<=elev+throw<=90:break
    else:raise ValueError('no feasible elevation')
    launch['elevation_deg']=elev+throw
    p,r=math.radians(-pitch)/2,math.radians(roll)/2
    q=mul(launch['attitude_quaternion_wxyz'],[math.cos(p),0,math.sin(p),0])
    launch['attitude_quaternion_wxyz']=mul(q,[math.cos(r),math.sin(r),0,0])
    return out,dict(trial=i+1,roll_deg=roll,nose_deg=pitch,throw_deg=throw,throw_redraws=retry)
