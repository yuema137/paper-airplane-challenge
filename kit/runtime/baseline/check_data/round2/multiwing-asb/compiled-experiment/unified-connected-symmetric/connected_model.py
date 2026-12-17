"""Research-only physically shared crease graph, ASB connected multisection wings.
All dynamics and aerodynamic formulas remain upstream. Branches stay separated.
"""
from pathlib import Path
import sys,copy,numpy as np,aerosandbox as asb
P=Path(__file__).resolve().parent;sys.path[:0]=[str(P.parent/'partition-repair-v4'),str(P.parents[1])]
from chained_model import ChainedPlanarWing
from surfaces import planar_groups
TOL=2e-8
class ConnectedWing(ChainedPlanarWing):
 def __init__(self,*args,section_frames,chord_axes,**kwargs):
  self.section_frames=section_frames;self.chord_axes=chord_axes
  super().__init__(*args,chord_axis=section_frames[0][0],span_axis=section_frames[0][1],normal_axis=section_frames[0][2],span_length=1.,**kwargs)
 def _compute_frame_of_section(self,index):return self.section_frames[index]
 def _compute_frame_of_WingXSec(self,index):
  index=index%len(self.xsecs);c=self.chord_axes[index];i=min(index,len(self.section_frames)-1);n=self.section_frames[i][2];s=np.cross(n,c);s/=np.linalg.norm(s);n=np.cross(c,s);return c,s,n
 def spans(self):return [abs(float(np.dot(b.xyz_le-a.xyz_le,f[1])))for a,b,f in zip(self.xsecs[:-1],self.xsecs[1:],self.section_frames)]
 def aerodynamic_center(self,chord_fraction=.25,_sectional=False):
  values=[]
  for i,(a,b,m)in enumerate(zip(self.xsecs[:-1],self.xsecs[1:],self.macs())):
   c=self.chord_axes[i]+self.chord_axes[i+1];c/=np.linalg.norm(c);values.append(a.xyz_le+(b.xyz_le-a.xyz_le)*(a.chord+2*b.chord)/(3*(a.chord+b.chord))+chord_fraction*m*c)
  return values if _sectional else sum(a*v for a,v in zip(self.area(_sectional=True),values))/self.area()
 def mean_sweep_angle(self,x_nondim=.25):
  arc=np.r_[0,np.cumsum(self.spans())];ch=np.array([s.chord for s in self.xsecs]);root=np.mean(arc[abs(ch-ch.max())<=1e-12]);values=[]
  for i,(a,b)in enumerate(zip(self.xsecs[:-1],self.xsecs[1:])):
   d=b.xyz_le-a.xyz_le+x_nondim*(b.chord*self.chord_axes[i+1]-a.chord*self.chord_axes[i]);sign=1 if(arc[i]+arc[i+1])/2>=root else-1;values.append(float(np.degrees(np.arcsin(np.clip(sign*d[0]/np.linalg.norm(d),-1,1)))))
  return sum(a*v for a,v in zip(self.area(_sectional=True),values))/self.area()
 def mean_dihedral_angle(self,x_nondim=.25):return 0. # ASB non-symmetric wing does not use this in effective span.
class SharedCreases:
 def __init__(self,shape):
  xyz=np.asarray(shape['midsurface_xyz']);uv=np.asarray(shape['material_uv']);faces=np.asarray(shape['faces']);groups=planar_groups(xyz,faces);self.edges=[]
  for face in faces:
   t=xyz[face];n=np.cross(t[1]-t[0],t[2]-t[0]);n/=np.linalg.norm(n)
   if n[np.argmax(abs(n))]<0:n=-n
   d=float(n@t[0]);plane=next(i for i,g in enumerate(groups)if np.linalg.norm(g['n']-n)<1e-8 and abs(g['d']-d)<1e-8)
   for a,b in [(0,1),(1,2),(2,0)]:self.edges.append(dict(plane=plane,u=uv[face[[a,b]]],x=xyz[face[[a,b]]]))
 def coverage(self,p1,p2,le,te):
  direction=te-le;length=np.linalg.norm(direction)
  if length<=TOL:return 0.
  direction/=length;chosen={p1:[],p2:[]}
  for e in self.edges:
   if e['plane']not in chosen:continue
   t=(e['x']-le)@direction;off=(e['x']-le)-t[:,None]*direction
   if np.max(np.linalg.norm(off,axis=1))<=TOL and t.max()>=-TOL and t.min()<=length+TOL:chosen[e['plane']].append(e)
  intervals=[]
  for a in chosen[p1]:
   u=a['u'][1]-a['u'][0];norm=np.linalg.norm(u)
   if norm<1e-12:continue
   for b in chosen[p2]:
    off=b['u']-a['u'][0];cross=abs(off[:,0]*u[1]-off[:,1]*u[0])/norm
    if cross.max()>1e-10:continue
    t=off@u/(norm*norm);lo=max(0.,float(t.min()));hi=min(1.,float(t.max()))
    if hi<=lo:continue
    uu=a['u'][0]+np.array([lo,hi])[:,None]*u;xa=a['x'][0]+np.array([lo,hi])[:,None]*(a['x'][1]-a['x'][0]);v=b['u'][1]-b['u'][0];tv=(uu-b['u'][0])@v/(v@v);xb=b['x'][0]+tv[:,None]*(b['x'][1]-b['x'][0])
    if np.max(np.linalg.norm(xa-xb,axis=1))>TOL:continue
    s=(xa-le)@direction;left=max(0.,float(s.min()));right=min(length,float(s.max()))
    if right>left:intervals.append((left,right))
  end=0.;covered=0.
  for a,b in sorted(intervals):
   if a>end+TOL: # any real uncovered portion prevents full-crease credit
    return covered/length
   if b>end:covered+=b-max(end,a);end=b
  return min(1.,covered/length)
def connect_shape(shape):
 parts=shape['airplane'].wings;recs=shape['sections'];ends=[]
 for i,(w,r)in enumerate(zip(parts,recs)):
  for j in [0,1]:
   s=w.xsecs[j];ends.append(dict(part=i,side=j,plane=r['plane'],le=np.asarray(s.xyz_le),te=np.asarray(s.xyz_le)+s.chord*w.patch_frame[0],section=s))
 parent=list(range(len(ends)))
 def find(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 def union(i,j):parent[find(j)]=find(i)
 creases=SharedCreases(shape);joins=[]
 for i,a in enumerate(ends):
  if np.linalg.norm(a['te']-a['le'])<=TOL:continue
  for j,b in enumerate(ends[:i]):
   if np.linalg.norm(a['le']-b['le'])>TOL or np.linalg.norm(a['te']-b['te'])>TOL:continue
   if a['plane']==b['plane']:
    if a['part']!=b['part'] and np.linalg.norm(a['le']-b['le'])<=1e-11 and np.linalg.norm(a['te']-b['te'])<=1e-11:union(i,j)
    continue
   coverage=creases.coverage(a['plane'],b['plane'],(a['le']+b['le'])/2,(a['te']+b['te'])/2)
   if coverage>=1-TOL/max(np.linalg.norm(a['te']-a['le']),TOL):union(i,j);joins.append(dict(planes=[a['plane'],b['plane']],crease_coverage_fraction=coverage,parts=[a['part'],b['part']]))
 nodes={};endpoint_nodes=[]
 for i,e in enumerate(ends):nodes.setdefault(find(i),[]).append(i)
 roots=sorted(nodes);ids={root:i for i,root in enumerate(roots)};points=[]
 for root in roots:
  es=[ends[i]for i in nodes[root]];le=np.mean([e['le']for e in es],axis=0);te=np.mean([e['te']for e in es],axis=0);points.append((le,te))
 adjacency={i:[]for i in range(len(roots))};edge_nodes=[]
 for i in range(len(parts)):
  a,b=ids[find(2*i)],ids[find(2*i+1)]
  if a==b:raise ValueError('join tolerance would collapse a nonzero wing section')
  edge_nodes.append((a,b));adjacency[a].append(i);adjacency[b].append(i)
 continuation={};matching_reports=[]
 for node,edges in adjacency.items():
  if len(edges)<2:continue
  if len(edges)==2:pairs=[tuple(edges)];bestcost=0.;secondcost=None
  else:
   le,te=points[node];chord=(te-le)/np.linalg.norm(te-le);center=(le+te)/2;tangents={}
   for edge in edges:
    aa,bb=edge_nodes[edge];other=bb if aa==node else aa;ol,ot=points[other];d=(ol+ot)/2-center;d-=chord*np.dot(d,chord);length=np.linalg.norm(d)
    if length<1e-14:raise ValueError('branch has degenerate outward span tangent')
    tangents[edge]=d/length
   costs={(min(a,b),max(a,b)):1+float(np.clip(tangents[a]@tangents[b],-1,1))for a in edges for b in edges if a<b};work=[0]
   def match(remaining):
    if not remaining:
     work[0]+=1
     if work[0]>10000:raise ValueError('branch matching work budget exceeded')
     yield [],0.;return
    first=remaining[0]
    for j in range(1,len(remaining)):
     other=remaining[j];key=(min(first,other),max(first,other))
     for rest,cost in match(remaining[1:j]+remaining[j+1:]):yield [key]+rest,cost+costs[key]
   candidates=[]
   leftovers=edges if len(edges)%2 else [None]
   for unmatched in leftovers:
    rest=[e for e in edges if e!=unmatched]
    for pp,cost in match(rest):
     candidates.append((cost,tuple(sorted(pp))))
     candidates=sorted(candidates)[:2]
   bestcost,pairs=candidates[0];secondcost=candidates[1][0]if len(candidates)>1 else None
   if secondcost is not None and secondcost-bestcost<=1e-8:raise ValueError(f'ambiguous physical branch continuation: degree={len(edges)}, costs={bestcost:.9g},{secondcost:.9g}')
  for a,b in pairs:continuation[node,a]=b;continuation[node,b]=a
  if len(edges)>2:matching_reports.append(dict(node=node,degree=len(edges),pairs=[list(p)for p in pairs],unpaired=[e for e in edges if(node,e)not in continuation],turning_cost=bestcost,second_best_cost=secondcost))
 used=set();paths=[]
 def walk(node,edge):
  path=[]
  while edge not in used:
   used.add(edge);a,b=edge_nodes[edge];other=b if node==a else a;path.append((edge,node,other));node=other
   if(node,edge)not in continuation:break
   nextedge=continuation[node,edge]
   if nextedge in used:break
   edge=nextedge
  return path
 for node,edges in adjacency.items():
  for edge in edges:
   if(node,edge)not in continuation and edge not in used:paths.append(walk(node,edge))
 if len(used)!=len(parts):raise ValueError('closed section cycle requires a separate wing grouping rule')
 wings=[];records=[]
 for path in paths:
  nodeids=[path[0][1]]+[entry[2]for entry in path];xsecs=[];axes=[];frames=[]
  for k,node in enumerate(nodeids):
   le,te=points[node];old=ends[nodes[roots[node]][0]]['section'];s=copy.deepcopy(old);s.xyz_le=le;s.chord=float(np.linalg.norm(te-le));axis=(te-le)/s.chord if s.chord>1e-14 else parts[path[min(k,len(path)-1)][0]].patch_frame[0];xsecs.append(s);axes.append(axis)
  for edge,_,_ in path:frames.append(parts[edge].patch_frame)
  w=ConnectedWing(name=f'physical-connected-wing-{len(wings)}',symmetric=False,xsecs=xsecs,section_frames=frames,chord_axes=axes);wings.append(w);records.append(dict(parts=[p[0]for p in path],planes=sorted(set(recs[p[0]]['plane']for p in path)),sections=len(path),area_m2=float(w.area())))
 before=sum(float(w.area())for w in parts);after=sum(float(w.area())for w in wings)
 if abs(before-after)>max(1e-9,before*1e-6):raise ValueError('cross-plane connection changed area beyond tolerance')
 shape['airplane'].wings=wings;shape['chain_merging']=dict(original_strip_count=len(parts),merged_wing_count=len(wings),area_before_m2=before,area_after_m2=after,area_difference_m2=after-before,records=records)
 shape['cross_plane_connection']=dict(joined_cross_plane_pairs=joins,join_tolerance_m=TOL,material_adjacency='shared original UV crease covering the common 3D chord',branch_nodes=sum(len(edges)>2 for edges in adjacency.values()),branch_rule='unique minimum-turning pairing of outward span tangents; ambiguous ties unresolved',branch_matching_reports=matching_reports,records=records)
 return shape
