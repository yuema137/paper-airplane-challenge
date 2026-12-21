"""Regenerate the static site's flight data from results.json and evaluate.py outputs.

Usage (repository root):

    python3 tools/build_site_data.py --results docs/results.json --eval-root EVAL_ROOT \
        [--eval KEY=DIR ...] [--docs docs] [--ranking RANKING_JSON] [--dry-run]

EVAL_ROOT/<key>/ must be an evaluate.py output folder for every record in
results.json (trials/<n>/flight/{trajectory.csv,paper_geometry.npz,result.json,
geometry.json} and trials/<n>/draw.json). --eval KEY=DIR overrides one folder.

Rewritten files (all under --docs):
  flight_tracks.js   full replay tracks, mesh, trajectory SHA-256s, track meta
  app-<sha12>.js     rows/hash data line, hero replay index, Flight lab table;
                     renamed to the first 12 hex digits of its new SHA-256
  board.html         only the app bundle file name
  player.js          the rows data used by flight.html (with coverage flags)
  preview.html       version label, covered entry order, means and per-throw distances
  play-top5.json     top 5 covered entries for the redesigned home page preview

Hand-written prose is left untouched. Output is a pure function of the inputs:
no timestamps, no randomness, and records keep their results.json order.
--ranking only cross-checks a ranking table against results.json; the site has
no existing slot for 10-draw ranking means, so they are not rendered.
"""
import argparse
import base64
import csv
import hashlib
import html
import json
import math
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CSV_HEADER = ['t_s', 'x_e', 'y_e', 'z_e', 'u_b', 'v_b', 'w_b', 'qx', 'qy', 'qz', 'qw', 'p', 'q', 'r',
              'lowest_surface_height_m']
APP_ROW_FIELDS = ['key', 'name', 'speed', 'elevation', 'pitch', 'cover', 'file', 'draws', 'distances',
                  'durations', 'score', 'details', 'badges']
PLAYER_ROW_FIELDS = ['key', 'name', 'speed', 'elevation', 'pitch', 'cover', 'distances', 'durations', 'draws',
                     'file', 'score']
PREVIEW_STRIDE_FRAMES = 500  # the leaderboard's side-view chart keeps every floor(n/500)-th frame plus the last


def fail(message):
    sys.exit('build_site_data: ' + message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def coverage_info(record):
    mv = record.get('model_validity')
    val = mv.get('mean_outside_validity_fraction') if isinstance(mv, dict) else None
    if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
        return val <= 0.5, float(val)
    return False, None


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def fixed(x, digits=2):
    """JavaScript Number.prototype.toFixed for finite doubles (ties round away from zero)."""
    return str(Decimal(x).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def signed(x):
    return ('+' if x >= 0 else '') + fixed(x)


def js_number(x):
    """String(x) in JavaScript for the integers and short decimals used in release settings."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return repr(x) if isinstance(x, float) else str(x)


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def replace_once(text, pattern, repl, what, flags=0):
    new, count = re.subn(pattern, repl, text, count=0, flags=flags)
    if count != 1:
        fail(f'expected exactly one {what}, found {count}')
    return new


def load_trial(folder, key, record, i):
    flight = folder / 'trials' / str(i + 1) / 'flight'
    raw = (flight / 'trajectory.csv').read_bytes()
    mesh_raw = (flight / 'paper_geometry.npz').read_bytes()
    receipt = json.loads((flight / 'result.json').read_text())
    geometry = json.loads((flight / 'geometry.json').read_text())
    noise = json.loads((folder / 'trials' / str(i + 1) / 'draw.json').read_text())['noise']
    csv_sha, mesh_sha = sha256(raw), sha256(mesh_raw)
    artifacts = receipt.get('artifacts_sha256', {})
    if artifacts.get('trajectory.csv') != csv_sha or artifacts.get('paper_geometry.npz') != mesh_sha:
        fail(f'{key} trial {i + 1}: artifact hashes in flight/result.json do not match the files')
    if noise != record['draws'][i]:
        fail(f'{key} trial {i + 1}: draw.json does not match results.json draws')
    if not close(receipt['distance_m'], record['distances'][i]):
        fail(f'{key} trial {i + 1}: distance {receipt["distance_m"]} != results.json {record["distances"][i]}')
    lines = list(csv.reader(raw.decode('ascii').splitlines()))
    if lines[0] != CSV_HEADER:
        fail(f'{key} trial {i + 1}: unexpected trajectory.csv header {lines[0]}')
    cols = {name: n for n, name in enumerate(CSV_HEADER)}
    data = [[float(v) for v in row] for row in lines[1:]]
    if not data or not close(data[-1][cols['t_s']], record['durations'][i]):
        fail(f'{key} trial {i + 1}: trajectory end time does not match results.json duration')
    with np.load(flight / 'paper_geometry.npz') as mesh:
        center = np.array(geometry['properties']['center_m'])
        transform = np.diag([-1., 1., -1.])  # source frame to body x-forward, y-right, z-down
        vertices = ((mesh['midsurface_xyz'] - center) @ transform.T).tolist()
        faces = mesh['faces'].tolist()
        collision = mesh['body_vertices'].tolist()
    return {
        'key': f'{key}-{i}', 'row_key': key, 'label': f'{key} / Draw {i + 1}', 'draw': record['draws'][i],
        't': [r[cols['t_s']] for r in data],
        'pos': [[r[cols['x_e']], r[cols['y_e']], r[cols['z_e']]] for r in data],
        'quat': [[r[cols['qx']], r[cols['qy']], r[cols['qz']], r[cols['qw']]] for r in data],
        'vertices': vertices, 'faces': faces, 'collision_vertices': collision,
        'duration': record['durations'][i], 'distance': record['distances'][i],
        'source_csv_sha256': csv_sha, 'source_mesh_sha256': mesh_sha,
        'compiled_function_sha256': receipt['compiled_function_sha256'],
    }


def chart_track(track):
    """[t, forward, left, height] samples for the leaderboard pop-up chart."""
    n = len(track['t'])
    stride = max(1, n // PREVIEW_STRIDE_FRAMES)
    picks = list(range(0, n, stride))
    if picks[-1] != n - 1:
        picks.append(n - 1)
    return [[track['t'][k], track['pos'][k][0], -track['pos'][k][1], -track['pos'][k][2]] for k in picks]


def design_file(docs, key, record):
    raw = (docs / 'inputs' / f'{key}.json').read_bytes()
    if sha256(raw) != record['input_sha256']:
        fail(f'docs/inputs/{key}.json does not match input_sha256 in results.json')
    return base64.b64encode(raw).decode('ascii')


def build_tracks_js(tracks, meta):
    return ('window.flightTracks=' + compact(tracks) + ';\n'
            'window.flightTrackMeta=' + compact(meta) + ';\n')


def build_app(text, records, app_rows, kit):
    lines = text.split('\n')
    hits = [n for n, line in enumerate(lines) if line.startswith('const art=') and ',rows=[' in line]
    if len(hits) != 1:
        fail('app bundle: expected one "const art=...,rows=[...],hash=..." data line')
    line = lines[hits[0]]
    a, b = line.index(',rows=['), line.rindex(',hash="')
    old_rows = json.loads(line[a + 6:b])
    lines[hits[0]] = line[:a] + ',rows=' + compact(app_rows) + ',hash=' + json.dumps(kit) + ';'
    text = '\n'.join(lines)
    keys = list(records)

    # Hero "Replay" button: keep pointing at the same design key.
    m = re.search(r'class="(?:cta|ghost)" data-flight="(\d+)"', text)
    if not m:
        fail('app bundle: hero replay button not found')
    hero_key = old_rows[int(m.group(1))]['key']
    if hero_key not in records:
        fail(f'app bundle: hero design {hero_key} is missing from results.json')
    text = replace_once(text, r'class="(cta|ghost)" data-flight="\d+"',
                        lambda g: f'class="{g.group(1)}" data-flight="{keys.index(hero_key)}"',
                        'hero replay button')

    # Flight lab "Try the same plane five times" table.
    m = re.search(r'flight\.html\?run=([^&"]+)&amp;trial=0&amp;from=lab', text)
    if not m:
        fail('app bundle: Flight lab table not found')
    lab_key = m.group(1)
    r = records[lab_key]
    if r['elevation'] == r['pitch']:
        setting = f'Throw and nose at {js_number(r["elevation"])}°'
    else:
        setting = f'Throw {js_number(r["elevation"])}° · Nose {js_number(r["pitch"])}°'
    caption = f'{html.escape(r["name"])} · {js_number(r["speed"])} m/s · {setting}'
    text = replace_once(text, r'(<h3>Try the same plane five times</h3><p>)[^<]*?(\. Choose any distance)',
                        lambda g: g.group(1) + caption + g.group(2), 'Flight lab caption')
    body = ''.join(
        f'<tr><th>{i + 1}</th><td>{signed(d["roll_deg"])}°</td><td>{signed(d["nose_deg"])}°</td>'
        f'<td>{signed(d["throw_deg"])}°</td><td><a class="link" href="flight.html?run={lab_key}&amp;trial={i}'
        f'&amp;from=lab">{fixed(r["distances"][i])}</a></td></tr>' for i, d in enumerate(r['draws']))
    text = replace_once(text, r'(<th>Metres</th></tr></thead><tbody>).*?(</tbody>)',
                        lambda g: g.group(1) + body + g.group(2), 'Flight lab table body')
    return text, hero_key, lab_key


def build_player(text, player_rows):
    lines = text.split('\n')
    hits = [n for n, line in enumerate(lines) if line.startswith('const rows=[')]
    if len(hits) != 1:
        fail('player.js: expected one "const rows=[...]" data line')
    line = lines[hits[0]]
    end = line.index('], el=id=>') + 1
    lines[hits[0]] = 'const rows=' + compact(player_rows) + line[end:]
    return '\n'.join(lines)


def build_preview(text, records, version):
    text = replace_once(text, r'<small>v[^<]*? · Reference flights</small>',
                        f'<small>v{html.escape(version)} · Reference flights</small>', 'preview version label')
    covered_records = [r for r in records.values() if coverage_info(r)[0]]
    ordered = sorted(covered_records, key=lambda r: -r['score'])  # stable: ties keep results.json order
    articles = []
    for r in ordered:
        links = ''.join(f'<a href="flight.html?run={r["key"]}&amp;trial={i}"><small>Throw {i + 1}</small>'
                        f'{fixed(d)} m</a>' for i, d in enumerate(r['distances']))
        articles.append(
            f'<article><h3><a href="folds.html#{r["cover"]}">{html.escape(r["name"])}</a> · {fixed(r["score"])} m</h3>'
            f'<p>{js_number(r["speed"])} m/s · Throw {js_number(r["elevation"])}° · Nose {js_number(r["pitch"])}° · '
            f'<a href="inputs/{r["key"]}.json" download>Design ↓</a></p><div class="links">{links}</div></article>')
    return replace_once(text, r'<div class="runs">.*?</div></main>',
                        lambda g: '<div class="runs">' + ''.join(articles) + '</div></main>', 'preview runs block',
                        flags=re.S)


def build_play_top5(records):
    covered_records = [r for r in records.values() if coverage_info(r)[0]]
    ordered = sorted(covered_records, key=lambda r: -r['score'])[:5]
    return [
        {
            'key': r['key'],
            'name': r['name'],
            'cover': r['cover'],
            'speed': r['speed'],
            'elevation': r['elevation'],
            'pitch': r['pitch'],
            'score': r['score'],
        }
        for r in ordered
    ]


def check_ranking(path, records):
    table = json.loads(Path(path).read_text())
    print(f'ranking table {path} ({table.get("ranking_draws")} draws, seed {table.get("ranking_seed")}):')
    for e in table.get('ranking', []):
        r = records.get(e['key'])
        note = 'missing from results.json' if r is None else (
            'practice mean matches' if close(e.get('practice_mean_m', float('nan')), r['score'])
            else f'practice mean {e.get("practice_mean_m")} != results.json score {r["score"]}')
        mean = e.get('ranking_mean_m')
        print(f'  {e.get("place")!s:>3} {e["key"]:<26} ranking mean {fixed(mean) if mean is not None else "-":>7} m  {note}')
    print('  (not rendered: the site has no existing slot for 10-draw ranking means)')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--results', default=str(ROOT / 'docs' / 'results.json'))
    ap.add_argument('--eval-root', required=True, help='folder holding one evaluate.py output folder per key')
    ap.add_argument('--eval', action='append', default=[], metavar='KEY=DIR', help='override one key\'s folder')
    ap.add_argument('--docs', default=str(ROOT / 'docs'))
    ap.add_argument('--ranking', help='optional ranking table to cross-check (not rendered)')
    ap.add_argument('--dry-run', action='store_true', help='validate and report without writing')
    args = ap.parse_args()

    docs = Path(args.docs).resolve()
    results = json.loads(Path(args.results).read_text())
    records = results['records']
    kit = results.get('reference_kit_sha256') or results['competition_kit_sha256']
    folders = {k: Path(args.eval_root) / k for k in records}
    for item in args.eval:
        k, _, d = item.partition('=')
        if k not in records:
            fail(f'--eval {item}: {k} is not a results.json record')
        folders[k] = Path(d)

    tracks, app_rows, player_rows = {}, [], []
    for key, record in records.items():
        if record['key'] != key or len(record['draws']) != 5 or len(record['distances']) != 5:
            fail(f'{key}: incomplete results.json record')
        tracks[key] = [load_trial(folders[key], key, record, i) for i in range(5)]
        file = design_file(docs, key, record)
        full = dict(record, file=file)
        covered, mean_out = coverage_info(record)
        app_rows.append({**{f: full[f] for f in APP_ROW_FIELDS},
                         'covered': covered, 'mean_outside_validity_fraction': mean_out,
                         'tracks': [chart_track(t) for t in tracks[key]], 'kit_sha256': kit})
        player_rows.append({**{f: full[f] for f in PLAYER_ROW_FIELDS},
                            'covered': covered, 'mean_outside_validity_fraction': mean_out})

    frames = sum(len(t['t']) for ts in tracks.values() for t in ts)
    if 'full_saved_frame_count' in results and frames != results['full_saved_frame_count']:
        fail(f'{frames} trajectory frames, results.json says {results["full_saved_frame_count"]}')
    meta = {'competition_kit_sha256': kit, 'rows': len(records), 'trials': 5 * len(records),
            'full_saved_frame_count': frames, 'coordinate_system': 'NED', 'no_temporal_subsampling': True}

    board_path = docs / 'board.html'
    board_html = board_path.read_text(encoding='utf-8')
    m = re.findall(r'\./app-([0-9a-f]{12})\.js', board_html)
    if len(m) != 1:
        fail('board.html: expected one ./app-<sha12>.js reference')
    old_app = docs / f'app-{m[0]}.js'
    app, hero_key, lab_key = build_app(old_app.read_text(encoding='utf-8'), records, app_rows, kit)
    app_bytes = app.encode('utf-8')
    new_app = docs / f'app-{sha256(app_bytes)[:12]}.js'

    outputs = {
        docs / 'flight_tracks.js': build_tracks_js(tracks, meta).encode('utf-8'),
        new_app: app_bytes,
        board_path: board_html.replace(f'./app-{m[0]}.js', f'./{new_app.name}').encode('utf-8'),
        docs / 'player.js': build_player((docs / 'player.js').read_text(encoding='utf-8'), player_rows).encode('utf-8'),
        docs / 'preview.html': build_preview((docs / 'preview.html').read_text(encoding='utf-8'), records,
                                             str(results['version'])).encode('utf-8'),
        docs / 'play-top5.json': compact(build_play_top5(records)).encode('utf-8'),
    }
    print(f'version {results["version"]}, kit {kit}, {len(records)} rows, {frames} frames; '
          f'hero replay {hero_key}, Flight lab {lab_key}')
    if args.ranking:
        check_ranking(args.ranking, records)
    for path, data in outputs.items():
        status = 'unchanged' if path.exists() and path.read_bytes() == data else 'rewritten'
        print(f'  {status:9} {path.relative_to(docs.parent)}  sha256 {sha256(data)}')
        if not args.dry_run and status == 'rewritten':
            path.write_bytes(data)
    if new_app != old_app:
        print(f'  removed   {old_app.relative_to(docs.parent)}')
        if not args.dry_run:
            old_app.unlink()


if __name__ == '__main__':
    main()
