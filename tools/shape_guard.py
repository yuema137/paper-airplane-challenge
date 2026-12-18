"""Mechanical shape-eligibility check for community entries.

The flight model treats the folded paper as thin lifting surfaces. Shapes far
outside that range (thick narrow stacks, compact packets, crumpled balls and
tubes) are ineligible: a design with any flag below is not ranked. The rule is
deterministic and involves no human judgement. It is not a test of whether a
design "looks like a plane": flat sheets, V folds and a sheet folded once
lengthwise (a closed V) are all eligible.

Geometry comes from the evaluator's own fold replay (the same path used by
kit/evaluate.py and tools/surface_guard.py). Every paper layer counts by area.
No flight is run and no score is changed.

Exit status: 0 eligible, 3 ineligible (one or more flags), 1 unresolved (the
design could not be replayed; it is not ranked either).
"""
import numpy as np
from scipy.spatial import ConvexHull

# Thresholds (lengths in mm, areas in mm^2).
MIN_HULL_MM2 = 210 * 297 / 3     # 207.9 cm^2, one third of one face of A4
MIN_WIDTH_MM = 35.0
# A flat strip a quarter of the A4 width (52.5 x 297 mm, ratio 0.1768) must stay
# slender; an ordinary Basic Dart (50.39 x 267.97 mm, ratio 0.1881) must not.
# 0.18 sits between them and leaves the dart a 2.2 mm (4.3%) margin.
MIN_WIDTH_TO_LENGTH = 0.18
MAX_DEPTH_TO_WIDTH = 0.8
MAX_ROUND_ALIGNMENT = 0.55

FLAGS = {
    'compact envelope': 'convex-hull area of the paper mid-surface below 207.9 cm^2 '
                        '(a flat sheet counts both faces: twice its planar hull area)',
    'small': 'area-weighted equivalent width below 35 mm',
    'slender': 'equivalent width below 0.18 x equivalent length',
    'round section': 'depth above 0.8 x width and largest eigenvalue of the '
                     'area-weighted mean n n^T at most 0.55 (scattered surface normals)',
}

INELIGIBLE = ('Ineligible: this shape is outside the thin-wing range of the flight model. '
              'It is not ranked on the leaderboard.')


def geometry(t):
    """Eligibility metrics for paper triangles ``t`` of shape (n, 3, 3) in mm.

    Exact second moments of uniform triangular laminae; every layer is kept.
    Length, width and depth are sqrt(12 * eigenvalues) of the area-weighted
    covariance, largest first.
    """
    t = np.asarray(t, dtype=float)
    normal = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    area = np.linalg.norm(normal, axis=1)
    if not len(area) or not np.isfinite(area).all() or min(area) <= 0:
        raise ValueError('Degenerate paper mesh')
    unit = normal / area[:, None]
    mass = area / area.sum()
    a = t - mass @ t.mean(axis=1)
    s = a.sum(axis=1)
    cov = (np.einsum('i,ijk,ijl->kl', mass, a, a) + (s.T * mass) @ s) / 12
    length, width, depth = np.sqrt(np.maximum(0, 12 * np.linalg.eigvalsh(cov)[::-1]))
    alignment = np.linalg.eigvalsh((unit.T * mass) @ unit)[-1]
    # Twice the planar hull area is the continuous flat limit of hull surface.
    pts = t.reshape(-1, 3)
    pts = pts - pts.mean(axis=0)
    _, sv, basis = np.linalg.svd(pts, full_matrices=False)
    if sv[-1] <= sv[0] * 1e-9:
        hull = 2 * ConvexHull(pts @ basis[:2].T).volume
    else:
        hull = ConvexHull(pts).area
    flags = []
    if hull < MIN_HULL_MM2:
        flags.append('compact envelope')
    if width < MIN_WIDTH_MM:
        flags.append('small')
    if width < MIN_WIDTH_TO_LENGTH * length:
        flags.append('slender')
    if depth > MAX_DEPTH_TO_WIDTH * width and alignment <= MAX_ROUND_ALIGNMENT:
        flags.append('round section')
    return dict(hull_cm2=float(hull / 100), length_mm=float(length), width_mm=float(width),
                depth_mm=float(depth), alignment=float(alignment), flags=flags)


def verdict(metrics, digest):
    flagged = bool(metrics['flags'])
    return dict(status='ineligible' if flagged else 'eligible', source_sha256=digest,
                geometry=metrics, reasons=[FLAGS[f] for f in metrics['flags']],
                leaderboard='not ranked' if flagged else 'may be ranked',
                note=INELIGIBLE if flagged else 'Within the shape range of the thin-wing flight model.')


def replay_geometry(session, source):
    """Triangles (mm) of the evaluator's reconstructed paper for one design file."""
    doc, digest = session.engine.read(source)
    g = session.runner.verify(doc)['evaluator_geometry']
    return np.asarray(g['spatial_xyz_m'], float)[np.asarray(g['triangles'], int)] * 1000, digest


def open_session(cache):
    import sys
    from pathlib import Path
    kit = Path(__file__).resolve().parents[1] / 'kit'
    sys.path.insert(0, str(kit))
    from preflight import check
    from warm_session import ReplaySession
    check()
    return ReplaySession(kit / 'runtime/baseline', adapter=kit / 'origin_adapter.py',
                         font_cache=Path(cache))


def inspect_designs(sources):
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as cache:
        session = open_session(cache)
        out = []
        for source in sources:
            t, digest = replay_geometry(session, source)
            out.append(verdict(geometry(t), digest))
        return out


if __name__ == '__main__':
    import argparse
    import json
    from pathlib import Path
    cli = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    cli.add_argument('design', type=Path)
    args = cli.parse_args()
    try:
        result = inspect_designs([args.design])[0]
    except Exception as exc:
        print(json.dumps(dict(status='unresolved', reason=str(exc), score_m=None,
                              leaderboard='not ranked'), indent=2))
        raise SystemExit(1)
    print(json.dumps(result, allow_nan=False, indent=2))
    if result['status'] != 'eligible':
        raise SystemExit(3)
