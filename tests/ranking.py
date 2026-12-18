"""Public ranking draws and the tie rule. No flights run."""
import json, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
sys.path.insert(0, str(root / 'kit'))
import ranking
import protocol, check_trials

data = json.loads((root / 'docs/results.json').read_text())


def same_noise(a, b, tol=1e-12):
    """Stored release noise against a recomputed draw: integers exact, angles within tol degrees.

    The inverse normal CDF can differ in the last binary digit across platforms
    (e.g. -5.659015230509655 vs -5.659015230509656 deg), so floats use a tolerance.
    """
    if set(a) != set(b):
        return False
    for k in a:
        x, y = a[k], b[k]
        if type(x) is int and type(y) is int:
            if x != y:
                return False
        elif abs(float(x) - float(y)) > tol:
            return False
    return True


# Practice draws: the public seed is untouched and matches every published draw.
assert protocol.SEED == check_trials.SEED == data['seed'] == ranking.PRACTICE_SEED
for key, record in data['records'].items():
    design = json.loads((root / 'docs/inputs' / (key + '.json')).read_text())
    for i in range(5):
        a = protocol.draw(design, i)
        assert a == protocol.draw(design, i, seed=protocol.SEED) == check_trials.expected(design, i)
        assert same_noise(a[1], record['draws'][i]), (key, i)

# Ranking draws: N fixed public draws in blocks of five through the same protocol.
doc = json.loads((root / 'docs/inputs/v-25.json').read_text())
rows = list(ranking.draws(doc))
assert ranking.N == len(rows) == 10 and ranking.RANKING_SEED == 'openphysics-paper-airplane/ranking-v1'
noises = [json.dumps(r[4], sort_keys=True) for r in rows]
assert len(set(noises)) == 10 and rows == list(ranking.draws(doc))
practice = {json.dumps(protocol.draw(doc, i)[1], sort_keys=True) for i in range(5)}
assert not practice & set(noises)
for k, b, i, actual, noise in rows:
    check_trials.SEED = ranking.block_seed(b)
    assert check_trials.expected(doc, i) == (actual, noise)
check_trials.SEED = protocol.SEED
# The draws depend only on the seed and index, not on the design (a velocity
# elevation outside the allowed range would be redrawn; none is near the limits here).
other = json.loads((root / 'docs/inputs/basic-30.json').read_text())
assert [r[4] for r in ranking.draws(other)] == [r[4] for r in rows]

# Ties: under 0.05 m, or the paired 95% interval contains zero.
base = [50 + (k % 7) for k in range(10)]
assert ranking.tied(base, [x + .049 for x in base])
assert not ranking.tied(base, [x + .06 for x in base])               # consistent 6 cm gain
noisy = [x + (3.4 if k % 2 else -2.8) for k, x in enumerate(base)]
assert ranking.tied(base, noisy)                                      # mean +0.3 m, wide interval
assert not ranking.tied(base, [x + 1 + .1 * (k % 3) for k, x in enumerate(base)])
places = ranking.rank({'A': [x + 3 for x in base], 'B': noisy, 'C': base})
assert [p[:2] for p in places] == [(1, 'A'), (2, 'B'), (2, 'C')], places
print('Practice draws unchanged (75), 10 public ranking draws, block audit draws and tie rule passed.')
