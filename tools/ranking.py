"""Rank community entries on a larger public set of release draws.

The five public draws (seed openphysics-paper-airplane/preview-01) stay the
practice set. Rankings use N = 10 release draws from a second fixed public
seed. Every design gets the same ten draws (seed and index); a velocity
elevation outside the allowed range is redrawn, so realized perturbations can
differ near the elevation limits. Tuning to particular draws then gains little.

Ranking draws reuse kit/protocol.py unchanged. Draw k (0-based) is
protocol.draw(design, k % 5, seed=f'{RANKING_SEED}/block-{k // 5}'), so each
block of five is an ordinary five-release protocol run under a derived seed
and is audited by the kit's own check_trials.py. The practice seed and its
draws are never touched.

Commands (kit environment, repository root):
  python tools/ranking.py evaluate DESIGN --output NEW_DIR
  python tools/ranking.py compare A/ranking.json B/ranking.json
"""
from pathlib import Path
import json, math, os, sys

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'kit'
RANKING_SEED = 'openphysics-paper-airplane/ranking-v1'
PRACTICE_SEED = 'openphysics-paper-airplane/preview-01'
BLOCK = 5
N = 10
TIE_M = 0.05


def block_seed(block):
    return f'{RANKING_SEED}/block-{block}'


def draws(doc, count=N):
    """Yield (k, block, index, sampled design, noise) for the ranking draws."""
    sys.path.insert(0, str(KIT))
    from protocol import draw, N as PROTOCOL_N
    assert PROTOCOL_N == BLOCK and count % BLOCK == 0
    for k in range(count):
        actual, noise = draw(doc, k % BLOCK, seed=block_seed(k // BLOCK))
        yield k, k // BLOCK, k % BLOCK, actual, noise


def fly(source, output, blocks):
    """Fly the given blocks of five with the pinned kit (one process, sequential)."""
    sys.path.insert(0, str(KIT))
    for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
        os.environ[key] = '1'
    from preflight import check as preflight
    from protocol import VERSION
    from warm_session import ReplaySession, write, digest
    preflight()
    source, output = Path(source), Path(output).resolve()
    if output.exists():
        raise ValueError('Choose a new output directory')
    output.mkdir(parents=True)
    staged = output / 'source.json'
    staged.write_bytes(source.read_bytes())
    session = ReplaySession(KIT / 'runtime/baseline', adapter=KIT / 'origin_adapter.py', font_cache=output / 'font-cache')
    doc, h = session.engine.read(staged)
    session.runner.verify(doc)
    for k, b, i, actual, noise in draws(doc):
        if b not in blocks:
            continue
        dest = output / f'block-{b}' / str(i + 1)
        dest.mkdir(parents=True)
        write(dest / 'input.json', actual)
        write(dest / 'draw.json', dict(protocol=VERSION, seed=block_seed(b), base_sha256=h, noise=noise,
                                       launch=actual['launch'], protocol_sha256=digest(KIT / 'protocol.py')))
        profile = session.run(dest / 'input.json', dest / 'flight')
        write(dest / 'profile.json', profile)
        print(json.dumps(dict(draw=k + 1, status=profile['status'], distance_m=profile['distance_m'])), flush=True)
        if profile['status'] != 'completed-exploratory-flight' or profile['returncode'] != 0:
            return False
    return True


def audit(output):
    """Audit every block of five and score the entry. All N draws must complete."""
    sys.path.insert(0, str(KIT))
    import check_trials
    from warm_session import write
    output = Path(output).resolve()
    staged = output / 'source.json'
    result = dict(schema='paper-airplanes:ranking-v1', ranking_seed=RANKING_SEED, ranking_draws=N,
                  source_sha256=check_trials.sha(staged), status='unranked', distances_m=None, mean_m=None)
    distances = []
    try:
        for b in range(N // BLOCK):
            # check_trials takes its seed from a module constant; restore it afterwards.
            check_trials.SEED = block_seed(b)
            try:
                distances.extend(check_trials.check(staged, output / f'block-{b}')['distances_m'])
            finally:
                check_trials.SEED = PRACTICE_SEED
    except Exception as e:
        result['reason'] = type(e).__name__ + ': ' + str(e)
    else:
        result.update(status='ranked', distances_m=distances, mean_m=math.fsum(distances) / N)
    result['model_validity'] = validity(output)
    write(output / 'ranking.json', result)
    return result


def validity(output):
    """Advisory model-validity fractions for the ranking draws (kit/validity.py).

    Reported for information only. They never make a design ineligible, unrank
    it or change a score; shape eligibility (tools/shape_guard.py) is the only
    model-range rule.
    """
    sys.path.insert(0, str(KIT))
    import validity as kit_validity
    flights = []
    try:
        for b in range(N // BLOCK):
            flights.extend(kit_validity.assess(Path(output) / f'block-{b}')['flights'])
    except Exception as e:
        return dict(status='unavailable', reason=type(e).__name__ + ': ' + str(e), advisory=kit_validity.ADVISORY_NOTE)
    return dict(version=kit_validity.VERSION,
                outside_validity_fractions=[f['outside_validity_fraction'] for f in flights],
                high_alpha_fractions=[f['high_alpha_fraction'] for f in flights],
                spanwise_flow_fractions=[f['spanwise_flow_fraction'] for f in flights],
                mean_outside_validity_fraction=math.fsum(f['outside_validity_fraction'] for f in flights) / len(flights),
                advisory=kit_validity.ADVISORY_NOTE)


def t975(df):
    from scipy.stats import t
    return float(t.ppf(0.975, df))


def tied(a, b):
    """Tie rule: |mean difference| < 0.05 m, or the paired 95% t-interval contains 0."""
    if len(a) != len(b) or len(a) < 2:
        raise ValueError('Paired distances over the same ranking draws required')
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    m = math.fsum(d) / n
    if abs(m) < TIE_M:
        return True
    sd = math.sqrt(math.fsum((x - m) ** 2 for x in d) / (n - 1))
    return abs(m) <= t975(n - 1) * sd / math.sqrt(n)


def rank(entries):
    """entries: {name: distances}. Highest mean first; a tie with the entry above shares its place."""
    order = sorted(entries, key=lambda k: -math.fsum(entries[k]))
    places, place = [], 0
    for n, key in enumerate(order):
        if n == 0 or not tied(entries[order[n - 1]], entries[key]):
            place = n + 1
        places.append((place, key, math.fsum(entries[key]) / len(entries[key])))
    return places


def parse_blocks(text):
    lo, _, hi = text.partition('-')
    blocks = set(range(int(lo), int(hi or lo) + 1))
    if not blocks <= set(range(N // BLOCK)):
        raise ValueError('Blocks run from 0 to %d' % (N // BLOCK - 1))
    return blocks


if __name__ == '__main__':
    import argparse
    cli = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = cli.add_subparsers(dest='cmd', required=True)
    e = sub.add_parser('evaluate', help='fly all ranking draws, then audit and score')
    e.add_argument('design', type=Path); e.add_argument('--output', type=Path, required=True)
    c = sub.add_parser('compare'); c.add_argument('a', type=Path); c.add_argument('b', type=Path)
    args = cli.parse_args()
    if args.cmd == 'evaluate':
        completed = fly(args.design, args.output, parse_blocks(f'0-{N // BLOCK - 1}'))
        r = audit(args.output) if completed else dict(status='unranked', reason='a ranking flight did not complete')
        print(json.dumps(r, indent=2))
        raise SystemExit(0 if r['status'] == 'ranked' else 1)
    a, b = (json.loads(p.read_text()) for p in (args.a, args.b))
    if a.get('status') != 'ranked' or b.get('status') != 'ranked' or a['ranking_seed'] != b['ranking_seed']:
        raise SystemExit('Compare two ranked results from the same ranking draws')
    da, db = a['distances_m'], b['distances_m']
    print(json.dumps(dict(mean_difference_m=(math.fsum(da) - math.fsum(db)) / len(da), tied=tied(da, db)), indent=2))
