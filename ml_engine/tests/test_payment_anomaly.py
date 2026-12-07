"""Unit tests for Subtask 3.4: Payment Anomaly & Tranche Pattern Detector."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.detection.payment_anomaly import PaymentAnomalyDetector


class TestPaymentAnomalyDetector(unittest.TestCase):
    def setUp(self) -> None:
        self.detector = PaymentAnomalyDetector()

    def test_detects_march_rush_spending(self) -> None:
        project = {
            "project_code": "MPLADS-PAY-001",
            "sanctioned_cost": 4000000.0,
            "actual_expenditure": 3000000.0,
            "physical_progress_pct": 65.0,
        }
        payments = [
            {"payment_date": "2024-11-10", "amount": 500000.0, "vendor_verified": True},
            {"payment_date": "2025-03-27", "amount": 2500000.0, "vendor_verified": True},
        ]
        res = self.detector.detect_one(project, payments=payments)
        self.assertTrue(res.payment_anomaly_flag)
        self.assertTrue(res.march_rush_flag)
        self.assertIn("MARCH_RUSH_SPENDING", res.triggered_rules)

    def test_detects_milestone_skipping_payment(self) -> None:
        project = {
            "project_code": "MPLADS-PAY-002",
            "sanctioned_cost": 5000000.0,
            "actual_expenditure": 5000000.0,  # 100% disbursed
            "physical_progress_pct": 30.0,    # < 50% progress
        }
        res = self.detector.detect_one(project)
        self.assertTrue(res.payment_anomaly_flag)
        self.assertTrue(res.milestone_skipping_flag)
        self.assertIn("MILESTONE_SKIPPING_PAYMENT", res.triggered_rules)

    def test_detects_unverified_vendor_burst(self) -> None:
        project = {
            "project_code": "MPLADS-PAY-003",
            "sanctioned_cost": 3000000.0,
            "actual_expenditure": 1500000.0,
            "physical_progress_pct": 50.0,
            "vendor_verified": False,
        }
        payments = [
            {"payment_date": "2024-08-01", "amount": 350000.0, "vendor_verified": False},
            {"payment_date": "2024-08-05", "amount": 400000.0, "vendor_verified": False},
            {"payment_date": "2024-08-12", "amount": 350000.0, "vendor_verified": False},
            {"payment_date": "2024-08-20", "amount": 400000.0, "vendor_verified": False},
        ]
        res = self.detector.detect_one(project, payments=payments)
        self.assertTrue(res.payment_anomaly_flag)
        self.assertTrue(res.unverified_vendor_burst_flag)
        self.assertIn("UNVERIFIED_VENDOR_BURST", res.triggered_rules)

    def test_clean_payment_pattern_passes(self) -> None:
        project = {
            "project_code": "MPLADS-PAY-004",
            "sanctioned_cost": 4000000.0,
            "actual_expenditure": 2000000.0,
            "physical_progress_pct": 55.0,
            "efficiency_rating": 4.2,
            "vendor_verified": True,
        }
        payments = [
            {"payment_date": "2024-06-10", "amount": 1000000.0, "vendor_verified": True},
            {"payment_date": "2024-09-15", "amount": 1000000.0, "vendor_verified": True},
        ]
        res = self.detector.detect_one(project, payments=payments)
        self.assertFalse(res.payment_anomaly_flag)
        self.assertEqual(res.payment_anomaly_score, 0.0)
        self.assertEqual(res.triggered_rules, [])

    def test_indian_date_format_and_completed_default_progress(self) -> None:
        completed = {
            "project_code": "MPLADS-PAY-005",
            "sanctioned_cost": 4000000.0,
            "actual_expenditure": 4000000.0,
            "status": "COMPLETED",
            "vendor_verified": True,
        }
        res_comp = self.detector.detect_one(completed)
        self.assertFalse(res_comp.milestone_skipping_flag)
        self.assertFalse(res_comp.payment_anomaly_flag)

        march_ddmmyyyy = {
            "project_code": "MPLADS-PAY-006",
            "sanctioned_cost": 4000000.0,
            "physical_progress_pct": 60.0,
            "vendor_verified": True,
        }
        payments = [
            {"payment_date": "10/11/2024", "amount": 500000.0, "vendor_verified": True},
            {"payment_date": "27/03/2025", "amount": 3000000.0, "vendor_verified": True},
        ]
        res_march = self.detector.detect_one(march_ddmmyyyy, payments=payments)
        self.assertTrue(res_march.march_rush_flag)

    def test_string_false_vendor_verified_and_explicit_zero_sanction(self) -> None:
        proj = {
            "project_code": "MPLADS-PAY-STR-01",
            "sanctioned_cost": 3000000.0,
            "actual_expenditure": 1600000.0,
            "physical_progress_pct": 50.0,
        }
        payments = [
            {"payment_date": "2024-08-01", "amount": 400000.0, "vendor_verified": "false"},
            {"payment_date": "2024-08-05", "amount": 400000.0, "vendor_verified": "false"},
            {"payment_date": "2024-08-10", "amount": 400000.0, "vendor_verified": "false"},
            {"payment_date": "2024-08-15", "amount": 400000.0, "vendor_verified": "false"},
        ]
        res_str = self.detector.detect_one(proj, payments=payments)
        self.assertTrue(res_str.unverified_vendor_burst_flag)
        self.assertIn("UNVERIFIED_VENDOR_BURST", res_str.triggered_rules)

        zero_sanc = {
            "project_code": "MPLADS-PAY-ZERO-01",
            "estimated_cost": 1500000.0,
            "sanctioned_cost": 0.0,
            "actual_expenditure": 500000.0,
            "physical_progress_pct": 10.0,
        }
        res_zero = self.detector.detect_one(zero_sanc)
        self.assertTrue(res_zero.over_disbursed_flag)
        self.assertIn("OVER_DISBURSEMENT", res_zero.triggered_rules)


if __name__ == "__main__":
    unittest.main()
