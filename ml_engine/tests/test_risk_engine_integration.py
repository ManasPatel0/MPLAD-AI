"""End-to-end integration tests for Member 4: Risk Engine, XAI, Remedial & Feedback Loop."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.risk_engine import (
    RiskEngineService,
    assess_project_risk,
    contains_accusatory_language,
    summarize_batch_assessments,
)

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "processed_mplads_data.parquet"
EDGE_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"


class TestRiskEngineIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.edge_df = pd.read_parquet(EDGE_PATH)
        cls.main_df = pd.read_parquet(DATA_PATH)

    def test_end_to_end_edge_cases_and_orm_payload(self) -> None:
        proj_uuid = str(uuid.uuid4())

        # 1. Duplicate proposal
        dup2 = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-DUP-002"].iloc[0].to_dict()
        dup_res = assess_project_risk(dup2, project_id=proj_uuid)
        self.assertIn(dup_res["risk_level"], {"HIGH", "CRITICAL"})
        self.assertTrue(dup_res["ai_risk_assessment_record"]["duplicate_detected"])
        self.assertEqual(dup_res["ai_risk_assessment_record"]["project_id"], proj_uuid)
        # Non-UUID reference code safely maps duplicate_ref_project_id to None while preserving code in factor_breakdown
        self.assertIsNone(dup_res["ai_risk_assessment_record"]["duplicate_ref_project_id"])
        self.assertEqual(
            dup_res["factor_breakdown"]["duplicate_ref_project_code"],
            "MPLADS-EDGE-DUP-001",
        )
        # Verify JSON serializability for PostgreSQL JSONB
        json.dumps(dup_res["ai_risk_assessment_record"])

        # 2. Cost inflation
        cost_edge = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-COST-001"].iloc[0].to_dict()
        cost_res = assess_project_risk(cost_edge)
        self.assertIn(cost_res["risk_level"], {"HIGH", "CRITICAL"})
        self.assertTrue(cost_res["ai_risk_assessment_record"]["cost_anomaly_flag"])
        self.assertGreater(cost_res["ai_risk_assessment_record"]["cost_variance_zscore"], 5.0)

        # 3. Stagnant progress
        stag_edge = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-STAG-001"].iloc[0].to_dict()
        stag_res = assess_project_risk(stag_edge)
        self.assertEqual(stag_res["risk_level"], "CRITICAL")
        self.assertGreaterEqual(stag_res["risk_score"], 81.0)
        self.assertFalse(contains_accusatory_language(stag_res["xai_explanation"]))
        self.assertIn("remedial_actions", stag_res["factor_breakdown"])

    def test_payment_anomaly_payload_integration(self) -> None:
        pay_proj = {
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
        res = assess_project_risk(pay_proj)
        self.assertIn(res["risk_level"], {"HIGH", "CRITICAL"})
        self.assertTrue(res["ai_risk_assessment_record"]["payment_anomaly_flag"])
        self.assertTrue(res["project_updates"]["is_anomaly"])
        self.assertGreaterEqual(res["project_updates"]["delay_risk_score"], 61.0)

    def test_batch_assessment_and_feedback_recalibration_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            service = RiskEngineService(
                feedback_path=tmp / "feedback.jsonl",
                calibration_path=tmp / "calibration.json",
            )

            sample_df = pd.concat(
                [self.main_df.head(40), self.edge_df],
                ignore_index=True,
            )
            results = service.assess_batch(sample_df)
            self.assertEqual(len(results), len(sample_df))
            summary = summarize_batch_assessments(results)
            self.assertEqual(summary["total_projects"], len(sample_df))
            self.assertGreaterEqual(summary["anomaly_count"], 4)

            for item in results:
                self.assertGreaterEqual(item["risk_score"], 0.0)
                self.assertLessEqual(item["risk_score"], 100.0)
                self.assertIn(item["risk_level"], {"LOW", "MEDIUM", "HIGH", "CRITICAL"})
                self.assertFalse(contains_accusatory_language(item["xai_explanation"]))

            # Submit feedback and verify recalibration updates service scorer
            for i in range(5):
                service.submit_feedback(
                    project_code=f"MPLADS-FEED-{i}",
                    outcome="Confirmed Anomaly",
                    primary_domain="cost",
                    risk_score_snapshot=74.0,
                    risk_level_snapshot="HIGH",
                )
            recal = service.recalibrate_and_retrain(retrain_models=False, min_samples_per_domain=5)
            self.assertEqual(recal["calibration"]["status"], "CALIBRATED")
            self.assertEqual(service.scorer.config.calibration_version, 2)


if __name__ == "__main__":
    unittest.main()
