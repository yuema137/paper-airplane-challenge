"""Portable internal controls; no gallery, saved receipts or flight simulator."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
PAPER = HERE if (HERE/'submission').is_dir() else HERE.parents[1]
sys.path[:0] = [str(HERE), str(PAPER)]
import fold_guard as guard
import test_portable_folds as fixtures


class GuardTests(unittest.TestCase):
    def test_simple_fold_allows_shared_crease(self):
        result = guard.check(fixtures.folded_doc(90.))
        self.assertEqual(result['status'], 'no-crossing-observed-at-sampled-poses')
        self.assertFalse(result['continuous_collision_free_certified'])
        self.assertEqual(result['sampled_poses'], 7)

    def test_folded_stack_allows_coplanar_layers(self):
        guard.check(fixtures.stacked_crossfold_doc())

    def test_hidden_crossing_rejected_despite_accepted_endpoint(self):
        design, _ = fixtures.two_corner_doc(-180.)
        self.assertEqual(guard.checker.verify(design)['status'], 'input-replay-verified')
        with self.assertRaisesRegex(ValueError, r"rear.*-150.*0.001262"):
            guard.check(design)

    def test_opposite_signed_path_not_equated_with_same_endpoint(self):
        design, _ = fixtures.two_corner_doc(180.)
        guard.check(design)

    def test_shorter_path_control(self):
        design, _ = fixtures.two_corner_doc(-90.)
        guard.check(design)

    def test_invalid_original_rejected_before_sampling(self):
        design = fixtures.folded_doc(90.)
        design['operations'][0]['axis_world_origin_m'] = [0., .05, 0.]
        with patch.object(guard, 'find_transverse_intersections') as sampled:
            with self.assertRaises(ValueError):
                guard.check(design)
            sampled.assert_not_called()

    def test_original_verifier_only_called_once(self):
        with patch.object(guard.checker, 'verify', wraps=guard.checker.verify) as verify:
            guard.check(fixtures.folded_doc(90.))
            self.assertEqual(verify.call_count, 1)

    def test_zero_pose_budget_is_unresolved(self):
        with patch.object(guard, 'MAX_POSES', 0):
            with self.assertRaisesRegex(RuntimeError, 'budget'):
                guard.check(fixtures.folded_doc(90.))

    def test_zero_work_budget_is_unresolved(self):
        with patch.object(guard, 'MAX_WORK', 0):
            with self.assertRaisesRegex(RuntimeError, 'budget'):
                guard.check(fixtures.folded_doc(90.))

    def test_elapsed_budget_is_unresolved(self):
        with patch.object(guard, 'MAX_SECONDS', -1.):
            with self.assertRaisesRegex(RuntimeError, 'elapsed-time'):
                guard.check(fixtures.folded_doc(90.))

    def test_library_memory_failure_is_unresolved(self):
        with patch.object(guard, 'find_transverse_intersections', side_effect=MemoryError):
            with self.assertRaisesRegex(RuntimeError, 'resource exhaustion'):
                guard.check(fixtures.folded_doc(90.))

    def test_submission_not_mutated(self):
        design = fixtures.stacked_crossfold_doc()
        saved = copy.deepcopy(design)
        guard.check(design)
        self.assertEqual(design, saved)


if __name__ == '__main__':
    unittest.main(verbosity=2)
