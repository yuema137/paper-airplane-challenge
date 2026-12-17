"""Bounded rejection guard for witnessed transverse crossings during folding.

Call once on the base design before any trial perturbations. The ordinary input
verifier runs first. No witness at sampled poses is NOT continuous fold approval.
This module works both in openphysics/v2 and packaged at paper-a4/fold_guard.py.
"""
from pathlib import Path
import math
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
PAPER = HERE if (HERE/'submission'/'verify_submission.py').is_file() else HERE.parents[1]
sys.path[:0] = [str(PAPER/'submission'), str(PAPER)]
import verify_submission as checker
from replay_dart import rotate, TOL
from fold_collisions import find_transverse_intersections

ANGLE_STEP_DEG = 15.0
MAX_POSES = 2048
MAX_WORK = 100_000_000
MAX_CELLS = 256
MAX_VERTICES = 8192
MAX_SECONDS = 90.0
VERSION = 'sampled-transverse-fold-rejection-v1'


def check(design):
    """Return sampling-only receipt; ValueError=invalid, RuntimeError=unresolved.

    Resource bounds are evaluator constants, never submission fields. Work is a
    conservative polygon-pair/vertex count, not a claim about exact FLOPs. The
    enclosing evaluation worker must retain its process memory and wall limits:
    deadline checks cannot interrupt an already-running geometry-library call.
    """
    start = time.monotonic()
    counters = dict(sampled_poses=0, work_units=0, visited_hinges=0)

    def deadline():
        if time.monotonic()-start > MAX_SECONDS:
            raise RuntimeError('fold guard elapsed-time budget exhausted')

    def motion(event):
        deadline()
        op = event['operation']
        if op['kind'] != 'hinge_rotate':
            return  # rigid poses preserve intersections; removal cannot add one
        counters['visited_hinges'] += 1
        before = event['before']
        count = len(before)
        vertices = sum(len(p['xyz']) for p in before)
        if count > MAX_CELLS or vertices > MAX_VERTICES:
            raise RuntimeError('fold guard geometry budget exhausted')
        moving = {p['id'] for p in event['moving']}
        angle = op['delta_angle_deg']
        intervals = max(1, math.ceil(abs(angle)/ANGLE_STEP_DEG))
        # Covers pair traversal, vertex-plane work and within-cell diameter work.
        per_pose = count*count + count*vertices + sum(len(p['xyz'])**2 for p in before)
        origin = np.asarray(op['axis_world_origin_m'], dtype=float)
        axis = np.asarray(op['axis_world_direction'], dtype=float)
        for i in range(intervals+1):
            deadline()
            if counters['sampled_poses'] >= MAX_POSES or counters['work_units']+per_pose > MAX_WORK:
                raise RuntimeError('fold guard sampled-geometry work budget exhausted')
            theta = angle*i/intervals
            pieces = [{**p, 'xyz': rotate(p['xyz'], origin, axis, theta)}
                      if p['id'] in moving else p for p in before]
            counters['sampled_poses'] += 1
            counters['work_units'] += per_pose
            hits = find_transverse_intersections(pieces, limit=1, tolerance=TOL)
            deadline()
            if hits:
                hit = hits[0]
                raise ValueError(
                    f"fold motion crosses transversely: operation {op['id']!r}, "
                    f"signed angle {theta:.12g} deg, replayed cells "
                    f"{hit['cell_pair']}, intersection {hit['intersection_length_m']:.12g} m")

    try:
        # Exactly one original verification, before sampling. Do not run any
        # flight or trust the submitted final mesh as the collision geometry.
        original = checker.verify(design)
        deadline()
        checker.replay(design['operations'], on_motion=motion)
        deadline()
    except (MemoryError, RecursionError) as exc:
        raise RuntimeError('fold guard resource exhaustion') from exc
    return dict(version=VERSION, status='no-crossing-observed-at-sampled-poses',
                original_input_status=original['status'], **counters,
                angle_step_deg=ANGLE_STEP_DEG, tolerance_m=TOL,
                continuous_collision_free_certified=False,
                scope='sampled strict open-interior transverse crossings only; '
                      'continuous motion, coplanar layer order, thickness and tangency remain unverified')
