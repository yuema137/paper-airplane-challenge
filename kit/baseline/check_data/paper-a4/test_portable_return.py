import copy
import unittest
from boomerang_segment import first_return


def trial(points,times=None):
    times=times or list(range(len(points)))
    states=[[t,x,-y,-z,0,0,0,1]for t,(x,y,z) in zip(times,points)]
    return dict(states=states,time_s=times[-1],distance_m=1.)


class SegmentReturn(unittest.TestCase):
 def test_between_saved_frames(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.05,.2995,1.5),(-.05,.2995,1.5),(-1,.5,.1)])
    e=first_return(t);self.assertIsNotNone(e);self.assertEqual(e['segment_index'],2)
    self.assertTrue(2<e['time_s']<2.5)
 def test_exact_tangent_is_closed_sphere_hit(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.05,.3,1.5),(-.05,.3,1.5),(-1,.5,.1)])
    e=first_return(t);self.assertEqual(e['time_s'],2.5)
 def test_just_outside_tangent_misses(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.05,.30000000000000004,1.5),(-.05,.30000000000000004,1.5),(-1,.5,.1)])
    self.assertIsNone(first_return(t))
 def test_ground_return_does_not_count(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.1,0,.1),(0,0,0)])
    self.assertIsNone(first_return(t))
 def test_final_frame_only_contact_rejected(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.3,0,1.5)])
    self.assertIsNone(first_return(t))
 def test_entry_before_final_frame_counts(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.1,0,1.5)])
    e=first_return(t);self.assertTrue(1<e['time_s']<2)
 def test_must_depart_first(self):
    t=trial([(0,0,1.5),(.1,0,1.5),(-.1,0,1.5),(.2,0,1.5)])
    self.assertIsNone(first_return(t))
 def test_three_metres_horizontal_not_vertical(self):
    t=trial([(0,0,1.5),(0,0,5),(.1,0,1.5),(1,0,.1)])
    self.assertIsNone(first_return(t))
 def test_depart_exact_three_metres(self):
    t=trial([(0,0,1.5),(3,0,1.5),(.1,0,1.5),(1,0,.1)])
    self.assertIsNotNone(first_return(t))
 def test_earliest_return_used(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.1,0,1.5),(2,0,1.5),(.1,0,1.5),(1,0,.1)])
    self.assertEqual(first_return(t)['segment_index'],1)
 def test_unfinished_no_award(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.1,0,1.5)])
    t['time_s']=None;self.assertIsNone(first_return(t))
 def test_monotone_times_required(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.1,0,1.5)],[0,1,1])
    with self.assertRaises(ValueError):first_return(t)
 def test_translation_invariance(self):
    points=[(0,0,1.5),(3.1,0,1.5),(.1,0,1.5),(1,0,.1)]
    a=first_return(trial(points));b=first_return(trial([(x+4,y+2,z+1)for x,y,z in points]))
    self.assertAlmostEqual(a['time_s'],b['time_s'])
 def test_does_not_mutate(self):
    t=trial([(0,0,1.5),(3.1,0,1.5),(.1,0,1.5),(1,0,.1)]);a=copy.deepcopy(t)
    first_return(t);self.assertEqual(t,a)

if __name__=='__main__':unittest.main(verbosity=2)
