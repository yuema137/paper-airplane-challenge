"""Portable 19-project rule acceptance, without gallery/archive fixtures.

These analytic *synthetic motion traces* test the event rules and medal gates.
They are deliberately not claimed to be aerodynamic solutions or attainable
paper-airplane designs. All positions below are public x-forward/y-left/z-up;
make() converts to the actual DATA NED/xyzw format. No detector is mocked.
Run: python -m unittest test_portable_challenges -v
"""
import copy
import math
import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from challenge_board import flight_events
from medal_rules import RULES, qualifies

TAU = 2 * math.pi


def make(position, duration=2., n=101, rotation=None, speed=10.):
    """position takes normalized time; rotation returns a native NED rotation."""
    states=[]
    for u in np.linspace(0.,1.,n):
        x,y,z=position(float(u))
        q=Rotation.identity() if rotation is None else rotation(float(u))
        states.append([float(u*duration),float(x),float(-y),float(-z),*q.as_quat().tolist()])
    x0,y0,_=position(0.); x1,y1,_=position(1.)
    return dict(states=states,distance_m=math.hypot(x1-x0,y1-y0),time_s=duration,
                speed_m_s=speed, vertices=[[-.02,-.02,0],[.02,-.02,0],[0,.02,0]],
                faces=[[0,1,2]])


def line(length=10.,duration=2.,height=1.5,lateral=0.,speed=10.):
    return make(lambda u:(length*u,lateral*u,height),duration,speed=speed)


def points(xyz,duration=2.,speed=10.):
    a=np.asarray(xyz,float)
    def position(u):
        at=u*(len(a)-1); i=min(int(at),len(a)-2); f=at-i
        return (1-f)*a[i]+f*a[i+1]
    return make(position,duration,n=len(a),speed=speed)


def fixtures():
    """Each project has its own positive and targeted near-miss/decoy."""
    f={
        'Distance':(line(10),line(9.999)),
        'Hang time':(line(2,duration=5),line(2,duration=4.999)),
        'Gentle throw':(line(3,speed=5),line(3,speed=5.001)),
        'Reach the sky':(line(2,height=5),line(2,height=4.999)),
        'Soft landing':(line(6,duration=3),line(6,duration=1)),
        'Low flight':(line(1,height=.3),line(.999,height=.3)),
        'Straight flight':(line(10,lateral=.1),line(10,lateral=.1001)),
        'Target landing':(line(10.5),line(10.5001)),
        'Clear the fence and land':(points([(0,0,1.5),(4.8,0,1.5),(5.2,0,1.5),(10,0,.03)]),
                   points([(0,0,1.5),(4.8,0,.999),(5.2,0,.999),(10,0,.03)])),
        'Single hoop':(line(6,height=1.5),line(6,height=1.86)),
        'Thread three hoops':(line(6,height=1.6),line(6,height=2.3)),
        'Boomerang':(points([(0,0,1.5),(3,0,2),(.1,0,1.5),(.05,0,1.5),(0,0,.03)]),
                 points([(0,0,1.5),(3,0,2),(.1,0,.1),(.05,0,.1),(0,0,.03)])),
        'Full roll':(make(lambda u:(2*u,0,3),rotation=lambda u:Rotation.from_rotvec([TAU*u,0,0])),
                    make(lambda u:(2*u,0,3),rotation=lambda u:Rotation.from_rotvec([math.radians(359)*u,0,0]))),
        'Horizontal orbit':(make(lambda u:(math.sin(TAU*u),1-math.cos(TAU*u),3)),
                    make(lambda u:(2*u,0,3),rotation=lambda u:Rotation.from_rotvec([0,0,TAU*u]))),
        'Vertical loop':(make(lambda u:(math.sin(TAU*u),0,3-math.cos(TAU*u))),
                    make(lambda u:(2*u,0,3),rotation=lambda u:Rotation.from_rotvec([0,TAU*u,0]))),
        'Inverted flight':(make(lambda u:(2*u,0,3),duration=.5,rotation=lambda u:Rotation.from_rotvec([math.pi,0,0])),
                make(lambda u:(2*u,0,3),duration=.499,rotation=lambda u:Rotation.from_rotvec([math.pi,0,0]))),
        'Single arch':(make(lambda u:(6*u,0,1.5+math.sin(math.pi*u))),
                make(lambda u:(6*u,0,1.5+.6*math.sin(math.pi*u)))),
        'Wave':(make(lambda u:(6*u,0,1.5+.4*math.sin(4*math.pi*u)),n=201),
                make(lambda u:(.4*u,0,1.5+.4*math.sin(4*math.pi*u)),n=201)),
        'S-shaped flight':(make(lambda u:(4*u,.6*math.sin(TAU*u),1.5)),
                 make(lambda u:(4*u,.1*math.sin(TAU*u),1.5))),
    }
    return f


def hit(kind,trial):
    selected=[e for e in flight_events(trial) if e['kind']==kind]
    return qualifies(kind,selected),selected


class PortableChallenges(unittest.TestCase):
    def test_catalog_is_exactly_nineteen(self):
        self.assertEqual(len(RULES),19)
        self.assertEqual(set(fixtures()),set(RULES))

    def test_unfinished_never_awards_any_project(self):
        for kind,(positive,_) in fixtures().items():
            with self.subTest(project=kind):
                t=copy.deepcopy(positive);t['time_s']=None
                self.assertEqual(flight_events(t),[])
                t=copy.deepcopy(positive);t['distance_m']=None
                self.assertEqual(flight_events(t),[])

    def test_quaternion_sign_alias_keeps_events(self):
        t=fixtures()['Full roll'][0]
        other=copy.deepcopy(t)
        for i,s in enumerate(other['states']):
            if i%3==0:s[4:8]=[-q for q in s[4:8]]
        self.assertEqual(flight_events(t),flight_events(other))

    def test_short_inverted_bouts_not_pooled_into_medal(self):
        self.assertFalse(qualifies('Inverted flight',[dict(value=.3),dict(value=.3)]))

    def test_nonfinite_values_cannot_earn_medal(self):
        for kind in RULES:
            for value in (float('nan'),float('inf'),-1.):
                with self.subTest(project=kind,value=value):
                    self.assertFalse(qualifies(kind,[dict(value=value)]))


def project_test(kind,index):
    def test(self):
        t=fixtures()[kind][index]
        accepted,events=hit(kind,t)
        if index==0:
            self.assertTrue(events,kind+' needs a genuine detector event')
            self.assertTrue(accepted,(kind,events))
            for e in events:
                self.assertTrue({'kind','time_s','value','unit'}<=set(e))
                self.assertGreaterEqual(e['time_s'],0)
                self.assertLessEqual(e['time_s'],t['time_s']+1e-9)
        else:
            self.assertFalse(accepted,(kind,events))
    return test

for number,kind in enumerate(RULES,1):
    for index,label in ((0,'positive'),(1,'negative')):
        method=project_test(kind,index)
        method.__doc__=kind+' '+label+' through flight_events AND qualifies'
        setattr(PortableChallenges,'test_%02d_%s_%s'%(number,label,kind),method)

if __name__=='__main__':unittest.main()
