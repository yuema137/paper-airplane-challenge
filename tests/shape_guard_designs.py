"""End-to-end shape review on the evaluator's own fold replay.

Run with the pinned kit environment from the repository root. Every reference
design must be eligible; the stacked controls must be held for review.
"""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from shape_guard import open_session, replay_geometry, geometry, verdict

fixtures = root / 'tests/fixtures/shape-guard'
eligible = sorted((root / 'docs/inputs').glob('*.json')) + sorted((root / 'docs/examples').glob('*.json')) \
    + sorted((root / 'kit/examples').glob('*.json')) + [fixtures / 'strip2.json']
for record in json.loads((root / 'community-results.json').read_text()):
    path = root / 'reviewed' / str(record['issue']) / 'design.json'
    if path.is_file():
        eligible.append(path)
held = {
    'strip4.json': ['slender'],
    'strip8.json': ['compact envelope', 'small', 'slender'],
    'packet8.json': ['compact envelope'],
    # Equivalent of the maintainer's three-fold ~26 mm flat stick (165.91 m in v0.1).
    'stick-3fold-40ms.json': ['compact envelope', 'small', 'slender'],
}

with TemporaryDirectory() as cache:
    session = open_session(cache)
    for path in eligible:
        t, digest = replay_geometry(session, path)
        result = verdict(geometry(t), digest)
        assert result['status'] == 'eligible', (path.name, result)
    for name, flags in held.items():
        t, digest = replay_geometry(session, fixtures / name)
        result = verdict(geometry(t), digest)
        assert result['status'] == 'held-for-review' and result['geometry']['flags'] == flags, (name, result)
        assert result['leaderboard'] == 'not scored until reviewed'
        print(name, result['geometry']['flags'], round(result['geometry']['width_mm'], 2), 'mm wide,',
              round(result['geometry']['hull_cm2'], 2), 'cm2 hull')
print(f'{len(eligible)} reference and control designs eligible; {len(held)} stacked controls held for review.')
