"""Compile the unchanged ASB numeric formula once for a fixed multiwing geometry."""
from pathlib import Path
import sys,time
import numpy as np
import casadi as ca
import aerosandbox as asb
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from adapter import ZeroTipAirfoil
OriginalBuildup=asb.AeroBuildup
class SymbolicZeroTipAirfoil(asb.Airfoil):
 dummy_Re=10000.
 def get_aero_from_neuralfoil(self,*args,**kwargs):
  # This airfoil is attached exclusively to exactly zero-chord endpoints.
  kwargs['Re']=self.dummy_Re
  return super().get_aero_from_neuralfoil(*args,**kwargs)
def compile_shape(shape):
 for wing in shape['airplane'].wings:
  for x in wing.xsecs:
   if isinstance(x.airfoil,ZeroTipAirfoil):
    if x.chord!=0:raise ValueError('dummy coefficient requires exactly zero tip')
    af=SymbolicZeroTipAirfoil(name=x.airfoil.name,coordinates=x.airfoil.coordinates);af.dummy_Re=x.airfoil.dummy_Re;x.airfoil=af
 t=time.monotonic();u=ca.MX.sym('state',6)
 op=asb.OperatingPoint(atmosphere=asb.Atmosphere(altitude=0, temperature_deviation=10),velocity=u[0],alpha=u[1],beta=u[2],p=u[3],q=u[4],r=u[5])
 analysis=OriginalBuildup(airplane=shape['airplane'],op_point=op,xyz_ref=shape['properties']['center_m'])
 cs=[analysis.wing_aerodynamics(w,include_induced_drag=True)for w in shape['airplane'].wings]
 fg=[sum(c.F_g[i]for c in cs)for i in range(3)];mg=[sum(c.M_g[i]for c in cs)for i in range(3)]
 a=dict(F_b=op.convert_axes(*fg,from_axes='geometry',to_axes='body'),M_b=op.convert_axes(*mg,from_axes='geometry',to_axes='body'))
 f=ca.vertcat(*a['F_b'],*a['M_b'])
 fn=ca.Function('fixed_multiwing_FM',[u],[f]);return fn,time.monotonic()-t
