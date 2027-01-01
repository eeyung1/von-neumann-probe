"""Archive-only regression checks for the simulation review."""
import json
import unittest

from research.v6.phase17.audit import HERE, audit, verify


class Evidence(unittest.TestCase):
    def test_all_endpoints(self):
        rows = audit()
        self.assertEqual({x["primary"]["status"] for x in rows.values()}, {"pass"})
        self.assertEqual({x["stress"]["status"] for x in rows.values()}, {"pass"})
        self.assertEqual(min(rows, key=lambda s: rows[s]["primary"]["lower"]), "degraded")
        self.assertEqual(len({tuple(sorted(x["shocks"].items())) for x in rows.values()}), 1)
        for x in rows.values():
            self.assertGreaterEqual(x["concentrated_lower"], .95)

    def test_corruption_rejected(self):
        for name, field in (("counts", "two"), ("primary", "upper"),
                            ("stress", "lower"), ("shocks", "multiple")):
            data = json.loads((HERE/"results.json").read_text())
            data["results"]["nominal"][name][field] += 1
            with self.assertRaises(ValueError):
                verify(data)
