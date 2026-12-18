"""End-to-end shape eligibility on the evaluator's own fold replay.

Run with the pinned kit environment from the repository root. Every reference
design must be eligible; the stacked controls must be ineligible (not ranked).
"""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from shape_guard import open_session, replay_geometry, geometry, verdict

fixtures = root / 'tests/fixtures/shape-guard'
# Physics Commons maintainers' retest (v1.0): their prior joint Basic Dart
# (50.39 mm equivalent width over 267.97 mm, ratio 0.1881) and three optimized
# entries from their documented search must be eligible.
maintainer_eligible = ['design-prior-joint-basic-30-1.json', 'design-v1-basicdart-basic-30-733-0034.json',
                       'design-v1-basicdart-basic-30-733-0084.json', 'design-v1-vwing-v-25-731-0015.json']
eligible = sorted((root / 'docs/inputs').glob('*.json')) + sorted((root / 'docs/examples').glob('*.json')) \
    + sorted((root / 'kit/examples').glob('*.json')) + [fixtures / 'strip2.json'] \
    + [fixtures / name for name in maintainer_eligible]
for record in json.loads((root / 'community-results.json').read_text()):
    path = root / 'reviewed' / str(record['issue']) / 'design.json'
    if path.is_file():
        eligible.append(path)
ineligible = {
    # A flat strip a quarter of the A4 width: 52.5 / 297 = 0.1768 < 0.18.
    'strip4.json': ['slender'],
    'strip8.json': ['compact envelope', 'small', 'slender'],
    'packet8.json': ['compact envelope'],
    # Equivalent of the maintainer's three-fold ~26 mm flat stick (165.91 m in v0.1).
    'stick-3fold-40ms.json': ['compact envelope', 'small', 'slender'],
    # Compact stick and dart from the Physics Commons maintainers' retest.
    'design-compact-stick-3-nose32.json': ['compact envelope', 'small', 'slender'],
    'design-compact-dart-3-nose32.json': ['compact envelope', 'small', 'slender'],
}

with TemporaryDirectory() as cache:
    session = open_session(cache)
    for path in eligible:
        t, digest = replay_geometry(session, path)
        result = verdict(geometry(t), digest)
        assert result['status'] == 'eligible' and result['leaderboard'] == 'may be ranked', (path.name, result)
    for name, flags in ineligible.items():
        t, digest = replay_geometry(session, fixtures / name)
        result = verdict(geometry(t), digest)
        assert result['status'] == 'ineligible' and result['geometry']['flags'] == flags, (name, result)
        assert result['leaderboard'] == 'not ranked'
        print(name, result['geometry']['flags'], round(result['geometry']['width_mm'], 2), 'mm wide,',
              round(result['geometry']['hull_cm2'], 2), 'cm2 hull')
print(f'{len(eligible)} reference, maintainer and control designs eligible; '
      f'{len(ineligible)} stacked controls ineligible.')
