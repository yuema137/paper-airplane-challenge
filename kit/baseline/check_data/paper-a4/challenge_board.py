"""Replay-only flight challenges. Never awards an official score."""
import numpy as np
from scipy.spatial.transform import Rotation
from ring_event import check_ring_passage
from boomerang_segment import first_return

def flight_events(t):
    if t['distance_m'] is None or t['time_s'] is None:return []
    from field_events import events as field
    from stunt_events import events as stunts
    from skywriting import events as glyphs
    s=np.array(t['states'])
    if len(s)<2:return []
    p=s[:,1:4]*[1,-1,-1]
    dist=np.linalg.norm(p[:,:2]-p[0,:2],axis=1)
    hits=[]
    def add(kind,i,value=1,unit='count',time=None,view='side'):
        hits.append(dict(kind=kind,time_s=float(s[i,0] if time is None else time),value=float(value),unit=unit,view=view))
    add('Distance',-1,dist[-1],'m')
    if s[-1,0]>=5:add('Hang time',-1,s[-1,0],'s')
    add('Reach the sky',p[:,2].argmax(),p[:,2].max(),'m')
    if t['speed_m_s']<=5:add('Gentle throw',-1,dist[-1],'m')
    if dist[-1]>=5:
        add('Soft landing',-1,np.linalg.norm(p[-1]-p[-2])/(s[-1,0]-s[-2,0]),'m/s')
    if p[-1,0]>=10:add('Straight flight',-1,abs(p[:,1]).max(),'m',view='top')
    returned=first_return(t)
    if returned is not None and returned.get('kind')=='Boomerang':hits.append(returned)
    low=(p[:,2]>=.2)&(p[:,2]<=.5)
    best=run=0
    for j,delta in enumerate(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1),1):
        run=run+delta if low[j] and low[j-1] else 0
        if run>best:best,end=run,j
    if best>=.5:add('Low flight',end,best,'m')
    if p[:,0].max()>4.95:
        pts=(np.einsum('nij,kj->nki',Rotation.from_quat(s[:,4:]).as_matrix(),t['vertices'])+s[:,None,1:4])*[1,-1,-1]
        tri=pts[:,np.asarray(t['faces'])]
        for name,rings in [('Single hoop',[(5,1.5,.35)]),('Thread three hoops',[(2,1.7,.55),(3.5,1.7,.5),(5,1.5,.45)])]:
            last=-1
            for x,z,r in rings:
                band=np.where((pts[:,:,0].max(axis=1)>=x))[0]
                if not len(band):break
                start=max(0,band[0]-1)
                res=check_ring_passage(s[start:,0],tri[start:],plane_x_m=x,center_yz_m=(0,z),inner_radius_m=r)
                if res['status']!='passed':break
                sec=res['complete_passage_time_bracket_s'][1]
                if sec<=last:break
                last=sec
            else:add(name,0,time=last)
    for item in stunts(t)+glyphs(t)+field(t):
        if item['kind']=='Single arch' and (p[-1,0]<5 or not 2.25<=p[:,2].max()<=2.75):continue
        if item['kind']=='Wave':
            end=wave_end(p)
            if end is None:continue
            item=dict(item,time_s=float(s[end,0]))
        hits.append(item)
    return sorted(hits,key=lambda a:a['time_s'])


def wave_end(p):
    # Each full valley-peak-valley excursion must move downrange.
    start=peak=low=0
    rising=False
    count=0
    for i in range(1,len(p)+1):
        if rising:
            if i<len(p) and p[i,2]>p[peak,2]:peak=i
            if i<len(p) and p[peak,2]-p[i,2]>=.15:
                rising=False
                low=i
            continue
        if i<len(p) and p[i,2]<p[low,2]:low=i
        if i<len(p) and p[i,2]-p[low,2]<.15:continue
        if peak>start:
            forward=p[low,0]-p[start,0]
            retreat=np.maximum(0,-np.diff(p[start:low+1,0])).sum()
            count=count+1 if forward>=.5 and retreat<=.05*forward else 0
            if count>=2:return low
        start,peak,rising=low,i,True
    return None
