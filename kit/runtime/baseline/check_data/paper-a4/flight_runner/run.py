"""Portable unified-airfoil runner, installed as paper-a4/flight_runner/run.py.

Keeps the existing triplicate and strict bonus-verifier receipt contract. The
trusted unified CLI is packaged at a fixed relative location; candidate input
cannot select a module, model, solver, initial position, or material parameter.
"""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
PAPER = HERE.parent if HERE.name == 'flight_runner' else HERE.parents[1]
DESIGN = PAPER.parent
sys.path[:0] = [str(PAPER / 'submission'), str(PAPER), str(DESIGN)]
from verify_submission import read, verify
from paper_mass_controls import layer_properties

MODEL = 'a4-paper-v1.0-stack-drag-100s-350k'
ENGINE_MODEL = 'a4-paper-v1.0-stack-drag-100s-350k'
SOLVER = dict(method='RK45', max_step_s=.005, rtol=1e-7, atol=1e-9,
              maximum_flight_time_s=100.)
UNIFIED_REL = 'round2/multiwing-asb/compiled-experiment/unified-connected-symmetric/unified_cli.py'
SOURCE_FILES = '''round2/multiwing-asb/compiled-experiment/unified-connected-symmetric/integrated_air/flight_adapter.py round2/multiwing-asb/compiled-experiment/unified-connected-symmetric/integrated_air/flight_sources/section_angle.py round2/multiwing-asb/compiled-experiment/unified-connected-symmetric/integrated_air/flight_sources/trim_v6.py round2/multiwing-asb/compiled-experiment/unified-connected-symmetric/integrated_air/flight_sources/stack_drag.py
paper-a4/submission/verify_submission.py
paper-a4/submission/fold_collisions.py paper-a4/fold-sequence/replay_dart.py
paper-a4/validate_material.py paper-a4/launch_rules.py paper_mass_controls.py
paper-a4/run_frozen_paper.py paper-a4/dense_touchdown.py paper-a4/reference_shapes.py
run_uniform_glider3d.py run_glider3d.py material_geometry.py
round2/general-flight-pilot/pilot.py round2/general-flight-pilot/run_submission.py
round2/multisection-pilot/surfaces.py round2/multiwing-asb/adapter.py
round2/multiwing-asb/compiled-experiment/compiled_local.py
round2/multiwing-asb/compiled-experiment/partition-repair-v4/canonical_surfaces.py
round2/multiwing-asb/compiled-experiment/partition-repair-v4/chained_model.py
round2/multiwing-asb/compiled-experiment/unified-connected-symmetric/unified_cli.py
round2/multiwing-asb/compiled-experiment/unified-connected-symmetric/connected_model.py
round2/multiwing-asb/compiled-experiment/unified-connected-symmetric/symmetric_airfoil.py'''.split()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def sources():
    files = [Path(__file__).resolve(), *(DESIGN / name for name in SOURCE_FILES)]
    return {str(p.relative_to(DESIGN)): sha(p) for p in files}


def json_write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + '\n', encoding='utf-8')


def close(actual, expected, label, tolerance=1e-11):
    a, b = np.asarray(actual), np.asarray(expected)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.allclose(a, b, rtol=0, atol=tolerance):
        raise ValueError(label + ' mismatch')


def import_engine():
    path = DESIGN / UNIFIED_REL
    # Explicit trusted directories make this work with python -I and when loaded
    # by the bonus verifier using importlib rather than a script invocation.
    sys.path[:0] = [str(path.parent), str(path.parent.parent),
                   str(DESIGN / 'round2/multiwing-asb'),
                   str(DESIGN / 'round2/multiwing-asb/compiled-experiment/partition-repair-v4'),
                   str(DESIGN / 'round2/multisection-pilot'),
                   str(DESIGN / 'round2/general-flight-pilot')]
    spec = importlib.util.spec_from_file_location('_portable_unified_flight_engine', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def portable_engine_sources(raw):
    """Provenance metadata: internal paths are relative, never machine locations."""
    result = {}
    for name, digest in raw.items():
        if not Path(name).is_absolute():
            if '..' in Path(name).parts:
                raise ValueError('Unsafe relative engine source')
            result[name] = digest
            continue
        p = Path(name).resolve()
        if p.is_relative_to(DESIGN):
            key = str(p.relative_to(DESIGN))
        elif 'site-packages' in p.parts:
            at = p.parts.index('site-packages')
            key = 'python-packages/' + '/'.join(p.parts[at + 1:])
        else:
            raise ValueError('Unrecognized external engine source')
        result[key] = digest
    return result


def normalize_completed(output, document, verified, digest, base, native_result):
    geometry = verified['evaluator_geometry']
    uv = np.asarray(geometry['material_uv_m'])
    xyz = np.asarray(geometry['spatial_xyz_m'])
    faces = np.asarray(geometry['triangles'], dtype=int)
    source_properties = layer_properties(uv, xyz, faces, .080, 110e-6)
    origin = np.asarray(source_properties['center_m'])
    gjson = json.loads((output / 'geometry.json').read_text())
    rotation = np.asarray(gjson['source_to_aerodynamic_rotation_matrix'])
    close(rotation @ rotation.T, np.eye(3), 'Registration orthogonality', 1e-12)
    if abs(np.linalg.det(rotation) - 1) > 1e-12:
        raise ValueError('Registration is not a proper rotation')
    if 'source_coordinate_shift_m' in gjson:
        close(gjson['source_coordinate_shift_m'], origin, 'Source material centre')
    registered_xyz = (xyz - origin) @ rotation.T
    with np.load(output / 'paper_geometry.npz', allow_pickle=False) as archive:
        g = {k: archive[k].copy() for k in archive.files}
    close(g['material_uv'], uv, 'Material UV')
    close(g['faces'], faces, 'Material triangles', 0)
    close(g['midsurface_xyz'], registered_xyz, 'Registered complete material')
    properties = layer_properties(uv, registered_xyz, faces, .080, 110e-6)
    envelope = []
    for face in faces:
        tri = registered_xyz[face]
        normal = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        normal /= np.linalg.norm(normal)
        envelope.extend(tri + 55e-6 * normal)
        envelope.extend(tri - 55e-6 * normal)
    close(g['collision_vertices'], envelope, 'Complete material thickness envelope')
    close(g['body_vertices'], (np.asarray(envelope) - properties['center_m']) @ np.diag([-1., 1., -1.]),
          'Registered body envelope')
    native = json.loads((output / 'native-driver-result.json').read_text())
    if native != native_result.get('flight'):
        raise ValueError('Native flight differs from the unified result')
    if (native.get('outcome') != 'detected-first-thickness-envelope-contact'
            or native.get('first_contact_check', {}).get('status') != 'clear-prefix'):
        raise ValueError('Unified flight did not complete first-contact verification')
    close(native['material_properties']['center_m'], properties['center_m'], 'Native material centre')
    audit = json.loads((output / 'initial-state-audit.json').read_text())
    if audit != native_result.get('initial_state_audit') or not audit.get('checks') or not all(audit['checks'].values()):
        raise ValueError('Unified release-state audit is incomplete')
    distance, duration = native_result['distance_m'], native_result['flight_time_s']
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in (distance, duration)):
        raise ValueError('Unified flight has invalid distance/time')
    close(distance, native['horizontal_displacement_m'], 'Native distance')
    close(duration, native['completed_flight_time_s'], 'Native duration')
    saved, _ = read(output / 'submitted-design.json')
    if saved != document:
        raise ValueError('Unified saved input differs from the checked input')
    receipt = json.loads((output / 'input-receipt.json').read_text())
    if receipt.get('status') != 'input-replay-verified' or receipt.get('evaluator_geometry') != geometry:
        raise ValueError('Unified replay differs from the independent verifier')
    receipt.update(submission_sha256=digest, checker_source_sha256=base['source_sha256'])
    json_write(output / 'input-receipt.json', receipt)
    gjson.update(source_coordinate_shift_m=origin.tolist(), properties=properties,
                 submitted_properties=source_properties)
    json_write(output / 'geometry.json', gjson)
    registration = dict(kind='rigid-frame-registration', submitted_to_flight_rotation_matrix=rotation.tolist(),
                        source_coordinate_origin_m=origin.tolist(),
                        submitted_to_flight_translation_m=(-rotation @ origin).tolist(),
                        flight_geometry_frame='complete evaluator material and aerodynamic surfaces share one intrinsic frame')
    return dict(**base, status='completed-exploratory-flight', geometry_valid=True,
                input_verification=dict(status=verified['status'], submission_sha256=digest,
                                        evaluator_geometry_sha256=hashlib.sha256(json.dumps(geometry, sort_keys=True, separators=(',', ':')).encode()).hexdigest()),
                launch=verified['launch'], material_properties=properties,
                submitted_material_properties=source_properties,
                adapter='verified-unified-material-surfaces',
                adapter_matching=dict(matched_adapters=[], identity_source='evaluator replay, no name/template selection',
                                      coordinate_registration=registration),
                flight=native, initial_state_audit=audit, distance_m=distance, flight_time_s=duration,
                compiled_function_sha256=native_result.get('compiled_function_sha256'),
                engine_source_sha256=portable_engine_sources(native_result.get('source_sha256', {})),
                engine_diagnostics={k: native_result.get(k) for k in ('mode', 'calls', 'wall_seconds', 'canonical_surface_definition', 'cross_plane_connection', 'symmetric_airfoil_definition', 'chain_merging')},
                scope='Exploratory unified rigid, still-air model; geometric branch continuation and aerodynamic accuracy remain uncalibrated; no official flight score.')


def execute(submission, output):
    submission, output = Path(submission), Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Output directory must be empty; previous evidence was preserved')
    output.mkdir(parents=True, exist_ok=True)
    before = sources()
    base = dict(schema='openphysics:paper-flight-receipt-v0', model=MODEL, model_id=ENGINE_MODEL,
                official_score=False, flight_score=None, solver=SOLVER, source_sha256=before)
    def finish(result, code):
        result['artifacts_sha256'] = {p.name: sha(p) for p in sorted(output.iterdir())
                                      if p.is_file() and p.name != 'result.json'}
        json_write(output / 'result.json', result)
        return result, code
    # Keep the staged source outside the engine output: execute requires an empty directory.
    with tempfile.TemporaryDirectory(prefix='unified-input-', dir=output.parent) as wd:
        stage = Path(wd) / 'design.json'
        try:
            with submission.open('rb') as stream:
                raw = stream.read(4_000_001)
            if len(raw) > 4_000_000:
                raise ValueError('Input exceeds the 4000000-byte budget')
            stage.write_bytes(raw)
            document, digest = read(stage)
            verified = verify(document)
        except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, UnicodeError) as exc:
            return finish(dict(**base, status='invalid-input', geometry_valid=False,
                               reason=str(exc), input_verification=dict(status='rejected')), 2)
        base['name'] = document['name']
        try:
            os.environ.setdefault('MPLBACKEND', 'Agg')
            os.environ['MPLCONFIGDIR'] = str(Path(wd) / 'mpl')
            for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
                os.environ[key] = '1'
            engine = import_engine()
            with contextlib.redirect_stdout(sys.stderr):
                native_result = engine.execute(stage, output, dt=SOLVER['max_step_s'], rtol=SOLVER['rtol'])
            if native_result.get('model_id') != ENGINE_MODEL:
                raise ValueError('Unexpected unified model identity')
            if native_result.get('status') != 'completed-exploratory-flight':
                result = dict(**base, status='simulation-unresolved', geometry_valid=True,
                              reason=native_result.get('reason', native_result.get('status')),
                              input_verification=dict(status=verified['status'], submission_sha256=digest))
                return finish(result, 4)
            result = normalize_completed(output, document, verified, digest, base, native_result)
            if sources() != before:
                raise RuntimeError('Evaluator sources changed during the flight; rerun')
            return finish(result, 0)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, IndexError, AssertionError,
                FloatingPointError, OverflowError, ZeroDivisionError, ImportError) as exc:
            return finish(dict(**base, status='simulation-unresolved', geometry_valid=True,
                               reason=type(exc).__name__ + ': ' + str(exc),
                               input_verification=dict(status=verified['status'], submission_sha256=digest)), 4)


def main():
    parser = argparse.ArgumentParser(description='Verify a design and run the fixed portable unified still-air model.')
    parser.add_argument('design', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        result, code = execute(args.design, args.output)
    except (OSError, ValueError) as exc:
        print(json.dumps(dict(status='runner-error', reason=str(exc)), ensure_ascii=True))
        return 5
    print(json.dumps({k: result.get(k) for k in ('status', 'model_id', 'distance_m', 'flight_time_s', 'reason')}, ensure_ascii=True, allow_nan=False))
    return code


if __name__ == '__main__':
    sys.exit(main())
