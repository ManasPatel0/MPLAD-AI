"""Unit tests for Subtask 3.3: Duplicate Project Detection Engine (NLP + Geospatial)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.detection.duplicate_detector import DuplicateDetector, haversine_distance_meters

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "processed_mplads_data.parquet"
EDGE_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"


class TestDuplicateDetector(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.df = pd.read_parquet(DATA_PATH)
        cls.edge_df = pd.read_parquet(EDGE_PATH)
        cls.detector = DuplicateDetector().fit(cls.df)

    def test_haversine_distance_accuracy(self) -> None:
        d = haversine_distance_meters(25.317600, 82.973900, 25.318100, 82.974200)
        self.assertGreater(d, 40.0)
        self.assertLess(d, 100.0)

    def test_detects_edge_case_duplicate_proposal(self) -> None:
        dup2 = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-DUP-002"].iloc[0].to_dict()
        res = self.detector.detect_one(dup2)
        self.assertTrue(res.duplicate_found)
        self.assertEqual(res.alert_level, "CRITICAL_DUPLICATE_WARNING")
        self.assertGreaterEqual(res.highest_similarity, 0.70)
        self.assertIsNotNone(res.closest_distance_meters)
        self.assertLessEqual(res.closest_distance_meters, 300.0)
        matched_codes = {m["project_code"] for m in res.matches}
        self.assertIn("MPLADS-EDGE-DUP-001", matched_codes)
        self.assertNotIn("MPLADS-EDGE-DUP-002", matched_codes)

    def test_unrelated_or_distant_proposal_not_flagged(self) -> None:
        # Same coordinates as Rohania Varanasi, completely unrelated text
        unrelated = {
            "project_code": "MPLADS-TEST-UNREL-001",
            "title": "Pediatric ICU Medical Oxygen Plant",
            "description": "PSA oxygen generation and pediatric ventilator ICU ward",
            "category": "PUBLIC_HEALTH",
            "latitude": 25.317600,
            "longitude": 82.973900,
        }
        res = self.detector.detect_one(unrelated)
        self.assertFalse(res.duplicate_found)
        self.assertEqual(res.alert_level, "NONE")
        self.assertEqual(res.matches, [])

        # Similar text but far away (> 10 km away)
        distant = {
            "project_code": "MPLADS-TEST-DIST-001",
            "title": "Solar Street Light Installation in Rohania Block",
            "description": "Installation of 50 solar street lights in Rohania Block",
            "category": "COMMUNITY_INFRASTRUCTURE",
            "latitude": 25.450000,
            "longitude": 83.100000,
        }
        res_dist = self.detector.detect_one(distant)
        self.assertFalse(res_dist.duplicate_found)

    def test_nan_ids_invalid_radius_and_stopword_corpus(self) -> None:
        import numpy as np

        tiny_df = pd.DataFrame(
            [
                {
                    "id": np.nan,
                    "project_code": "STOP-1",
                    "title": "the and of",
                    "description": "in on at",
                    "latitude": 25.3176,
                    "longitude": 82.9739,
                }
            ]
        )
        tiny_detector = DuplicateDetector().fit(tiny_df)
        res_neg = tiny_detector.detect_one({"title": "test", "latitude": 25.3176, "longitude": 82.9739}, radius_meters=-10)
        self.assertFalse(res_neg.duplicate_found)

        res_bad_coord = self.detector.detect_one({"title": "Solar Street Light", "latitude": "invalid", "longitude": 82.97})
        self.assertFalse(res_bad_coord.duplicate_found)


if __name__ == "__main__":
    unittest.main()
