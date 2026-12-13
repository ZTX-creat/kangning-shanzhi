"""Institution safety audit and published report consistency."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

from backend.audit import institution_audit

ROOT = Path(__file__).resolve().parents[1]


class InstitutionAuditTests(unittest.TestCase):
    def test_audit_never_bypasses_hard_constraints(self):
        audit = institution_audit()
        self.assertEqual(audit["violations"], 0)
        self.assertGreater(audit["recommendations_checked"], 0)
        self.assertGreater(audit["safe_candidates"], 0)
        self.assertEqual(audit["covered_residents"], audit["oral_residents"])
        self.assertTrue(audit["checks"])
        self.assertTrue(all(check["status"] == "pass" for check in audit["checks"]))
        self.assertEqual(audit["violation_samples"], [])

    def test_published_report_contains_safety_and_model_protocol(self):
        report = json.loads((ROOT / "backend" / "experiment_report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["dataset"], "Food.com")
        names = {model["name"] for model in report["warm"]["models"]}
        self.assertTrue({"ALS", "BPR", "NCF"}.issubset(names))
        self.assertIn("safety", report)
        self.assertEqual(report["safety"]["violations"], 0)
        for model in report["warm"]["models"]:
            expected = model["hits"] / (report["k"] * report["warm"]["users"])
            self.assertAlmostEqual(model["precision"], expected, places=12)
            self.assertGreaterEqual(model["recall"], 0)
            self.assertLessEqual(model["recall"], 1)
        self.assertGreater(report["total_runtime_seconds"], 0)


if __name__ == "__main__":
    unittest.main()
