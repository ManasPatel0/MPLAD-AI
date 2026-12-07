"""Unit tests for Subtask 2.3: Domain-Specific Feature Engineering."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.preprocessing.features import FeatureEngineer


class TestFeatureEngineering(unittest.TestCase):
    def test_domain_features(self) -> None:
        ref_date = pd.Timestamp("2024-07-01")
        fe = FeatureEngineer(reference_date=ref_date)

        df = pd.DataFrame(
            [
                {
                    "project_code": "P-1",
                    "district_name": "Varanasi",
                    "agency_code": "AG-A",
                    "estimated_cost": 1000000.0,
                    "sanctioned_cost": 1000000.0,
                    "actual_expenditure": 800000.0,
                    "physical_progress_pct": 20.0,
                    "recommendation_date": "2024-01-01",
                    "sanction_date": "2024-01-31",
                    "target_completion_date": "2024-07-29",  # 180 days from sanction
                    "actual_completion_date": None,
                },
                {
                    "project_code": "P-2",
                    "district_name": "Varanasi",
                    "agency_code": "AG-A",
                    "estimated_cost": 2000000.0,
                    "sanctioned_cost": 2000000.0,
                    "actual_expenditure": 2000000.0,
                    "physical_progress_pct": 100.0,
                    "recommendation_date": "2023-06-01",
                    "sanction_date": "2023-07-01",
                    "target_completion_date": "2024-01-01",
                    "actual_completion_date": "2024-02-01",  # 31 days delay
                },
            ]
        )

        out = fe.transform(df)
        # P-1: 80% spent / 20% progress = 4.0 ratio
        self.assertAlmostEqual(float(out.loc[0, "expenditure_to_progress_ratio"]), 4.0, places=2)
        # Both projects in Varanasi assigned to AG-A -> concentration = 1.0
        self.assertAlmostEqual(float(out.loc[0, "contractor_concentration_index"]), 1.0, places=2)
        self.assertEqual(int(out.loc[0, "sanction_latency_days"]), 30)
        self.assertGreater(float(out.loc[0, "time_elapsed_ratio"]), 0.8)
        self.assertGreater(float(out.loc[0, "expenditure_velocity"]), 0.0)
        self.assertEqual(float(out.loc[1, "delay_days"]), 31.0)

    def test_mixed_iso_and_indian_dates(self) -> None:
        fe = FeatureEngineer(reference_date=pd.Timestamp("2024-07-01"))
        df = pd.DataFrame(
            [
                {
                    "project_code": "P-MIX-1",
                    "estimated_cost": 1000000.0,
                    "sanctioned_cost": 1000000.0,
                    "actual_expenditure": 200000.0,
                    "physical_progress_pct": 20.0,
                    "recommendation_date": "15/02/2024",  # DD/MM/YYYY
                    "sanction_date": "2024-03-01",        # ISO YYYY-MM-DD (15 days later)
                    "target_completion_date": "01/09/2024",
                }
            ]
        )
        out = fe.transform(df)
        self.assertEqual(int(out.loc[0, "sanction_latency_days"]), 15)
        self.assertEqual(int(out.loc[0, "target_duration_days"]), 184)


if __name__ == "__main__":
    unittest.main()
