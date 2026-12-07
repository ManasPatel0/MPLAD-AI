"""Unit tests for Subtask 2.1: Automated Data Cleaning & Imputation Pipeline."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.preprocessing.cleaning import (
    MPLADSDataCleaner,
    normalize_currency_to_inr,
    sanitize_code,
)


class TestDataCleaningPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.cleaner = MPLADSDataCleaner()

    def test_currency_normalization(self) -> None:
        self.assertEqual(normalize_currency_to_inr("₹ 45.5 Lakh"), 4550000.0)
        self.assertEqual(normalize_currency_to_inr("1.2 Cr"), 12000000.0)
        self.assertEqual(normalize_currency_to_inr("25,00,000"), 2500000.0)
        self.assertIsNone(normalize_currency_to_inr("-5000"))
        self.assertIsNone(normalize_currency_to_inr("N/A"))

    def test_code_sanitization(self) -> None:
        code, fixed = sanitize_code("  mplads 2024/up@01 ")
        self.assertEqual(code, "MPLADS-2024/UP-01")
        self.assertTrue(fixed)

        gen_code, gen_fixed = sanitize_code(None, prefix="MPLADS-GEN", fallback_idx=7)
        self.assertEqual(gen_code, "MPLADS-GEN-00007")
        self.assertTrue(gen_fixed)

    def test_full_cleaning_and_imputation(self) -> None:
        raw_df = pd.DataFrame(
            [
                {
                    "project_code": "MPLADS-2024-001",
                    "title": "Solar RO Plant",
                    "category": "drinking water",
                    "priority_quota": "sc mandate",
                    "status": "in progress",
                    "district_name": "Varanasi",
                    "estimated_cost": "45 Lakh",
                    "sanctioned_cost": None,
                    "actual_expenditure": "20,00,000",
                    "latitude": 25.3176,
                    "longitude": 82.9739,
                    "recommendation_date": "15/01/2024",
                    "target_completion_date": "2024-11-30",
                },
                {
                    "project_code": None,
                    "title": "Road Repair",
                    "category": "UNKNOWN_CAT",
                    "priority_quota": "GENERAL",
                    "status": "PROPOSED",
                    "district_name": "Varanasi",
                    "estimated_cost": -100,
                    "sanctioned_cost": "0",
                    "actual_expenditure": None,
                    "latitude": None,
                    "longitude": 999.0,  # out of bounds
                    "recommendation_date": None,
                    "target_completion_date": "2020-01-01",  # earlier than rec
                },
            ]
        )

        cleaned, report = self.cleaner.clean(raw_df)
        self.assertEqual(len(cleaned), 2)
        self.assertEqual(report.invalid_codes_fixed, 1)
        self.assertGreaterEqual(report.coordinates_imputed, 1)
        self.assertGreaterEqual(report.budgets_repaired, 2)
        self.assertEqual(cleaned.loc[0, "estimated_cost"], 4500000.0)
        self.assertEqual(cleaned.loc[0, "category"], "DRINKING_WATER")
        self.assertEqual(cleaned.loc[1, "category"], "COMMUNITY_INFRASTRUCTURE")
        # Row 1 should inherit Varanasi centroid from Row 0
        self.assertAlmostEqual(float(cleaned.loc[1, "latitude"]), 25.3176, places=4)
        self.assertGreater(
            cleaned.loc[1, "target_completion_date"],
            cleaned.loc[1, "recommendation_date"],
        )
        # Verify ISO YYYY-MM-DD is not swapped by dayfirst=True (e.g. 2024-08-01 stays Aug 1, not Jan 8)
        iso_test = pd.DataFrame(
            [{"project_code": "ISO-1", "recommendation_date": "2024-08-01", "target_completion_date": "15/12/2024"}]
        )
        iso_cleaned, _ = self.cleaner.clean(iso_test)
        self.assertEqual(iso_cleaned.loc[0, "recommendation_date"].month, 8)
        self.assertEqual(iso_cleaned.loc[0, "recommendation_date"].day, 1)
        self.assertEqual(iso_cleaned.loc[0, "target_completion_date"].month, 12)
        self.assertEqual(iso_cleaned.loc[0, "target_completion_date"].day, 15)


if __name__ == "__main__":
    unittest.main()
