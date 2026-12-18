"""Shared frozen research flight adapter: section-plane angle fix then trim v6.

Use a unique importlib module name. Does not modify scoring files or flight
integration, mass/inertia, contact envelope, material geometry or release.
"""
from pathlib import Path
import hashlib
import importlib.util

VERSION='paper-v1.0-section-angle-shared-span-v6-stack-drag'
SOURCES={'section_angle.py':'da26a5135d5a7f8ada060d1fd313459c715522a30ddb346606f2010a9231b2ee',
         'trim_v6.py':'23f310f74dea7d1e04c6363604c2f1b9da7ec6b713cfaa37fdc1194afd3675ef',
         'stack_drag.py':'ac1acd8c745fbb8163bb34c3f650e958376a0eaaf4cc734d7131a50f12462444'}

def _load(filename):
    path=Path(__file__).resolve().parent/'flight_sources'/filename
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SOURCES[filename]:
        raise RuntimeError('Frozen research source changed: '+filename)
    spec=importlib.util.spec_from_file_location('_combined_flight_'+filename.replace('.','_'),path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def install(engine, *, full_merge_deg=.25, separate_deg=3., max_edges=6, span_divisions=16):
    """Same keyword interface as basic-v6-flight25/adapter.py; return live audit.

    The adapter's source directory must travel with this file. One installation
    per fresh native engine is permitted. Captured compile entry points ensure
    every partition proxy is evaluated with the corrected section-angle law.
    """
    if getattr(engine,'_combined_air_flight_installed',False) or getattr(engine,'_trim_blend_installed',False):
        raise ValueError('Use a fresh engine; aerodynamic adapter already installed')
    # Validate before wrapping the engine or mutating installation state.
    if not isinstance(span_divisions,int) or not 4<=span_divisions<=128:
        raise ValueError('Span quadrature divisions must be4to128')
    if not 0<=full_merge_deg<separate_deg<15:
        raise ValueError('Require ordered small-angle research limits')
    if not isinstance(max_edges,int)or not 0<=max_edges<=8:
        raise ValueError('Research edge enumeration budget is0to8')
    angle=_load('section_angle.py');trim=_load('trim_v6.py')
    angle_audit,_=angle.install(engine);angle_compile=engine.compile_shape
    audit=trim.install(engine,full_merge_deg=full_merge_deg,separate_deg=separate_deg,
                       max_edges=max_edges,span_divisions=span_divisions)
    closure=dict(zip(engine.compile_shape.__code__.co_freevars,
                     [cell.cell_contents for cell in engine.compile_shape.__closure__]))
    if closure.get('original_compile')is not angle_compile:
        raise AssertionError('Trim compilation bypasses the angle correction')
    # v1.0: add spanwise skin friction and blunt stack-edge drag (stack_drag.py).
    # The section-model function is unchanged; the added terms use the actual
    # registered geometry (not the near-coplanar proxies) and are summed once.
    drag=_load('stack_drag.py');trim_compile=engine.compile_shape
    drag_records=[]
    def compile_shape(shape):
        import time
        import casadi as ca
        import aerosandbox as asb
        started=time.monotonic();section,_=trim_compile(shape)
        groups=engine.connect_shape.__globals__['planar_groups'](shape['midsurface_xyz'],shape['faces'])
        factory=lambda u:asb.OperatingPoint(atmosphere=asb.Atmosphere(altitude=0,temperature_deviation=10),velocity=u[0],alpha=u[1],beta=u[2],p=u[3],q=u[4],r=u[5])
        extra,summary=drag.build_function(groups,shape['properties']['center_m'],factory)
        u=ca.MX.sym('state',6)
        fn=ca.Function('paper_v1_FM',[u],[section(u)+extra(u)])
        drag_records.append(summary)
        return fn,time.monotonic()-started
    engine.compile_shape=compile_shape
    audit['stack_drag']=drag_records
    audit['trim_version']=audit['version'];audit['version']=VERSION
    audit.update(research_only=True,install_order=['section-plane-angle','trim-shared-span-v6'],
                 angle_audit=angle_audit,frozen_source_sha256=dict(SOURCES),
                 combined_adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                 trim_captures_angle_compile=True,
                 scope='Frozen local research candidate; finite static controls passed; no experimental calibration or official score claim')
    engine._combined_air_flight_installed=True
    return audit
