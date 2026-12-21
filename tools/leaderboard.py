"""Render only maintainer-verified, shape-eligible records. Never read issue text or run submissions."""
from pathlib import Path
import argparse, hashlib, json, math, re

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://yuema137.github.io/paper-airplane-challenge'
REPO = 'https://github.com/yuema137/paper-airplane-challenge'
START, END = '<!-- top-ten:start -->', '<!-- top-ten:end -->'
TIE_M = 0.05  # COMMUNITY.md: differences below 0.05 m are ties

COVERAGE_MAX_OUTSIDE = 0.5  # mean outside-validity fraction over the 5 practice draws

def is_covered(r):
    mv = r.get('model_validity')
    val = mv.get('mean_outside_validity_fraction') if isinstance(mv, dict) else None
    return type(val) in (float, int) and math.isfinite(val) and val <= COVERAGE_MAX_OUTSIDE

def mean(ds):
    if len(ds) != 5 or not all(type(x) in (float, int) and math.isfinite(x) and x >= 0 for x in ds):
        raise ValueError('Five valid distances required')
    return math.fsum(ds) / 5

def records(data, community):
    rows = []
    for key, r in data['records'].items():
        score = mean(r['distances'])
        if abs(score-r['score']) > 1e-10:
            raise ValueError(key)
        if not is_covered(r):
            continue
        name = 'Wide Dart' if r['name']=='Wide dart' else r['name']
        image = f'<img src="docs/covers/{r["cover"]}.svg" width="44" alt="">'
        guide = f'assets/guides/{r["cover"]}.pdf'
        link = f'[{image} {name}]({guide})'
        replay = f'[Replay]({SITE}/flight.html?run={key}&trial=0)'
        throw = f'{r["speed"]:g} m/s · {r["elevation"]:g}° / {r["pitch"]:g}°'
        rows.append((score,link,'Reference',throw,replay))
    seen = set()
    for r in community:
        issue = r['issue']
        if type(issue) is not int or issue < 1 or issue in seen:
            raise ValueError('One numbered entry per issue')
        seen.add(issue)
        if r['kit_sha256'] != data['competition_kit_sha256'] or not re.fullmatch('[0-9a-f]{64}',r['input_sha256']):
            raise ValueError('Check the input and evaluator hashes')
        if r.get('shape_check') != 'eligible':
            raise ValueError('Run tools/shape_guard.py; only an eligible shape is ranked')
        if r['verified'] is not True or not re.fullmatch(r'[\w .+#°-]{1,64}',r['name']) or not re.fullmatch('[a-zA-Z0-9-]{1,39}',r['author']):
            raise ValueError('Verify the entry and public credit')
        if not all(type(r[k]) in (float,int) and math.isfinite(r[k]) for k in ('speed','elevation','pitch')):
            raise ValueError('Missing launch parameters')
        if not 0 < r['speed'] <= 40 or max(abs(r['elevation']),abs(r['pitch'])) > 90:
            raise ValueError('Invalid launch parameters')
        if not is_covered(r):
            continue
        url = f'{REPO}/issues/{issue}'
        throw = f'{r["speed"]:g} m/s · {r["elevation"]:g}° / {r["pitch"]:g}°'
        rows.append((mean(r['distances']),f'[{r["name"]}]({url})',f'@{r["author"]}',throw,f'[#{issue}]({url})'))
    return sorted(rows,key=lambda row:-row[0])[:10]

def render(rows):
    lines = ['| Rank | Aircraft | Five-throw mean | Speed · Throw / nose | Credit | Flight |',
             '|:---:|:---|---:|:---|:---|:---|']
    previous = None
    for n,(score,name,author,throw,flight) in enumerate(rows,1):
        # Differences below 0.05 m are ties: share the place of the entry above.
        if previous is None or previous - score >= TIE_M:
            rank = n
        previous = score
        place = {1:'🥇',2:'🥈',3:'🥉'}.get(rank,str(rank))
        lines.append(f'| {place} | {name} | **{score:.4f} m** | {throw} | {author} | {flight} |')
    lines.append('')
    lines.append("Only flights inside the simulator's covered range are listed.")
    return '\n'.join(lines)

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    data=json.loads((ROOT/'docs/results.json').read_text())
    if hashlib.sha256((ROOT/'docs/paper-airplanes-v1.0.zip').read_bytes()).hexdigest()!=data['competition_kit_sha256']:
        raise ValueError('Evaluator hash differs')
    from stunts import render_stunts
    community=json.loads((ROOT/'community-results.json').read_text())
    table=render(records(data,community))+'\n\n'+render_stunts(data,community)
    readme=ROOT/'README.md'
    old=readme.read_text()
    before,tail=old.split(START)
    _,after=tail.split(END)
    new=before+START+'\n'+table+'\n'+END+after
    if args.check:
        if new!=old:raise SystemExit('Rebuild with python tools/leaderboard.py')
    else:readme.write_text(new)
