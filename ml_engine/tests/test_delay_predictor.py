"""Unit tests for Subtask 3.2: Timeline & Project Delay Predictor."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.detection.delay_predictor import DelayPredictor

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "processed_mplads_data.parquet"
EDGE_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"


class TestDelayPredictor(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.df = pd.read_parquet(DATA_PATH)
        cls.edge_df = pd.read_parquet(EDGE_PATH)
        cls.predictor = DelayPredictor().fit(cls.df)

    def test_validation_mae_within_target(self) -> None:
        # ML_SPECIFICATION.md target: MAE <= 18 days
        self.assertLessEqual(self.predictor.metrics_["mae"], 18.0)

    def test_stagnant_project_flagged(self) -> None:
        stag = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-STAG-001"].iloc[0].to_dict()
        res = self.predictor.predict_one(stag)
        self.assertTrue(res.is_stagnant)
        self.assertIn(res.risk_level, {"HIGH", "CRITICAL"})
        self.assertGreaterEqual(res.delay_probability, 0.78)
        self.assertTrue(len(res.top_contributing_factors) >= 1)

    def test_api_payload_compatibility(self) -> None:
        sample = {
            "category": "ROADS_BRIDGES",
            "estimated_cost": 5000000.0,
            "target_duration_days": 180,
            "avg_historical_delay_days": 42.0,
            "efficiency_rating": 2.9,
            "monsoon_overlap_months": 3,
        }
        res = self.predictor.predict_one(sample)
        self.assertGreater(res.predicted_delay_days, 20.0)
        self.assertIn(res.risk_level, {"LOW", "MEDIUM", "HIGH", "CRITICAL"})
        self.assertIn("factor", res.top_contributing_factors[0])
        self.assertIn("impact", res.top_contributing_factors[0])

    def test_dynamic_time_elapsed_ratio_stagnant_check(self) -> None:
        overdue_active = {
            "category": "PUBLIC_HEALTH",
            "estimated_cost": 4500000.0,
            "sanction_date": "2023-01-01",
            "target_completion_date": "2024-01-01",
            "status": "IN_PROGRESS",
            "physical_progress_pct": 10.0,
        }
        res = self.predictor.predict_one(overdue_active)
        self.assertGreater(res.time_elapsed_ratio, 0.70)
        self.assertTrue(res.is_stagnant)


if __name__ == "__main__":
    unittest.main()
