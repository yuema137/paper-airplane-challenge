"""Controlled descent through the real integrator and ground detector.

Prescribe vertical motion instead of aerodynamic forces to isolate the time
limit. These trajectories are test fixtures, never reference scores.
"""
from pathlib import Path
import contextlib,io,json,sys,tempfile
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'kit/runtime/baseline/check_data/paper-a4'))
import run_frozen_paper as driver

class NoLoads:
    def __init__(self,**kwargs): pass
    def run(self): return dict(F_b=[0.]*3,M_b=[0.]*3)

def trial(folder,contact):
    def prescribed(state,*args):
        rate=np.zeros_like(state)
        rate[0]=1.
        rate[2]=(1.5-0.000055)/contact
        return rate
    launch=dict(speed_m_s=1.,elevation_deg=0.,attitude_quaternion_wxyz=[1.,0.,0.,0.])
    with patch.object(driver.asb,'AeroBuildup',NoLoads),patch.object(driver,'kinematic_rhs',prescribed),contextlib.redirect_stdout(io.StringIO()):
        driver.run('flat',.25,1e-7,folder,'RK45','whole-airplane',launch)
    return json.loads((folder/'result.json').read_text())

with tempfile.TemporaryDirectory()as d:
    for target in (60,99.99,100.01):
        result=trial(Path(d)/str(target),target)
        print(target,result['outcome'],result['simulated_time_s'])
        if target<100:
            assert abs(result['completed_flight_time_s']-target)<1e-7
            assert abs(result['horizontal_displacement_m']-target)<1e-7
        else:
            assert result['simulated_time_s']==100 and result['outcome']=='time-limit-unresolved'
            assert result['horizontal_displacement_m'] is None and result['completed_flight_time_s'] is None
