"""Unit controls for tools/shape_guard.py. Synthetic geometry only; no kit replay."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import numpy as np
from shapely import union_all, polygonize, get_parts, set_precision, constrained_delaunay_triangles
from shapely.geometry import Polygon
from scipy.spatial import ConvexHull
from shape_guard import geometry


def rectangle(x, y):
    return np.array([[[0., 0, 0], [x, 0, 0], [x, y, 0]], [[0., 0, 0], [x, y, 0], [0, y, 0]]])


def layers(v, f):
    """Split coplanar overlapping faces into stacked 0.11 mm layers (study helper)."""
    groups = []
    for t in v[f]:
        n = np.cross(t[1] - t[0], t[2] - t[0]); n /= np.linalg.norm(n)
        for a, p, ts in groups:
            if np.linalg.norm(np.cross(n, a)) < 1e-8 and abs(a @ (p - t[0])) < 1e-5:
                break
        else:
            a, p, ts = n, t[0], []
            groups.append((a, p, ts))
        ts.append(t)
    result = []
    for a, p, ts in groups:
        u = ts[0][1] - p; u = u / np.linalg.norm(u); axes = np.stack([u, np.cross(a, u)])
        polys = [set_precision(Polygon((t - p) @ axes.T), 1e-6) for t in ts]
        cells = get_parts(polygonize([union_all([q.boundary for q in polys], grid_size=1e-6)]))
        for c in cells:
            count = sum(q.covers(c.representative_point()) for q in polys)
            for tri in get_parts(constrained_delaunay_triangles(c)):
                for k in range(count):
                    result.append(np.array(tri.exterior.coords)[:3] @ axes + p + a * .11 * (k - (count - 1) / 2))
    return np.array(result)


def tube(n):
    """24 longitudinal facets, 210 mm total perimeter over all wraps."""
    phi = np.arange(24) * np.pi / 12; R = 210 / (n * 48 * np.sin(np.pi / 24))
    v = np.array([[x, R * np.cos(a), R * np.sin(a)] for x in (0, 297) for a in phi])
    f = np.array([t for i in range(24) for t in ([i, (i + 1) % 24, i + 24], [i + 24, (i + 1) % 24, 24 + (i + 1) % 24])] * n)
    return layers(v, f)


def ball(d):
    """Crumpled-ball proxy: a jittered spherical shell of diameter d mm."""
    i = np.arange(450); z = 1 - 2 * (i + .5) / len(i); r = np.sqrt(1 - z * z)
    theta = i * 2.399963229728653
    v = np.column_stack([r * np.cos(theta), r * np.sin(theta), z])
    f = ConvexHull(v).simplices
    v *= ((1 - .20 * np.random.default_rng(16).random(len(i)))[:, None] * d / 2)
    return v[f]


class Checks(unittest.TestCase):
    def test_strip(self):
        self.assertEqual(geometry(rectangle(297, 26.25))['flags'], ['compact envelope', 'small', 'slender'])

    def test_slender_margin(self):
        # 0.18 x length: a quarter-width A4 strip (ratio 0.1768) stays slender,
        # while a Basic Dart-like 50.39 mm over 267.97 mm (ratio 0.1881) passes.
        self.assertIn('slender', geometry(rectangle(297, 52.5))['flags'])
        self.assertNotIn('slender', geometry(rectangle(267.97, 50.39))['flags'])
        self.assertNotIn('slender', geometry(rectangle(300, 54.01))['flags'])
        self.assertIn('slender', geometry(rectangle(300, 53.99))['flags'])

    def test_packet(self):
        for x in [74.25, 148.5]:
            self.assertEqual(geometry(rectangle(x, 52.5))['flags'], ['compact envelope'])

    def test_rotation(self):
        t = rectangle(297, 105)
        q = np.linalg.qr(np.random.default_rng(72).normal(size=(3, 3)))[0]
        m = geometry(t @ q + 17)
        np.testing.assert_allclose([m['length_mm'], m['width_mm'], m['depth_mm']], [297, 105, 0], atol=1e-5)
        self.assertFalse(m['flags'])

    def test_split(self):
        t = rectangle(150, 105)
        s = np.concatenate([t, t + [150, 0, 0]])
        for x in ['length_mm', 'width_mm', 'depth_mm', 'alignment']:
            self.assertAlmostEqual(geometry(s)[x], geometry(rectangle(300, 105))[x])

    def test_flat_sheet_and_hull_limit(self):
        m = geometry(rectangle(297, 210))
        self.assertAlmostEqual(m['hull_cm2'], 2 * 297 * 210 / 100)
        self.assertFalse(m['flags'])
        # 2 * 297 * 35 mm^2 = 207.9 cm^2 is the limit.
        self.assertNotIn('compact envelope', geometry(rectangle(297, 35.01))['flags'])
        self.assertIn('compact envelope', geometry(rectangle(297, 34.99))['flags'])

    def test_round(self):
        for t in [tube(1), ball(100)]:
            self.assertIn('round section', geometry(t)['flags'])

    def test_degenerate(self):
        with self.assertRaises(ValueError):
            geometry(np.zeros((1, 3, 3)))


if __name__ == '__main__':
    unittest.main()
