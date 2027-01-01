"""Read-only audit of the Phase 10 artifacts. Never start a confirmation."""
import unittest

from research.v6.phase10.verify_evidence import audit, check_inputs, read, sensitivity, verify


class ConfirmationEvidence(unittest.TestCase):
    def test_archive_and_joint_sensitivity(self):
        scores, lower = audit()
        self.assertEqual(len(scores), 5)
        self.assertAlmostEqual(min(v["lower"] for v in scores.values()), .9509044419830474, 12)
        grid = {args: (bound, n) for args, bound, n in sensitivity(lower)}
        self.assertEqual(grid[.03, .05, .01][1], 4)
        for args in ((.03, .01, .003), (.01, .05, .003), (.01, .01, .01)):
            self.assertEqual(grid[args][1], 5)

    def test_changed_input(self):
        lock = read("confirmation-lock.json")
        lock["files"]["research/v6/phase10/screen.py"] = "0"*64
        with self.assertRaisesRegex(ValueError, "input changed"):
            check_inputs(lock)

    def test_changed_count(self):
        data = read("confirmation-results.json")
        data["scenarios"]["nominal"]["conditional"]["island"]["successes"] -= 1
        with self.assertRaisesRegex(ValueError, "nominal/island"):
            verify(data)

    def test_changed_decision(self):
        data = read("confirmation-results.json")
        data["passed"] = False
        with self.assertRaisesRegex(ValueError, "overall decision"):
            verify(data)
