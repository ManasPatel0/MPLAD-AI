"""Unit tests for Subtask 2.2: Multi-Source Data Merging & Reconciliation."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.preprocessing.reconciliation import MultiSourceReconciler


class TestMultiSourceReconciliation(unittest.TestCase):
    def setUp(self) -> None:
        self.reconciler = MultiSourceReconciler()

    def test_merge_and_over_disbursement_detection(self) -> None:
        projects = pd.DataFrame(
            [
                {"project_code": "P-001", "agency_code": "AG-1", "sanctioned_cost": 1000000.0, "status": "IN_PROGRESS"},
                {"project_code": "P-002", "agency_code": "AG-2", "sanctioned_cost": 500000.0, "status": "IN_PROGRESS"},
            ]
        )
        milestones = pd.DataFrame(
            [
                {"project_code": "P-001", "achieved_percentage": 25.0, "status": "COMPLETED"},
                {"project_code": "P-001", "achieved_percentage": 50.0, "status": "IN_PROGRESS"},
                {"project_code": "P-002", "achieved_percentage": 10.0, "status": "IN_PROGRESS"},
            ]
        )
        agencies = pd.DataFrame(
            [
                {"agency_code": "AG-1", "agency_name": "PWD Varanasi", "efficiency_rating": 4.2, "avg_historical_delay_days": 12.0},
                {"agency_code": "AG-2", "agency_name": "Rural Dev", "efficiency_rating": 2.8, "avg_historical_delay_days": 45.0},
            ]
        )
        payments = pd.DataFrame(
            [
                {"project_code": "P-001", "amount": 600000.0, "payment_date": "2024-03-01"},
                {"project_code": "P-001", "amount": 600000.0, "payment_date": "2024-04-01"},  # Total 1.2M > 1.0M sanctioned
                {"project_code": "P-002", "amount": 250000.0, "payment_date": "2024-03-15"},
            ]
        )

        merged, report = self.reconciler.merge_and_reconcile(
            projects, milestones_df=milestones, agencies_df=agencies, payments_df=payments
        )

        self.assertEqual(report.total_projects, 2)
        self.assertEqual(report.matched_milestones, 2)
        self.assertEqual(report.matched_agencies, 2)
        self.assertEqual(report.matched_payments, 2)
        self.assertEqual(report.over_disbursed_count, 1)
        self.assertTrue(bool(merged.loc[merged["project_code"] == "P-001", "is_over_disbursed"].iloc[0]))
        self.assertFalse(bool(merged.loc[merged["project_code"] == "P-002", "is_over_disbursed"].iloc[0]))
        self.assertEqual(float(merged.loc[merged["project_code"] == "P-001", "physical_progress_pct"].iloc[0]), 50.0)


if __name__ == "__main__":
    unittest.main()
