import sys,math,json,unittest
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P));import continuous_guard as c
import test_portable_folds as f

class CriticalTests(unittest.TestCase):
 def test_a4_crossing_missed_by_sample_grid(self):
  design=json.loads((P/'narrow-valid-179.json').read_text())
  self.assertFalse(c.fold_guard.check(design)['continuous_collision_free_certified'])
  with self.assertRaisesRegex(ValueError,'critical fold motion crosses transversely') as rejection:
   c.check(design)
  self.assertGreater(rejection.exception.witness['intersection_length_m'],.052)
 def test_coefficients_match_rigid_rotations(self):
  rng=np.random.default_rng(20261216)
  for _ in range(30):
   A=rng.normal(size=(3,3));B=rng.normal(size=(3,3));origin=rng.normal(size=3);axis=rng.normal(size=3);axis/=np.linalg.norm(axis);coeff=c.coefficients(A,B,origin,axis)
   for theta in [-3.,-.47,.2,1.5,4.9]:
    R=c.rotate(A,origin,axis,math.degrees(theta));nR=np.cross(R[1]-R[0],R[2]-R[0]);nB=np.cross(B[1]-B[0],B[2]-B[0]);values=list((R-B[0])@nB)+list((B-R[0])@nR)
    for i in range(3):
     for j in range(3):values.append(np.dot(R[(i+1)%3]-R[i],np.cross(B[j]-R[i],B[(j+1)%3]-B[j])))
    np.testing.assert_allclose(coeff@np.array([1,math.cos(theta),math.sin(theta)]),values,atol=2e-13,rtol=1e-12)
 def test_narrow_crossing_between_samples(self):
  theta=math.radians(-7.5);center=np.array([math.cos(theta),math.sin(theta),0.]);A=center+np.array([[-.02,-.005,0],[.02,-.005,0],[0,.005,0]])
  B=np.array([[1,-.003,-.01],[1,.003,-.01],[1,0,.01]])
  m=dict(id='moving',xyz=A);s=dict(id='stationary',xyz=B)
  for angle in [0,15]:self.assertFalse(c.find_transverse_intersections([{**m,'xyz':c.rotate(A,np.zeros(3),np.array([0.,0.,1.]),angle)},s]))
  hit=c.pair_search(m,s,np.zeros(3),np.array([0.,0.,1.]),15,c.Budget())
  self.assertIsNotNone(hit);self.assertGreater(hit['angle_deg'],0);self.assertLess(hit['angle_deg'],15)
  self.assertGreater(hit['intersection_length_m'],.001)
 def test_coordinate_rotation_and_translation_preserve_witness(self):
  A=np.array([[1.,-.15,0.],[1.02,-.15,0.],[1.01,-.13,0.]])
  # Reuse the deliberately narrow witness geometry for a coordinate change.
  theta=math.radians(-7.5);A=np.array([math.cos(theta),math.sin(theta),0.])+np.array([[-.02,-.005,0],[.02,-.005,0],[0,.005,0]])
  B=np.array([[1,-.003,-.01],[1,.003,-.01],[1,0,.01]])
  z=np.array([0.,0.,1.]);zero=np.zeros(3)
  one=c.pair_search(dict(id='a',xyz=A),dict(id='b',xyz=B),zero,z,15,c.Budget())
  axis=np.array([1.,2.,3.]);axis/=np.linalg.norm(axis);shift=np.array([.3,-.2,.4])
  Ar=c.rotate(A,zero,axis,123)+shift;Br=c.rotate(B,zero,axis,123)+shift;zr=c.rotate(z[None,:],zero,axis,123)[0]
  two=c.pair_search(dict(id='a',xyz=Ar),dict(id='b',xyz=Br),shift,zr,15,c.Budget())
  self.assertIsNotNone(two)
  self.assertAlmostEqual(one['angle_deg'],two['angle_deg'],places=9)
  self.assertAlmostEqual(one['intersection_length_m'],two['intersection_length_m'],places=11)
 def test_invalid_original_rejected_before_event_search(self):
  design,_=f.two_corner_doc(-150.)
  with self.assertRaises(ValueError):c.check(design)
 def test_shared_crease_not_rejected(self):self.assertIsNone(c.check(f.folded_doc(90))['critical_guard']['witness'])
 def test_hidden_full_fold_crossing_detected(self):
  design,_=f.two_corner_doc(-180.);self.assertRaises(ValueError,c.check,design)
 def test_opposite_direction_not_rejected(self):
  design,_=f.two_corner_doc(180.);self.assertIsNone(c.check(design)['critical_guard']['witness'])
 def test_budget_unresolved(self):
  with self.assertRaises(RuntimeError):c.pair_search(dict(id='a',xyz=np.eye(3)),dict(id='b',xyz=np.eye(3)),np.zeros(3),np.array([1.,0,0]),90,c.Budget(pairs=0))
 def test_close_roots_retained(self):
  roots=c.roots([-math.cos(1e-7),1,0],-1.,1.,c.Budget());self.assertEqual(len(roots),2);self.assertLess(roots[0],roots[1])
if __name__=='__main__':unittest.main(verbosity=2)
