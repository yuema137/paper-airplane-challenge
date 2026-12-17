"""Exploratory direct AeroBuildup on all material-derived planar strips.

The ASB triangular-tip Re=0 evaluates no meaningful section coefficient.
Its interpolation weight is exactly zero. A finite dummy coefficient call
there avoids 0*NaN, without creating a finite chord or filling any gap.
"""
from pathlib import Path
import sys,copy
import numpy as np
import aerosandbox as asb
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'multisection-pilot'))
from surfaces import submission

class ZeroTipAirfoil(asb.Airfoil):
    dummy_Re=10000.
    def get_aero_from_neuralfoil(self,*args,**kwargs):
        re=kwargs.get('Re')
        if re is not None and float(np.asarray(re))==0:
            kwargs['Re']=self.dummy_Re
        return super().get_aero_from_neuralfoil(*args,**kwargs)

def prepare(key,dummy_re=10000.):
    doc,receipt,shape=submission(key)
    return doc,receipt,adapt(shape,dummy_re)

def adapt(shape,dummy_re=10000.):
    changes=[];before=sum(float(w.area())for w in shape['airplane'].wings)
    for w in shape['airplane'].wings:
        for i,x in enumerate(w.xsecs):
            if x.chord<1e-12:
                changes.append(dict(wing=w.name,section=i,old_chord_m=x.chord,new_chord_m=0.))
                x.chord=0.
                af=ZeroTipAirfoil(name=x.airfoil.name,coordinates=x.airfoil.coordinates)
                af.dummy_Re=dummy_re;x.airfoil=af
        if w.xsecs[0].chord<w.xsecs[-1].chord:
            w.xsecs=list(reversed(w.xsecs))
    after=sum(float(w.area())for w in shape['airplane'].wings)
    shape['multiwing_tip_handling']=dict(zero_tip_changes=changes,area_before_m2=before,area_after_m2=after,area_change_m2=after-before,dummy_Re=dummy_re,all_planes_retained=True,gaps_filled=False)
    return shape

class SumLocalBuildup(asb.AeroBuildup):
    def run(self):
        cs=[self.wing_aerodynamics(w,include_induced_drag=True)for w in self.airplane.wings]
        fg=np.sum([c.F_g for c in cs],axis=0);mg=np.sum([c.M_g for c in cs],axis=0)
        return dict(F_g=fg.tolist(),M_g=mg.tolist(),
            F_b=self.op_point.convert_axes(*fg,from_axes='geometry',to_axes='body'),
            M_b=self.op_point.convert_axes(*mg,from_axes='geometry',to_axes='body'))
