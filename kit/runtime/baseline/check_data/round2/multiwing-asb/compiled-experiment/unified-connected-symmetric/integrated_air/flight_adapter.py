"""Shared frozen research flight adapter: section-plane angle fix then trim v6.

Use a unique importlib module name. Does not modify scoring files or flight
integration, mass/inertia, contact envelope, material geometry or release.
"""
from pathlib import Path
import hashlib
import importlib.util

VERSION='research-combined-section-angle-shared-span-v6-flight-1'
SOURCES={'section_angle.py':'d8587d55cb2a40a24b7c92a86f0044cff2190f9c31e808d5a49c572f57faf275',
         'trim_v6.py':'14c42f4e64a388bb1b22445ea33b34abc40259b895c2a1dd83540aaea1d47ebb'}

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
    audit['trim_version']=audit['version'];audit['version']=VERSION
    audit.update(research_only=True,install_order=['section-plane-angle','trim-shared-span-v6'],
                 angle_audit=angle_audit,frozen_source_sha256=dict(SOURCES),
                 combined_adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                 trim_captures_angle_compile=True,
                 scope='Frozen local research candidate; finite static controls passed; no experimental calibration or official score claim')
    engine._combined_air_flight_installed=True
    return audit
