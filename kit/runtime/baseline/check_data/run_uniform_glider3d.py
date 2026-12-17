"""Uniform-material reference pipeline; existing ASB force/rigid equations.

The small quaternion kinematics adapter avoids the existing Euler chart singularity.
Density, mass target and release values here are creator controls, not task rules.
"""
import argparse
import csv
import hashlib
import inspect
import json
import os
from pathlib import Path
import time
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('MPLBACKEND','Agg')
import aerosandbox as asb
import numpy as np
from scipy.integrate import solve_ivp
from scipy.spatial.transform import Rotation
from importlib.metadata import version
from material_geometry import canonical_material,solid_properties
from run_glider3d import geometry,scalar

HERE=Path(__file__).resolve().parent
KEYS=['x_e','y_e','z_e','u_b','v_b','w_b','qx','qy','qz','qw','p','q','r']


def kinematic_rhs(state,props,force_body,moment_body,gravity=9.80665):
    """Reuse ASB for body accelerations; SciPy Rotation for frame conversion."""
    vel=state[3:6];quat=state[6:10];omega=state[10:13]
    rot=Rotation.from_quat(quat)
    dyn=asb.DynamicsRigidBody3DBodyEuler(mass_props=props,
        u_b=vel[0],v_b=vel[1],w_b=vel[2],p=omega[0],q=omega[1],r=omega[2])
    dyn.add_force(*force_body,axes='body')
    dyn.add_force(*rot.inv().apply([0.,0.,gravity*props.mass]),axes='body')
    dyn.add_moment(*moment_body,axes='body')
    ds=dyn.state_derivatives()
    # qdot = 1/2 q * (body angular velocity, 0), in SciPy xyzw order.
    dq_xyz=.5*(quat[3]*omega+np.cross(quat[:3],omega))
    dq_w=-.5*np.dot(quat[:3],omega)
    return np.r_[rot.apply(vel),[scalar(ds[k]) for k in ['u_b','v_b','w_b']],
                 dq_xyz,dq_w,[scalar(ds[k]) for k in ['p','q','r']]]


def quaternion_control():
    props=asb.MassProperties(mass=1.,Ixx=1.,Iyy=1.,Izz=1.)
    # Exactly vertical initial pitch exercises the former Euler singularity.
    initial_rot=Rotation.from_euler('ZYX',[.2,np.pi/2,.3])
    vel_world=np.array([2.,.3,-1.]);omega=np.array([.2,-.4,.3])
    initial=np.r_[[0.,0.,-2.],initial_rot.inv().apply(vel_world),initial_rot.as_quat(),omega]
    sol=solve_ivp(lambda t,s:kinematic_rhs(s,props,np.zeros(3),np.zeros(3)),
                  [0.,.5],initial,rtol=1e-10,atol=1e-12,max_step=.01)
    assert sol.success
    final=sol.y[:,-1];t=sol.t[-1]
    expected=initial[:3]+vel_world*t+np.array([0.,0.,.5*9.80665*t*t])
    rot=initial_rot*Rotation.from_rotvec(omega*t)
    angle=(rot.inv()*Rotation.from_quat(final[6:10])).magnitude()
    position_error=float(np.max(abs(final[:3]-expected)))
    assert position_error<1e-9 and angle<1e-9
    return {'vertical_initial_attitude_passed':True,'position_error_m':position_error,
            'orientation_error_rad':float(angle)}


def run(max_step,rtol,output,chord_resolution):
    started=time.monotonic()
    source_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    density,target_mass=1000.,.005
    base=geometry(.15)
    base_material=canonical_material(base,chord_resolution)
    base_props=solid_properties(base_material,density)
    # One deterministic similarity scaling to match the creator's control mass.
    # This changes no shape parameters and performs no flight optimization.
    scale=.15*(target_mass/base_props['mass_kg'])**(1/3)
    plane=geometry(scale)
    material=canonical_material(plane,chord_resolution)
    properties=solid_properties(material,density)
    cg=np.array(properties['center_geometry_m'])
    plane.xyz_ref=cg
    transform=np.diag([-1.,1.,-1.])  # geometry to ASB body axes
    inertia=transform@np.array(properties['inertia_geometry_kg_m2'])@transform.T
    props=asb.MassProperties(mass=properties['mass_kg'],Ixx=inertia[0,0],Iyy=inertia[1,1],
        Izz=inertia[2,2],Ixy=inertia[0,1],Iyz=inertia[1,2],Ixz=inertia[0,2])
    body_vertices=(material.vertices-cg)@transform.T
    initial_rot=Rotation.from_euler('ZYX',np.radians([0.,4.,2.]))
    initial=np.r_[[0.,0.,-1.5],initial_rot.inv().apply([6.,0.,0.]),initial_rot.as_quat(),[0.,0.,0.]]
    diagnostics={'calls':0,'alpha_abs_max_deg':0.,'beta_abs_max_deg':0.,'speed_min_m_s':float('inf'),
                 'speed_max_m_s':0.}
    def rhs(t,state):
        vel=state[3:6];omega=state[10:13]
        speed=float(np.linalg.norm(vel))
        alpha=float(np.degrees(np.arctan2(vel[2],vel[0])))
        beta=float(np.degrees(np.arcsin(np.clip(vel[1]/max(speed,1e-12),-1,1))))
        diagnostics['calls']+=1
        diagnostics['alpha_abs_max_deg']=max(diagnostics['alpha_abs_max_deg'],abs(alpha))
        diagnostics['beta_abs_max_deg']=max(diagnostics['beta_abs_max_deg'],abs(beta))
        diagnostics['speed_min_m_s']=min(diagnostics['speed_min_m_s'],speed)
        diagnostics['speed_max_m_s']=max(diagnostics['speed_max_m_s'],speed)
        op=asb.OperatingPoint(atmosphere=asb.Atmosphere(altitude=0, temperature_deviation=10),velocity=max(speed,1e-8),alpha=alpha,beta=beta,p=omega[0],q=omega[1],r=omega[2])
        aero=asb.AeroBuildup(airplane=plane,op_point=op,xyz_ref=cg).run()
        result=kinematic_rhs(state,props,[scalar(x) for x in aero['F_b']],
                             [scalar(x) for x in aero['M_b']])
        if not np.all(np.isfinite(result)):raise ValueError('non-finite derivative')
        return result
    def ground(t,state):
        rot=Rotation.from_quat(state[6:10])
        return -float(state[2]+np.max(rot.apply(body_vertices)[:,2]))
    ground.terminal,ground.direction=True,-1
    assert ground(0,initial)>0
    sol=solve_ivp(rhs,[0.,8.],initial,events=ground,rtol=rtol,atol=rtol*.01,
                  max_step=max_step,dense_output=True)
    outcome='first-material-surface-contact' if len(sol.t_events[0]) else 'time-limit-unresolved'
    if not sol.success:outcome='integration-unresolved'
    times=np.unique(np.r_[np.arange(0.,sol.t[-1],.005),sol.t[-1]])
    states=sol.sol(times)
    quat_norm_error=float(np.max(abs(np.linalg.norm(states[6:10],axis=0)-1)))
    sampled_gaps=np.array([ground(t,s) for t,s in zip(times,states.T)])
    assert quat_norm_error<1e-4
    output.mkdir(parents=True,exist_ok=True)
    with (output/'trajectory.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['t_s']+KEYS+['lowest_material_height_m'])
        for t,s,gap in zip(times,states.T,sampled_gaps):writer.writerow([t]+s.tolist()+[gap])
    np.savez_compressed(output/'material_mesh.npz',vertices=material.vertices,faces=material.faces,
                        center_geometry_m=cg,body_vertices=body_vertices)
    kinetic=.5*props.mass*np.sum(states[3:6]**2,axis=0)+.5*np.einsum('it,ij,jt->t',states[10:13],inertia,states[10:13])
    energy=kinetic-props.mass*9.80665*states[2]
    result={'status':'uniform-material-reference-pilot','outcome':outcome,'success':bool(sol.success),
        'scale':scale,'mass_target_control_kg':target_mass,'density_control_note':'1000 kg/m3 is not a selected real material',
        'computed_material':properties,'inertia_body_kg_m2':inertia.tolist(),
        'elapsed_flight_s':float(sol.t[-1]),'horizontal_displacement_m':float(np.linalg.norm(sol.y[:2,-1])),
        'initial_state':dict(zip(KEYS,initial.tolist())),'final_state':dict(zip(KEYS,sol.y[:,-1].tolist())),
        'quaternion_norm_max_error':quat_norm_error,'sampled_min_surface_height_m':float(sampled_gaps.min()),
        'mechanical_energy_initial_J':float(energy[0]),'mechanical_energy_final_J':float(energy[-1]),
        'max_sampled_energy_increase_over_initial_J':float(max(0.,energy.max()-energy[0])),
        'material_chord_resolution':chord_resolution,'max_step_s':max_step,'rtol':rtol,
        'aerodynamic_accuracy_validated':False,'diagnostics':diagnostics,'wall_seconds':time.monotonic()-started,
        'packages':{p:version(p) for p in ['aerosandbox','neuralfoil','numpy','scipy','trimesh','manifold3d']},
        'hashes':{'driver':source_hash,'material_generator':hashlib.sha256((HERE/'material_geometry.py').read_bytes()).hexdigest(),
            'geometry_adapter':hashlib.sha256((HERE/'run_glider3d.py').read_bytes()).hexdigest(),
            'aerodynamics':hashlib.sha256(Path(inspect.getfile(asb.AeroBuildup)).read_bytes()).hexdigest(),
            'rigid_dynamics':hashlib.sha256(Path(inspect.getfile(asb.DynamicsRigidBody3DBodyEuler)).read_bytes()).hexdigest(),
            'trajectory':hashlib.sha256((output/'trajectory.csv').read_bytes()).hexdigest()}}
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--max-step',type=float,default=.01)
    parser.add_argument('--rtol',type=float,default=1e-6)
    parser.add_argument('--chord-resolution',type=int,default=36)
    parser.add_argument('--output',type=Path,default=HERE/'runs/uniform-material-coarse')
    args=parser.parse_args()
    result=quaternion_control()
    (HERE/'runs/quaternion-control.json').write_text(json.dumps(result,indent=2)+'\n')
    run(args.max_step,args.rtol,args.output,args.chord_resolution)
