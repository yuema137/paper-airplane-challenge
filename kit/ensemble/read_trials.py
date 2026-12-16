"""Read evaluator-owned triplicate archives with the selected English kit.

Every call loads the selected kit in an isolated Python worker, independently
replays input geometry, validates saved flight bindings and recomputes badges.
setting_id is a caller label. Bind it to the returned setting_fingerprint in the
ensemble setting registry, or pass expected_setting_fingerprint to enforce it.
A separate experimental kit_root can implement a different atmosphere. The
source fingerprint includes compiled_local.py, the runner and protocol.
"""
from pathlib import Path
import argparse
import ast
import contextlib
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DEFAULT_KIT = HERE.parent / 'english' / 'kit'

def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def _atmosphere(compiled):
    """Read the concrete atmosphere used to compile the aerodynamic function."""
    import aerosandbox as asb
    tree = ast.parse(compiled.read_text())
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == 'asb' and n.func.attr == 'OperatingPoint']
    if len(calls) != 1:
        raise ValueError('Require one explicit compiled OperatingPoint')
    kw = {n.arg: n.value for n in calls[0].keywords}
    if 'atmosphere' not in kw:
        atmosphere = asb.OperatingPoint().atmosphere
        arguments = dict(mode='AeroSandbox default atmosphere')
    else:
        node = kw['atmosphere']
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute) or not isinstance(node.func.value, ast.Name) or node.func.value.id != 'asb' or node.func.attr != 'Atmosphere' or node.args:
            raise ValueError('Atmosphere must be a direct asb.Atmosphere with literal keyword parameters')
        arguments = {k.arg: ast.literal_eval(k.value) for k in node.keywords}
        if None in arguments:
            raise ValueError('Expanded atmosphere keywords are unsupported')
        atmosphere = asb.Atmosphere(**arguments)
    values = {name: float(getattr(atmosphere, name)()) for name in ('temperature', 'pressure', 'density', 'dynamic_viscosity', 'speed_of_sound')}
    if not all(math.isfinite(v) and v > 0 for v in values.values()):
        raise ValueError('Nonphysical atmosphere values')
    return dict(arguments=arguments, actual_values=values, units=dict(temperature='K', pressure='Pa', density='kg/m3', dynamic_viscosity='Pa s', speed_of_sound='m/s'))

def _describe_worker(kit_root):
    kit = Path(kit_root).resolve()
    paper = kit / 'check_data' / 'paper-a4'
    sys.path[:0] = [str(paper), str(kit / 'check_data')]
    import bonus_verifier, triplicate
    runner_sources = bonus_verifier.evaluator_module().sources()
    compiled_rel = 'round2/multiwing-asb/compiled-experiment/compiled_local.py'
    if compiled_rel not in runner_sources:
        raise ValueError('Runner omits compiled aerodynamic source from identity')
    expected_sources = {p.name: _sha(p) for p in (Path(triplicate.__file__), triplicate.RUNNER)}
    definition = dict(runner_sources=runner_sources, achievement_sources=bonus_verifier.own_sources(), triplicate_sources=expected_sources,
                      protocol_sha256=_sha(triplicate.PROTOCOL), atmosphere=_atmosphere(kit / 'check_data' / compiled_rel))
    return dict(setting_fingerprint=hashlib.sha256(_canonical(definition)).hexdigest(), setting_definition=definition)


def _worker(request):
    kit = Path(request['kit_root']).resolve()
    root = Path(request['triplicate_dir']).resolve()
    paper = kit / 'check_data' / 'paper-a4'
    sys.path[:0] = [str(paper), str(kit / 'check_data')]
    import bonus_intake
    import bonus_verifier
    import triplicate
    summary = bonus_verifier.load_json(root / 'result.json')
    if summary.get('status') != 'completed-exploratory-triplicate' or summary.get('completed_trials') != 3:
        raise ValueError('Require a completed three-flight triplicate')
    expected_sources = {p.name: _sha(p) for p in (Path(triplicate.__file__), triplicate.RUNNER)}
    if summary.get('source_sha256') != expected_sources:
        raise ValueError('Triplicate source files differ from selected kit')
    if summary.get('protocol_sha256') != _sha(triplicate.PROTOCOL) or summary['protocol'] != bonus_verifier.load_json(triplicate.PROTOCOL):
        raise ValueError('Triplicate protocol differs from selected kit')
    trials = summary['trials']
    if [t.get('label') for t in trials] != ['minus', 'zero', 'plus'] or [t.get('world_x_perturbation_deg') for t in trials] != [-.5, 0., .5]:
        raise ValueError('Require the three prescribed attitude tilts in order')
    document, _ = triplicate.load_design(root / 'base-submission.json')
    identity = bonus_intake.prepare(document)
    if identity['design_identity']['design_id'] != request['design_id']:
        raise ValueError('Requested design_id differs from replayed material and folds')
    if identity['trials'][0]['launch_id'] != request['launch_id']:
        raise ValueError('Requested launch_id differs from the base release')
    setting = _describe_worker(kit)
    setting_definition = setting['setting_definition']
    fingerprint = setting['setting_fingerprint']
    expected = request.get('expected_setting_fingerprint')
    if expected is not None and fingerprint != expected:
        raise ValueError('Actual setting fingerprint differs from the registered setting')
    rows = []
    for trial in trials:
        label = trial['label']
        if trial.get('completed') is not True or trial.get('exit_code') != 0:
            raise ValueError('Trial did not complete successfully')
        if trial.get('trajectory_path') != label + '/flight/trajectory.csv' or trial.get('receipt_path') != label + '/flight/result.json':
            raise ValueError('Trial archive paths differ from fixed evaluator layout')
        folder = root / label
        source = folder / 'submitted-design.json'
        actual, _ = triplicate.load_design(source)
        if actual != triplicate.perturb_attitude(document, trial['world_x_perturbation_deg']):
            raise ValueError('Saved trial is not the prescribed perturbation')
        for relative, key in ((trial['trajectory_path'], 'trajectory_sha256'), (trial['receipt_path'], 'receipt_sha256')):
            if _sha(root / relative) != trial[key]:
                raise ValueError('Saved trial artifact digest changed')
        if _sha(source) != trial['submission_sha256']:
            raise ValueError('Saved trial design bytes changed')
        result = bonus_verifier.evaluate_run(folder / 'flight', source)
        if result['status'] != 'recomputed-exploratory-achievements':
            raise ValueError('Achievement evaluation incomplete')
        distance = result['metrics']['horizontal_displacement_m']
        if not math.isfinite(distance) or distance < 0 or not math.isclose(distance, trial['distance_m'], rel_tol=0, abs_tol=1e-8):
            raise ValueError('Trial distance differs from recomputed trajectory')
        hits = []
        for project in result['projects']:
            if project['status'] != 'observed' or project['target_met'] is not True:
                continue
            events = project['events']
            units = {e['unit'] for e in events}
            if not events or len(units) != 1:
                raise ValueError('Qualified badge lacks consistent event units')
            value = math.fsum(e['value'] for e in events)
            if not math.isfinite(value):
                raise ValueError('Nonfinite badge value')
            hits.append(dict(badge_id=project['kind'], value=value, unit=events[0]['unit'], pilot=project['pilot']))
        rows.append(dict(design_id=request['design_id'], setting_id=request['setting_id'], launch_id=request['launch_id'], tilt_deg=trial['world_x_perturbation_deg'], status='completed', distance_m=distance, badge_hits=hits, setting_fingerprint=fingerprint))
    if not math.isclose(math.fsum(r['distance_m'] for r in rows)/3, summary['exploratory_mean_distance_m'], rel_tol=0, abs_tol=1e-8):
        raise ValueError('Triplicate mean differs from recomputed flights')
    if _describe_worker(kit) != setting:
        raise ValueError('Setting sources or atmosphere changed during recomputation')
    return dict(rows=rows, setting_definition=setting_definition, setting_fingerprint=fingerprint)

def _invoke(request):
    cache = Path(tempfile.gettempdir()) / 'paper-ensemble-mpl'
    cache.mkdir(exist_ok=True)
    env = dict(os.environ, MPLCONFIGDIR=str(cache), OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1', MPLBACKEND='Agg')
    process = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--worker'], input=json.dumps(request), text=True, capture_output=True, timeout=600, env=env)
    if process.returncode:
        raise ValueError('Saved-flight verification failed: ' + process.stderr.strip()[-1800:])
    return json.loads(process.stdout)


def describe_setting(kit_root=None):
    """Return actual atmosphere and source fingerprint before launching a kit."""
    return _invoke(dict(action='describe', kit_root=str(Path(kit_root or DEFAULT_KIT).resolve())))


def read_trials(triplicate_dir, design_id, setting_id, launch_id, *, kit_root=None, expected_setting_fingerprint=None):
    """Return three rechecked rows. Input archives must be evaluator-owned.

    Pilot observations are included with pilot=True. The aggregate must exclude
    its registered pilot_ids when awarding official badges. setting_id is bound
    by the caller's registry to the returned source-and-atmosphere fingerprint.
    """
    for name, value in (('design_id', design_id), ('setting_id', setting_id), ('launch_id', launch_id)):
        if not isinstance(value, str) or not value or len(value) > 256:
            raise ValueError(name + ' must be a nonempty bounded string')
    request = dict(triplicate_dir=str(Path(triplicate_dir).resolve()), design_id=design_id, setting_id=setting_id, launch_id=launch_id, kit_root=str(Path(kit_root or DEFAULT_KIT).resolve()), expected_setting_fingerprint=expected_setting_fingerprint)
    result = _invoke(request)
    return result['rows']

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true')
    args = parser.parse_args()
    if not args.worker:
        parser.error('Import read_trials for the public API')
    request = json.load(sys.stdin)
    with contextlib.redirect_stdout(sys.stderr):
        result = _describe_worker(request['kit_root']) if request.get('action') == 'describe' else _worker(request)
    print(json.dumps(result, allow_nan=False))
