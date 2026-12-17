"""Research section-plane correction for the upstream generalized-angle branch.

Reuses public geometry, Kulfan/NeuralFoil polars and finite-wing coefficients.
It changes local velocity projection, angle and force directions consistently.
It has no calibration claim and never writes a released evaluator source file.
"""
from pathlib import Path
import hashlib
import inspect
import textwrap

VERSION = 'research-section-plane-atan2-v1'
EPS_SPEED_M_S = 1e-9


def install(engine):
    """Replace compile_shape only in this loaded research engine."""
    original_compile = engine.compile_shape
    upstream = original_compile.__globals__['OriginalBuildup']
    method = upstream.wing_aerodynamics
    old = inspect.getsource(method)
    a = old.index('            vel_mag_g = np.sqrt(sum(comp**2 for comp in vel_vector_g))')
    b = old.index('            ##### Compute the effective generalized angle', a)
    replacement = '''            # Research correction: the 2-D section sees the chord-normal
            # projection. Its load vanishes when that projected flow vanishes.
            vel_x_section = np.dot(vel_vector_g, xg_local, manual=True)
            vel_z_section = np.dot(vel_vector_g, zg_local, manual=True)
            section_speed_squared = vel_x_section**2 + vel_z_section**2
            vel_mag_g = np.sqrt(section_speed_squared + 1e-18)
            vel_vector_g = [vel_x_section * xg_local[i] +
                            vel_z_section * zg_local[i] for i in range(3)]
            vel_dir_g = [vel_vector_g[i] / vel_mag_g for i in range(3)]
            vel_dot_x = vel_x_section / vel_mag_g
            vel_dot_z = vel_z_section / vel_mag_g
            alpha_generalized = np.arctan2(vel_z_section, vel_x_section) * (180 / np.pi)

'''
    new = old[:a] + replacement + old[b:]
    marker = '            q_local = 0.5 * op_point.atmosphere.density() * vel_mag_g**2'
    assert new.count(marker) == 1
    new = new.replace(marker, '            q_local = 0.5 * op_point.atmosphere.density() * section_speed_squared')
    a = new.index('            ##### Compute the direction of the lift by projecting')
    b = new.index('            ##### Compute the force vector in geometry axes.', a)
    new = new[:a] + '''            # Continuous orthogonal lift and drag basis in the section plane.
            # The 1e-9 m/s denominator regularizes direction only; q_local uses
            # the exact projected speed squared and supplies the zero limit.
            L_direction_g = [(-vel_z_section * xg_local[i] +
                              vel_x_section * zg_local[i]) / vel_mag_g
                             for i in range(3)]
            D_direction_g = vel_dir_g

''' + new[b:]
    new = new.replace('np.arcsin(vel_dir_dot_quarter_chord_dir)',
                      'np.arcsin(np.clip(vel_dir_dot_quarter_chord_dir, -1, 1))')
    namespace = dict(method.__globals__)
    namespace.update(vars(upstream))
    executable = 'if True:\n' + new
    exec(compile(executable, '<research-section-angle-fix>', 'exec'), namespace)
    candidate = type('ResearchSectionPlaneBuildup', (upstream,),
                     {'wing_aerodynamics': namespace['wing_aerodynamics']})
    def compile_shape(shape):
        globals_ = original_compile.__globals__
        previous = globals_['OriginalBuildup']
        globals_['OriginalBuildup'] = candidate
        try:
            return original_compile(shape)
        finally:
            globals_['OriginalBuildup'] = previous
    engine.compile_shape = compile_shape
    metadata = dict(version=VERSION, upstream_method_sha256=hashlib.sha256(old.encode()).hexdigest(),
                    candidate_method_sha256=hashlib.sha256(new.encode()).hexdigest(),
                    direction_regularization_speed_m_s=EPS_SPEED_M_S,
                    unchanged='Material geometry, mass/inertia, airfoil polars, global-Re convention, finite-wing AR and induced-drag formulas.',
                    changed='Local chord-normal velocity projection, atan2 section angle, projected dynamic pressure, continuous section-plane lift/drag basis.',
                    scope='Research prototype; no empirical calibration or new official score.')
    return metadata, executable
