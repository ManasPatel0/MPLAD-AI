"""Unit tests for Subtask 2.4: Geospatial, Demographic & Seasonal Normalization."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.preprocessing.normalization import GeoDemographicNormalizer


class TestGeoDemographicNormalizer(unittest.TestCase):
    def test_geo_quota_and_monsoon_normalization(self) -> None:
        normalizer = GeoDemographicNormalizer()
        df = pd.DataFrame(
            [
                {
                    "project_code": "P-1",
                    "district_name": "Varanasi",
                    "category": "ROADS_BRIDGES",
                    "priority_quota": "SC_MANDATE",
                    "latitude": 25.3176,
                    "longitude": 82.9739,
                    "recommendation_date": "2024-05-15",
                    "sanction_date": "2024-06-10",  # Starts in monsoon
                    "target_completion_date": "2024-10-15",  # Overlaps Jun, Jul, Aug, Sep = 4 months
                },
                {
                    "project_code": "P-2",
                    "district_name": "Varanasi",
                    "category": "EDUCATION",
                    "priority_quota": "GENERAL",
                    "latitude": 51.5074,  # London (outside India)
                    "longitude": -0.1278,
                    "recommendation_date": "2024-01-01",
                    "sanction_date": "2024-01-15",
                    "target_completion_date": "2024-04-30",  # 0 monsoon months
                },
            ]
        )

        out = normalizer.transform(df)
        self.assertTrue(bool(out.loc[0, "geo_within_india"]))
        self.assertTrue(bool(out.loc[0, "geo_within_district"]))
        self.assertFalse(bool(out.loc[1, "geo_within_india"]))
        self.assertEqual(int(out.loc[0, "is_sc_mandate"]), 1)
        self.assertEqual(int(out.loc[0, "is_priority_quota"]), 1)
        self.assertEqual(int(out.loc[1, "is_priority_quota"]), 0)
        self.assertEqual(int(out.loc[0, "monsoon_overlap_months"]), 4)
        self.assertEqual(int(out.loc[0, "starts_in_monsoon"]), 1)
        self.assertEqual(int(out.loc[1, "monsoon_overlap_months"]), 0)
        self.assertEqual(int(out.loc[0, "category_encoded"]), 4)

    def test_mixed_iso_and_indian_dates_in_monsoon_calc(self) -> None:
        normalizer = GeoDemographicNormalizer()
        df = pd.DataFrame(
            [
                {
                    "project_code": "P-MIX-NORM",
                    "district_name": "Varanasi",
                    "category": "ROADS_BRIDGES",
                    "latitude": 25.3176,
                    "longitude": 82.9739,
                    "recommendation_date": "01/05/2024",  # DD/MM/YYYY
                    "sanction_date": "10/06/2024",        # DD/MM/YYYY (June = monsoon)
                    "target_completion_date": "2024-09-15",  # ISO (Jun, Jul, Aug, Sep = 4)
                }
            ]
        )
        out = normalizer.transform(df)
        self.assertEqual(int(out.loc[0, "starts_in_monsoon"]), 1)
        self.assertEqual(int(out.loc[0, "monsoon_overlap_months"]), 4)


if __name__ == "__main__":
    unittest.main()
