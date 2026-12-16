"""Fixed-reference smoke run using AeroSandbox aerodynamics and 6DOF equations.

This does not evaluate printable designs or establish aerodynamic accuracy.
Reference dimensions and inertias below are creator control choices, not rules.
Geometry is adapted from the pinned MIT-licensed official source alongside this.
"""
import argparse
import copy
import csv
import hashlib
import importlib.metadata
import inspect
import json
import math
import os
from pathlib import Path
import platform
import runpy
import time

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('MPLBACKEND', 'Agg')

import aerosandbox as asb
import numpy as np
from scipy.integrate import solve_ivp
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
KEYS = ['x_e','y_e','z_e','u_b','v_b','w_b','phi','theta','psi','p','q','r']


def scalar(x):
    return float(np.asarray(x).reshape(-1)[0])


def geometry(scale):
    plane = copy.deepcopy(runpy.run_path(str(HERE/'reference-sources/peters_glider.py'))['airplane'])
    for wing in plane.wings:
        for xs in wing.xsecs:
            xs.xyz_le = np.asarray(xs.xyz_le)*scale
            xs.chord *= scale
    for fuse in plane.fuselages:
        for xs in fuse.xsecs:
            xs.xyz_c = np.asarray(xs.xyz_c)*scale
            xs.width *= scale
            xs.height *= scale
    # Airplane caches its normalization references at construction; scale these too.
    plane.s_ref *= scale**2
    plane.b_ref *= scale
    plane.c_ref *= scale
    plane.xyz_ref = np.array([.07,0,0])*scale
    return plane


def run(max_step,rtol,output):
    started = time.monotonic()
    driver_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    scale, mass, height, speed = .15, .005, 1.5, 6.
    plane = geometry(scale)
    # Declared synthetic control inertia. No uniform-material reconstruction claim.
    props = asb.MassProperties(mass=mass, Ixx=.10*mass*scale**2,
                               Iyy=.02*mass*scale**2,Izz=.12*mass*scale**2)
    vertices, faces = plane.mesh_body(method='tri')
    body_vertices = (np.asarray(vertices)-np.asarray(plane.xyz_ref))*np.array([-1,1,-1])
    # Nonzero roll exercises lateral dynamics, with zero initial angular velocity.
    phi,theta,psi = np.radians([2.,4.,0.])
    rot = Rotation.from_euler('ZYX',[psi,theta,phi])
    ub,vb,wb = rot.inv().apply([speed,0,0])
    initial = np.array([0.,0.,-height,ub,vb,wb,phi,theta,psi,0.,0.,0.])
    diagnostics = {'calls':0,'alpha_abs_max_deg':0.,'beta_abs_max_deg':0.,
                   'velocity_min_m_s':float('inf'),'velocity_max_m_s':0.}

    def rhs(t,state):
        dyn = asb.DynamicsRigidBody3DBodyEuler(mass_props=props,**dict(zip(KEYS,state)))
        u,v,w = state[3:6]
        velocity = float(np.linalg.norm([u,v,w]))
        alpha = math.degrees(math.atan2(w,u))
        beta = math.degrees(math.asin(float(np.clip(v/max(velocity,1e-12),-1,1))))
        diagnostics['calls'] += 1
        diagnostics['alpha_abs_max_deg'] = max(diagnostics['alpha_abs_max_deg'],abs(alpha))
        diagnostics['beta_abs_max_deg'] = max(diagnostics['beta_abs_max_deg'],abs(beta))
        diagnostics['velocity_min_m_s'] = min(diagnostics['velocity_min_m_s'],velocity)
        diagnostics['velocity_max_m_s'] = max(diagnostics['velocity_max_m_s'],velocity)
        op = asb.OperatingPoint(atmosphere=asb.Atmosphere(altitude=0, temperature_deviation=10),velocity=max(velocity,1e-8),alpha=alpha,beta=beta,
                               p=state[9],q=state[10],r=state[11])
        aero = asb.AeroBuildup(airplane=plane,op_point=op,xyz_ref=plane.xyz_ref).run()
        dyn.add_force(*[scalar(x) for x in aero['F_b']],axes='body')
        dyn.add_moment(*[scalar(x) for x in aero['M_b']],axes='body')
        dyn.add_gravity_force(g=9.80665)
        ds=dyn.state_derivatives()
        values=np.array([scalar(ds[k]) for k in KEYS])
        if not np.all(np.isfinite(values)):
            raise ValueError('Non-finite state derivative')
        return values

    def ground(t,state):
        rot=Rotation.from_euler('ZYX',[state[8],state[7],state[6]])
        return -float(state[2]+np.max(rot.apply(body_vertices)[:,2]))
    ground.terminal,ground.direction=True,-1

    def chart_limit(t,state):
        return abs(math.cos(state[7]))-.1
    chart_limit.terminal,chart_limit.direction=True,-1

    assert ground(0,initial)>0
    sol=solve_ivp(rhs,[0.,15.],initial,events=[ground,chart_limit],max_step=max_step,
                  rtol=rtol,atol=rtol*.01,dense_output=True)
    final=sol.y[:,-1]
    outcome='first-mesh-ground-contact' if len(sol.t_events[0]) else (
        'euler-chart-limit-unresolved' if len(sol.t_events[1]) else 'time-limit-unresolved')
    if not sol.success: outcome='integration-unresolved'
    times=np.unique(np.r_[np.arange(0.,sol.t[-1],.01),sol.t[-1]])
    states=sol.sol(times)
    output.mkdir(parents=True,exist_ok=True)
    with (output/'trajectory.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['t_s']+KEYS+['lowest_mesh_height_m'])
        for t,q in zip(times,states.T):writer.writerow([t]+q.tolist()+[ground(t,q)])
    np.savez_compressed(output/'reference_mesh.npz',vertices=vertices,faces=faces,
                        xyz_cg=plane.xyz_ref,body_vertices=body_vertices)
    result=dict(status='reference-smoke-only',outcome=outcome,success=bool(sol.success),
        elapsed_flight_s=float(sol.t[-1]),horizontal_displacement_m=float(np.linalg.norm(final[:2])),
        final_state=dict(zip(KEYS,final.tolist())),initial_state=dict(zip(KEYS,initial.tolist())),
        reference_scale=scale,mass_kg=mass,cg_geometry_m=np.asarray(plane.xyz_ref).tolist(),
        normalization={'area_m2':scalar(plane.s_ref),'span_m':scalar(plane.b_ref),
                       'chord_m':scalar(plane.c_ref)},
        inertia_kg_m2={k:scalar(getattr(props,k)) for k in ['Ixx','Iyy','Izz']},
        inertia_origin='creator-selected synthetic properties; not reconstructed from material',
        uniform_material_verified=False,aerodynamic_accuracy_validated=False,
        collision_model='first vertex contact of fixed piecewise-linear reference surface',
        collision_vertices=len(vertices),collision_faces=len(faces),
        integrator='SciPy solve_ivp RK45',rtol=rtol,atol=rtol*.01,max_step_s=max_step,
        air='still, asb default sea-level atmosphere',diagnostics=diagnostics,
        wall_seconds=time.monotonic()-started,python=platform.python_version(),
        packages={p:importlib.metadata.version(p) for p in ['aerosandbox','neuralfoil','casadi','numpy','scipy']})
    result['trajectory_sha256']=hashlib.sha256((output/'trajectory.csv').read_bytes()).hexdigest()
    result['implementation_hashes']={
        'driver':driver_hash,
        'geometry':hashlib.sha256((HERE/'reference-sources/peters_glider.py').read_bytes()).hexdigest(),
        'aerobuildup':hashlib.sha256(Path(inspect.getfile(asb.AeroBuildup)).read_bytes()).hexdigest(),
        'rigid_dynamics':hashlib.sha256(Path(inspect.getfile(asb.DynamicsRigidBody3DBodyEuler)).read_bytes()).hexdigest(),
    }
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--max-step',type=float,default=.02)
    parser.add_argument('--rtol',type=float,default=1e-5)
    parser.add_argument('--output',type=Path,default=HERE/'runs/reference3d-coarse')
    args=parser.parse_args()
    run(args.max_step,args.rtol,args.output)
