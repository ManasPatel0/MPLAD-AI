"""End-to-end tests for Subtask 3.5: Model Serialization & Detection Inference Service."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.detection.inference import DetectionService
from ml_engine.detection.train import train_and_save_models

EDGE_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"


class TestDetectionInferenceService(unittest.TestCase):
    def test_train_serialize_and_infer_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_models = Path(tmpdir)
            metrics = train_and_save_models(models_dir=tmp_models)

            self.assertTrue((tmp_models / "cost_model.joblib").exists())
            self.assertTrue((tmp_models / "delay_model.joblib").exists())
            self.assertTrue((tmp_models / "duplicate_index.joblib").exists())
            self.assertTrue((tmp_models / "training_metrics.json").exists())
            self.assertLessEqual(metrics["delay_predictor"]["mae"], 18.0)

            service = DetectionService(models_dir=tmp_models, auto_train_if_missing=False)
            edge_df = pd.read_parquet(EDGE_PATH)

            # 1. Duplicate proposal edge case
            dup2 = edge_df[edge_df["project_code"] == "MPLADS-EDGE-DUP-002"].iloc[0].to_dict()
            dup_bundle = service.analyze_project(dup2)
            self.assertTrue(dup_bundle["summary_flags"]["duplicate_detected"])
            self.assertTrue(dup_bundle["ai_precheck"]["duplicate_flag"])

            # 2. Cost inflation edge case
            cost_edge = edge_df[edge_df["project_code"] == "MPLADS-EDGE-COST-001"].iloc[0].to_dict()
            cost_bundle = service.analyze_project(cost_edge)
            self.assertTrue(cost_bundle["summary_flags"]["cost_anomaly_flag"])
            self.assertTrue(cost_bundle["ai_precheck"]["cost_anomaly_flag"])

            # 3. Stagnant progress edge case (triggers both stagnation & cost divergence)
            stag_edge = edge_df[edge_df["project_code"] == "MPLADS-EDGE-STAG-001"].iloc[0].to_dict()
            stag_bundle = service.analyze_project(stag_edge)
            self.assertTrue(stag_bundle["summary_flags"]["is_stagnant"])
            self.assertTrue(stag_bundle["summary_flags"]["cost_anomaly_flag"])
            self.assertTrue(stag_bundle["summary_flags"]["any_anomaly_detected"])

            # 4. Payment anomaly check via analyze_project
            pay_bundle = service.analyze_project(
                {
                    "project_code": "MPLADS-SYN-PAY-999",
                    "title": "Community Hall Renovation",
                    "description": "Renovation of ward community hall",
                    "category": "COMMUNITY_INFRASTRUCTURE",
                    "estimated_cost": 2200000.0,
                    "sanctioned_cost": 2200000.0,
                    "actual_expenditure": 2200000.0,
                    "physical_progress_pct": 25.0,
                    "latitude": 28.6100,
                    "longitude": 77.2100,
                }
            )
            self.assertTrue(pay_bundle["summary_flags"]["payment_anomaly_flag"])


if __name__ == "__main__":
    unittest.main()
