"""Merge adjacent exact cross-sections; reuse upstream multisection wing aerodynamics.
No gap is filled. Chains stop where endpoints or branching cease to match.
Zero-tip geometry uses algebraically equivalent finite formulas.
"""
from pathlib import Path
import sys,copy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import adapter
from surfaces import PlanarWing
class ChainedPlanarWing(PlanarWing):
 def spans(self):return [abs(float(np.dot(b.xyz_le-a.xyz_le,self.patch_frame[1])))for a,b in zip(self.xsecs[:-1],self.xsecs[1:])]
 def area(self,type='planform',include_centerline_distance=False,_sectional=False):
  if type=='planform':
   values=[s*(a.chord+b.chord)/2 for s,a,b in zip(self.spans(),self.xsecs[:-1],self.xsecs[1:])]
   return values if _sectional else sum(values)
  return super().area(type,include_centerline_distance,_sectional)
 def span(self,type='yz',include_centerline_distance=False,_sectional=False):
  if type=='yz':return self.spans()if _sectional else sum(self.spans())
  return super().span(type,include_centerline_distance,_sectional)
 def macs(self):return [2*(a.chord*a.chord+a.chord*b.chord+b.chord*b.chord)/(3*(a.chord+b.chord))for a,b in zip(self.xsecs[:-1],self.xsecs[1:])]
 def mean_aerodynamic_chord(self):return sum(a*m for a,m in zip(self.area(_sectional=True),self.macs()))/self.area()
 def aerodynamic_center(self,chord_fraction=.25,_sectional=False):
  values=[a.xyz_le+(b.xyz_le-a.xyz_le)*(a.chord+2*b.chord)/(3*(a.chord+b.chord))+chord_fraction*m*self.patch_frame[0]for a,b,m in zip(self.xsecs[:-1],self.xsecs[1:],self.macs())]
  return values if _sectional else sum(a*v for a,v in zip(self.area(_sectional=True),values))/self.area()
 def taper_ratio(self):return min(self.xsecs[0].chord,self.xsecs[-1].chord)/max(x.chord for x in self.xsecs)
 def mean_sweep_angle(self,x_nondim=.25):
  v=np.array([float(x.xyz_le@self.patch_frame[1])for x in self.xsecs]);c=np.array([x.chord for x in self.xsecs]);root=float(np.mean(v[np.abs(c-c.max())<=1e-12]));values=[]
  for a,b,va,vb in zip(self.xsecs[:-1],self.xsecs[1:],v[:-1],v[1:]):
   delta=b.xyz_le-a.xyz_le+x_nondim*(b.chord-a.chord)*self.patch_frame[0];direction=1 if(((va+vb)/2-root)*(vb-va))>=0 else-1;values.append(float(np.degrees(np.arcsin(np.clip(direction*delta[0]/np.linalg.norm(delta),-1,1)))))
  return sum(a*v for a,v in zip(self.area(_sectional=True),values))/self.area()
 def mean_dihedral_angle(self,x_nondim=.25):return float(np.degrees(np.arctan2(self.patch_frame[1][2],self.patch_frame[1][1])))
def endpoint(x):return np.r_[x.xyz_le,x.chord,x.twist]
def merge_shape(shape):
 before=shape['airplane'].wings;groups={}
 for w,r in zip(before,shape['sections']):groups.setdefault(r['plane'],[]).append(w)
 wings=[];records=[]
 for plane,parts in groups.items():
  outgoing={};incoming={};nodes=[]
  def node(x):
   value=endpoint(x);hits=[i for i,p in enumerate(nodes)if np.max(abs(value[:4]-p[:4]))<=1e-11 and abs(value[4]-p[4])<=1e-9]
   if len(hits)>1:raise ValueError('ambiguous endpoint match at geometry tolerance')
   if hits:return hits[0]
   nodes.append(value);return len(nodes)-1
  for i,w in enumerate(parts):outgoing.setdefault(node(w.xsecs[0]),[]).append(i);incoming.setdefault(node(w.xsecs[-1]),[]).append(i)
  used=set()
  for start in sorted(range(len(parts)),key=lambda i:float(parts[i].xsecs[0].xyz_le@parts[i].patch_frame[1])):
   if start in used:continue
   chain=[start];used.add(start)
   while True:
    end=node(parts[chain[-1]].xsecs[-1]);targets=outgoing.get(end,[])
    if len(targets)!=1 or len(incoming.get(end,[]))!=1 or targets[0]in used:break
    chain.append(targets[0]);used.add(targets[0])
   first=parts[start];xsecs=[first.xsecs[0]]+[parts[i].xsecs[-1]for i in chain]
   wing=ChainedPlanarWing(name=f'plane{plane}-chain{len(wings)}',symmetric=False,xsecs=xsecs,chord_axis=first.patch_frame[0],span_axis=first.patch_frame[1],normal_axis=first.patch_frame[2],span_length=sum(parts[i].patch_span for i in chain));wings.append(wing);records.append(dict(plane=plane,original_strip_count=len(chain),cross_sections=len(xsecs),area_m2=float(wing.area())))
 area_before=sum(float(w.area())for w in before);area_after=sum(float(w.area())for w in wings)
 if abs(area_before-area_after)>max(1e-12,area_before*1e-10):raise ValueError('chain merging changed area')
 shape['airplane'].wings=wings;shape['chain_merging']=dict(endpoint_xyz_chord_tolerance_m=1e-11,endpoint_twist_tolerance_deg=1e-9,original_strip_count=len(before),merged_wing_count=len(wings),area_before_m2=area_before,area_after_m2=area_after,area_difference_m2=area_after-area_before,records=records,gaps_filled=False,plane_groups_merged=False)
 return shape
