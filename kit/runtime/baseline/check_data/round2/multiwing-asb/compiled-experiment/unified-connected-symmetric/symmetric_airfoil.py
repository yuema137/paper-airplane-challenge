"""Use upstream Kulfan/NeuralFoil with an explicitly symmetric paper profile.
Avoid Airfoil.normalize's arbitrary choice between two leading rectangle corners.
"""
import hashlib,numpy as np,aerosandbox as asb
class SymmetricZeroTip(asb.KulfanAirfoil):
 def get_aero_from_neuralfoil(self,*args,**kwargs):
  kwargs['Re']=10000.
  return super().get_aero_from_neuralfoil(*args,**kwargs)
def prepare_symmetric_airfoils(shape):
 cache={};rows=[]
 for wing in shape['airplane'].wings:
  for i,x in enumerate(wing.xsecs):
   coordinates=np.asarray(x.airfoil.coordinates,float);key=(hashlib.sha256(coordinates.tobytes()).hexdigest(),x.chord==0.)
   if key not in cache:
    source=asb.Airfoil(name='symmetric paper rectangle',coordinates=coordinates);fit=source.to_kulfan_airfoil(normalize_coordinates=False,use_leading_edge_modification=False);weights=(np.asarray(fit.upper_weights)-np.asarray(fit.lower_weights))/2
    if float(fit.TE_thickness)<0:raise ValueError('negative fitted paper thickness')
    cls=SymmetricZeroTip if x.chord==0. else asb.KulfanAirfoil
    af=cls(name='symmetric paper CST, fixed centerline',upper_weights=weights,lower_weights=-weights,leading_edge_weight=0.,TE_thickness=float(fit.TE_thickness))
    cache[key]=af;rows.append(dict(profile_sha256=key[0],zero_tip=key[1],old_coordinate_normalizer_rotation_deg=float(source.normalize(return_dict=True)['rotation_angle']),upper_weights=weights.tolist(),lower_weights=(-weights).tolist(),leading_edge_weight=0.,TE_thickness=float(fit.TE_thickness)))
   x.airfoil=cache[key]
 shape['symmetric_airfoil_definition']=dict(method='upstream Kulfan fit in original centerline, no coordinate normalization or LEM, exact mirrored weights',profiles=rows)
 return shape
