"""v1.0 model-validity diagnostic. It never changes a distance or a score.

For every saved flight it measures the fraction of flight time spent where the
thin-wing section model is outside its intended range:

* high body angle of attack: |alpha_b| > 20 deg, alpha_b = atan2(w_b, u_b) of
  the centre-of-mass velocity in the flight body axes (x forward, z down).
  Thin plates stall at about 8-15 deg; above about 20 deg the flow is
  separated and the section polars are post-stall extrapolations.
* spanwise-dominant flow: more than half of the planform area sees an in-plane
  flow whose angle from the chord direction (local sweep) exceeds 60 deg, i.e.
  |w_span| > tan(60 deg) |w_chord|. Simple-sweep (independence-principle) strip
  theory is normally used up to about 60 deg of sweep; beyond that the flow is
  mostly along the span and lift/drag are set by the v1.0 edge and friction
  terms rather than by the section polars.

A flight is outside validity at a sample when either condition holds. The
fractions are advisory only: they are reported for information and never hold,
unrank or change a score. Shape eligibility (tools/shape_guard.py in the
community repository) is the only hold mechanism.
"""
from pathlib import Path
import csv,math
import numpy as np

ALPHA_LIMIT_DEG=20.
SWEEP_LIMIT_DEG=60.
SPANWISE_AREA_FRACTION=.5
VERSION='paper-v1.0-validity-1'
ADVISORY_NOTE='Advisory only: reported for information. It never holds, unranks or changes a score. Shape eligibility (tools/shape_guard.py) is the only hold mechanism.'


def plane_axes(xyz,faces):
    """Area-weighted chord and span axes per plane, same construction as the model."""
    rows=[]
    for face in faces:
        t=xyz[face];n=np.cross(t[1]-t[0],t[2]-t[0]);a=np.linalg.norm(n)/2
        if a<=0:continue
        n=n/(2*a)
        if n[np.argmax(abs(n))]<0:n=-n
        n=np.round(n,10);n/=np.linalg.norm(n)
        mag=np.linalg.norm(n[1:]);span=np.array([0.,n[2],-n[1]])/mag if mag>1e-8 else np.array([0.,0.,1.])
        chord=np.cross(span,n);chord/=np.linalg.norm(chord)
        rows.append((a,chord,span))
    area=np.array([r[0]for r in rows]);return area/area.sum(),np.array([r[1]for r in rows]),np.array([r[2]for r in rows])


def flight(directory):
    directory=Path(directory)
    with np.load(directory/'paper_geometry.npz',allow_pickle=False)as g:
        xyz=np.asarray(g['midsurface_xyz']);faces=np.asarray(g['faces'])
    weight,chord,span=plane_axes(xyz,faces)
    with (directory/'trajectory.csv').open()as f:
        rows=list(csv.DictReader(f))
    v=np.array([[float(r['u_b']),float(r['v_b']),float(r['w_b'])]for r in rows])
    t=np.array([float(r['t_s'])for r in rows])
    alpha=np.degrees(np.arctan2(v[:,2],v[:,0]))
    vg=v*np.array([-1.,1.,-1.])  # flight body axes -> aerodynamic geometry axes
    wc=abs(vg@chord.T);ws=abs(vg@span.T)
    swept=ws>math.tan(math.radians(SWEEP_LIMIT_DEG))*wc
    spanwise=(swept*weight).sum(axis=1)>SPANWISE_AREA_FRACTION
    high=abs(alpha)>ALPHA_LIMIT_DEG
    # Samples are uniform (5 ms) except the final contact instant; weight by interval.
    dt=np.diff(t);w=np.r_[dt,0.];w=w/w.sum() if w.sum()>0 else np.full(len(t),1/len(t))
    frac=lambda m:float((w*m).sum())
    return dict(high_alpha_fraction=frac(high),spanwise_flow_fraction=frac(spanwise),
                outside_validity_fraction=frac(high|spanwise))


def assess(trials):
    flights=[flight(Path(trials)/str(i)/'flight')for i in range(1,6)]
    mean=sum(f['outside_validity_fraction']for f in flights)/len(flights)
    return dict(version=VERSION,alpha_limit_deg=ALPHA_LIMIT_DEG,sweep_limit_deg=SWEEP_LIMIT_DEG,
                spanwise_area_fraction=SPANWISE_AREA_FRACTION,
                flights=flights,mean_outside_validity_fraction=mean,advisory=ADVISORY_NOTE)
