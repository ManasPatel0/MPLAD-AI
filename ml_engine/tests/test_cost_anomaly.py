"""Unit tests for Subtask 3.1: Cost Anomaly & SOR Variance Detector."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.detection.cost_anomaly import CostAnomalyDetector

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "processed_mplads_data.parquet"
EDGE_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"


class TestCostAnomalyDetector(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.df = pd.read_parquet(DATA_PATH)
        cls.edge_df = pd.read_parquet(EDGE_PATH)
        cls.normal_df = cls.df[cls.df["edge_case_type"] == "NONE"].copy()
        cls.detector = CostAnomalyDetector().fit(cls.normal_df)

    def test_detects_sor_cost_inflation_edge_case(self) -> None:
        cost_edge = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-COST-001"].iloc[0].to_dict()
        res = self.detector.predict_one(cost_edge)
        self.assertTrue(res.cost_anomaly_flag)
        self.assertTrue(res.is_sor_inflated)
        self.assertGreater(res.sor_deviation_pct, 150.0)
        self.assertGreater(res.cost_variance_zscore, 5.0)
        self.assertGreater(res.cost_anomaly_score, 0.5)

    def test_detects_expenditure_progress_divergence(self) -> None:
        stag_edge = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-STAG-001"].iloc[0].to_dict()
        res = self.detector.predict_one(stag_edge)
        self.assertTrue(res.cost_anomaly_flag)
        self.assertTrue(res.has_progress_divergence)
        self.assertGreater(res.expenditure_to_progress_ratio, 5.0)

    def test_normal_completed_project_passes(self) -> None:
        completed_normal = self.normal_df[self.normal_df["status"] == "COMPLETED"].iloc[0].to_dict()
        res = self.detector.predict_one(completed_normal)
        self.assertFalse(res.cost_anomaly_flag)
        self.assertFalse(res.is_sor_inflated)
        self.assertFalse(res.has_progress_divergence)
        self.assertLess(res.cost_anomaly_score, 0.4)

    def test_completed_omitted_progress_and_decimal_inputs(self) -> None:
        from decimal import Decimal

        payload = {
            "project_code": "MPLADS-DEC-COMP-01",
            "category": "DRINKING_WATER",
            "estimated_cost": Decimal("2500000.00"),
            "sanctioned_cost": Decimal("2500000.00"),
            "actual_expenditure": Decimal("2500000.00"),
            "status": "COMPLETED",
        }
        res = self.detector.predict_one(payload)
        self.assertFalse(res.cost_anomaly_flag)
        self.assertFalse(res.has_progress_divergence)


if __name__ == "__main__":
    unittest.main()
