"""TDD specs for paired three-way evaluation guardrails."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from memory_kit.eval import PairedCase, evaluate_paired  # noqa: E402


def cases(n, delta_a=1.0, delta_b=0.5):
    return [
        PairedCase(f"t{i}", 0.5, 0.5 + delta_b, 0.5 + delta_a)
        for i in range(n)
    ]


class PairedEvalSpec(unittest.TestCase):
    def test_unregistered_primary_metric_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_paired(
                cases(40),
                primary_metric="post_hoc_metric",
                registered_primary_metric="task_success",
            )

    def test_small_sample_is_inconclusive_not_auto_rollback(self):
        verdict = evaluate_paired(
            cases(8, delta_a=-1.0, delta_b=-0.5),
            primary_metric="task_success",
            registered_primary_metric="task_success",
        )
        self.assertEqual(verdict.status, "inconclusive")
        self.assertEqual(verdict.n, 8)
        self.assertEqual(verdict.c_minus_a, -1.0)
        self.assertEqual(len(verdict.per_case_deltas), 8)

    def test_negative_delta_on_full_sample_is_review_not_silent_rollback(self):
        verdict = evaluate_paired(
            cases(35, delta_a=-0.4, delta_b=-0.2),
            primary_metric="task_success",
            registered_primary_metric="task_success",
        )
        self.assertEqual(verdict.status, "review")
        self.assertTrue(any("review" in r.lower() for r in verdict.reasons))

    def test_positive_delta_is_positive_signal(self):
        verdict = evaluate_paired(
            cases(35),
            primary_metric="task_success",
            registered_primary_metric="task_success",
        )
        self.assertEqual(verdict.status, "positive_signal")
        self.assertGreater(verdict.c_minus_a, 0)
        self.assertGreater(verdict.c_minus_b, 0)


if __name__ == "__main__":
    unittest.main()
