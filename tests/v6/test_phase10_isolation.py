"""Check the proposed isolation envelope without replaying Phase 10."""
import json
import unittest

from scipy.stats import beta

from benchmarks.__main__ import compare
from research.v6.phase10.audit.polytope import OUTAGES
from research.v6.phase10.dependence.model import MODES, T
from research.v6.phase10.isolation.check import (
    RESULTS, TAIL, failure_range, lower_service, max_failures, minimum,
    quality_check, report, required_floor, resources, schedule)
from research.v6.phase10.verify_evidence import read


class IsolationReview(unittest.TestCase):
    def test_failure_envelope(self):
        limits = failure_range(T)
        self.assertAlmostEqual(limits["minimum"], .023)
        self.assertAlmostEqual(limits["independent"], .045471)
        self.assertAlmostEqual(limits["maximum"], .046)
        self.assertEqual(failure_range(.4)["maximum"], 1.)
        for t in (-.1, 1.1):
            with self.assertRaises(ValueError):
                failure_range(t)

    def test_arbitrary_start_dependence(self):
        x = dict(two=.98, mixed=.96, one=.7, island=.95)
        for t in (.3, .5, .75, .977, 1.):
            up = lower_service(x, t)
            # Enumerate endpoints of the feasible probability of two starts.
            for joint in (max(0., 2*t-1), t*t, t):
                one_or_more = 2*t-joint
                self.assertGreaterEqual(joint*x["island"]+1e-14, up[2])
                self.assertGreaterEqual(one_or_more*x["mixed"]+(1-one_or_more)*x["one"]+1e-14,
                                        up[1])
        with self.assertRaises(ValueError):
            lower_service(dict(x, one=1.), T)

    def test_matches_original_pair_lp(self):
        prior = json.loads((RESULTS.parent.parent/"dependence/results.json").read_text())
        data = read("confirmation-results.json")["scenarios"]
        for name, p in OUTAGES.items():
            for field in ("rate", "lower", "upper"):
                x = {m: data[name]["conditional"][m][field] for m in MODES}
                self.assertAlmostEqual(minimum(p, x, T),
                                       prior[name]["phase10_counts"]["pair"][field], delta=1e-11)
                same = [{k: {"lower": v} for k, v in x.items()}]*2
                self.assertAlmostEqual(quality_check(p, same), minimum(p, x, T), delta=1e-10)

    def test_expensive_boundary(self):
        x = read("confirmation-results.json")["scenarios"]["expensive"]["conditional"]
        rates = {m: x[m]["lower"] for m in MODES}
        cutoff = required_floor(.4, rates)
        self.assertAlmostEqual(cutoff, (1+(.95/rates["two"]-.98)/.019702)/2)
        self.assertLess(minimum(.4, rates, cutoff-.000001), .95)
        self.assertGreaterEqual(minimum(.4, rates, cutoff), .95)
        self.assertIsNone(required_floor(.4, dict.fromkeys(MODES, .92)))

    def test_resource_accounting(self):
        ledger = resources()
        self.assertEqual(ledger["total_isolation_g"], 50.)
        self.assertTrue(ledger["parallel"]["time_ok"])
        self.assertEqual(ledger["parallel"]["startup_peak_kw"], 20)
        self.assertEqual(ledger["sequential"]["startup_peak_kw"], 10)
        self.assertFalse(ledger["sequential"]["time_ok"])
        self.assertEqual(ledger["full_retry"]["max_path_kwh"], 320.)
        self.assertFalse(ledger["full_retry"]["pack_ok"])
        self.assertFalse(schedule(failed_start_hours=.001)["time_ok"])
        self.assertTrue(schedule(failed_start_hours=4)["pack_ok"])
        for invalid in (-1, float("nan")):
            with self.assertRaises(ValueError):
                schedule(invalid)

    def test_count_thresholds_by_beta_inversion(self):
        self.assertIsNone(max_failures(298))
        for n in (299, 2000, 4000, 10000):
            k = max_failures(n)
            self.assertGreaterEqual(beta.ppf(TAIL, n-k, k+1), T)
            self.assertLess(beta.ppf(TAIL, n-k-1, k+2), T)

    def test_proposed_plan(self):
        plan = report()["prospective_only"]
        self.assertEqual(plan["total_paired_trials"], 52000)
        self.assertEqual(plan["max_failures_per_path_state"], 63)
        self.assertGreater(plan["joint_pass_floor_if_t_099"], .993)

    def test_saved_results(self):
        compare(report(), json.loads(RESULTS.read_text()))
