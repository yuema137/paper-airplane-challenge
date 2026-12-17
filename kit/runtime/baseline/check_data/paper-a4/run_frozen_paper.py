"""Fixed-shape A4 numerical trials with reused ASB aero/rigid equations.

This deliberately records broad-angle model use; finite answers are not a
wind-tunnel calibration. All three shapes preserve the complete material area.
"""
import argparse,csv,hashlib,inspect,json,sys,time
from pathlib import Path
import numpy as np
import aerosandbox as asb
from scipy.integrate import solve_ivp
from scipy.spatial.transform import Rotation
from importlib.metadata import version
from reference_shapes import build_paper_reference
from launch_rules import validate_launch,body_orientation,parse_speed_argument,MAX_SPEED_M_S
from dense_touchdown import check_first_contact
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run_uniform_glider3d import kinematic_rhs
from run_glider3d import scalar

HERE=Path(__file__).resolve().parent
KEYS=['x_e','y_e','z_e','u_b','v_b','w_b','qx','qy','qz','qw','p','q','r']


def run(name,max_step,rtol,output,method,aero_path,launch_input=None):
    started=time.monotonic();shape=build_paper_reference(name);plane=shape['airplane']
    p=shape['properties'];cg=np.array(p['center_m']);mass=p['mass_kg']
    transform=np.diag([-1.,1.,-1.]);I=transform@np.array(p['inertia_about_center_kg_m2'])@transform.T
    props=asb.MassProperties(mass=mass,Ixx=I[0,0],Iyy=I[1,1],Izz=I[2,2],
        Ixy=I[0,1],Iyz=I[1,2],Ixz=I[0,2])
    body_vertices=(shape['collision_vertices']-cg)@transform.T
    if launch_input is None:
        launch_input={'speed_m_s':5.,'elevation_deg':0.,
                      'attitude_quaternion_wxyz':body_orientation(nose_up_deg=4.,roll_deg=2.)}
    launch=validate_launch(launch_input)
    initial=np.r_[[0.,0.,-1.5],launch['velocity_asb_body_m_s'],
                  launch['asb_body_to_ned_quaternion_xyzw'],[0.,0.,0.]]
    stats={'calls':0,'maximum_abs_alpha_deg':0.,'maximum_abs_beta_deg':0.,'minimum_speed_m_s':float('inf')}
    def rhs(t,s):
        vel=s[3:6];omega=s[10:13];speed=float(np.linalg.norm(vel))
        alpha=float(np.degrees(np.arctan2(vel[2],vel[0])))
        beta=float(np.degrees(np.arcsin(np.clip(vel[1]/max(speed,1e-12),-1,1))))
        stats['calls']+=1
        stats['minimum_speed_m_s']=min(stats['minimum_speed_m_s'],speed)
        stats['maximum_abs_alpha_deg']=max(stats['maximum_abs_alpha_deg'],abs(alpha))
        stats['maximum_abs_beta_deg']=max(stats['maximum_abs_beta_deg'],abs(beta))
        op=asb.OperatingPoint(atmosphere=asb.Atmosphere(altitude=0, temperature_deviation=10),velocity=speed,alpha=alpha,beta=beta,
                            p=omega[0],q=omega[1],r=omega[2])
        analysis=asb.AeroBuildup(airplane=plane,op_point=op,xyz_ref=cg)
        if aero_path=='whole-airplane':
            aero=analysis.run();force,moment=aero['F_b'],aero['M_b']
        else:
            # Existing library method; use its local induced-drag option.
            # Component moments are already about xyz_ref, so add no second r x F.
            component=analysis.wing_aerodynamics(wing=plane.wings[0],include_induced_drag=True)
            force=op.convert_axes(*component.F_g,from_axes='geometry',to_axes='body')
            moment=op.convert_axes(*component.M_g,from_axes='geometry',to_axes='body')
        ds=kinematic_rhs(s,props,[scalar(x) for x in force],[scalar(x) for x in moment])
        if not np.all(np.isfinite(ds)):raise ValueError('nonfinite derivative')
        return ds
    def ground(t,s):
        return -float(s[2]+np.max(Rotation.from_quat(s[6:10]).apply(body_vertices)[:,2]))
    ground.terminal,ground.direction=True,-1
    assert ground(0,initial)>0
    sol=solve_ivp(rhs,[0.,100.],initial,events=ground,dense_output=True,method=method,
                  max_step=max_step,rtol=rtol,atol=rtol*.01)
    outcome='detected-first-thickness-envelope-contact' if len(sol.t_events[0]) else 'time-limit-unresolved'
    if not sol.success:outcome='integration-unresolved'
    touchdown_check=check_first_contact(sol,body_vertices,method=method,
        event_time=float(sol.t_events[0][0])if len(sol.t_events[0])else None)
    if touchdown_check['status']=='unresolved':outcome='first-contact-unresolved'
    completed=sol.success and bool(len(sol.t_events[0])) and touchdown_check['status']=='clear-prefix'
    times=np.unique(np.r_[np.arange(0.,sol.t[-1],.005),sol.t[-1]])
    states=sol.sol(times);output.mkdir(parents=True,exist_ok=True)
    with (output/'trajectory.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['t_s']+KEYS+['lowest_surface_height_m'])
        for t,s in zip(times,states.T):writer.writerow([t]+s.tolist()+[ground(t,s)])
    np.savez_compressed(output/'paper_geometry.npz',material_uv=shape['material_uv'],
        midsurface_xyz=shape['midsurface_xyz'],faces=shape['faces'],
        collision_vertices=shape['collision_vertices'],body_vertices=body_vertices)
    energy=.5*mass*np.sum(states[3:6]**2,axis=0)+.5*np.einsum('it,ij,jt->t',states[10:13],I,states[10:13])-mass*9.80665*states[2]
    result={'status':'frozen-A4-numerical-trial','shape':name,'outcome':outcome,
        'paper':{'areal_density_kg_m2':shape['sigma_kg_m2'],'thickness_m':shape['thickness_m'],
                 'width_m':.210,'height_m':.297,'selected_product_candidate':'Navigator Universal 80gsm'},
        'material_properties':p,'crease_geometry':shape['crease_geometry'],
        'release':{'com_height_m':1.5,**launch},
        'simulated_time_s':float(sol.t[-1]),'distance_so_far_m':float(np.linalg.norm(sol.y[:2,-1])),
        'completed_flight_time_s':float(sol.t[-1]) if completed else None,
        'horizontal_displacement_m':float(np.linalg.norm(sol.y[:2,-1])) if completed else None,
        'first_contact_check':touchdown_check,
        'scipy_message':sol.message,'final_state':dict(zip(KEYS,sol.y[:,-1].tolist())),
        'max_step_s':max_step,'rtol':rtol,'method':method,'diagnostics':stats,
        'quaternion_norm_error':float(np.max(abs(np.linalg.norm(states[6:10],axis=0)-1))),
        'sampled_energy_initial_J':float(energy[0]),'sampled_energy_final_J':float(energy[-1]),
        'sampled_energy_increase_over_initial_J':float(max(0.,energy.max()-energy[0])),
        'aerodynamic_model':'AeroBuildup '+aero_path+' induced-drag path; paper rectangle via Kulfan/NeuralFoil',
        'aero_path':aero_path,
        'physical_aerodynamic_validation':'not established; static audit includes failed broadside symmetry',
        'wall_seconds':time.monotonic()-started,
        'packages':{n:version(n) for n in ['aerosandbox','neuralfoil','numpy','scipy']},
        'hashes':{'driver':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'reference_shapes':hashlib.sha256((HERE/'reference_shapes.py').read_bytes()).hexdigest(),
            'launch_rules':hashlib.sha256((HERE/'launch_rules.py').read_bytes()).hexdigest(),
            'dense_touchdown':hashlib.sha256((HERE/'dense_touchdown.py').read_bytes()).hexdigest(),
            'paper_mass_properties':hashlib.sha256((HERE.parent/'paper_mass_controls.py').read_bytes()).hexdigest(),
            'kinematics_adapter':hashlib.sha256(Path(inspect.getfile(kinematic_rhs)).read_bytes()).hexdigest(),
            'aerodynamics':hashlib.sha256(Path(inspect.getfile(asb.AeroBuildup)).read_bytes()).hexdigest(),
            'trajectory':hashlib.sha256((output/'trajectory.csv').read_bytes()).hexdigest()}}
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('shape',choices=['flat','V20','winglets60'])
    parser.add_argument('--max-step',type=float,default=.01);parser.add_argument('--rtol',type=float,default=1e-6)
    parser.add_argument('--method',choices=['RK45','DOP853','Radau'],default='RK45')
    parser.add_argument('--aero-path',choices=['whole-airplane','local-wing'],default='whole-airplane')
    parser.add_argument('--speed',type=parse_speed_argument,default=5.,help=f'initial speed in m/s (0 < v <= {MAX_SPEED_M_S})')
    parser.add_argument('--elevation',type=float,default=0.)
    parser.add_argument('--attitude-wxyz',type=float,nargs=4)
    parser.add_argument('--output',type=Path)
    a=parser.parse_args()
    launch={'speed_m_s':a.speed,'elevation_deg':a.elevation,
            'attitude_quaternion_wxyz':a.attitude_wxyz or body_orientation(nose_up_deg=4.,roll_deg=2.)}
    run(a.shape,a.max_step,a.rtol,a.output or HERE/'runs'/a.shape,a.method,a.aero_path,launch)
