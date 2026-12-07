"""Unit tests for Subtask 4.3: Explainable AI (XAI) Diagnostic Module."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.detection.inference import get_detection_service
from ml_engine.risk_engine.explainer import (
    RiskExplainer,
    contains_accusatory_language,
    sanitize_advisory_text,
)
from ml_engine.risk_engine.scoring import HybridRiskScorer

EDGE_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"


class TestXAIExplainer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.detection = get_detection_service()
        cls.scorer = HybridRiskScorer()
        cls.explainer = RiskExplainer()
        cls.edge_df = pd.read_parquet(EDGE_PATH)

    def test_stagnant_project_explanation_cites_metrics_and_weights_sum_to_100(self) -> None:
        stag = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-STAG-001"].iloc[0].to_dict()
        bundle = self.detection.analyze_project(stag)
        score_res = self.scorer.score(stag, bundle)
        xai = self.explainer.explain(stag, bundle, score_res)

        self.assertIn("85.0%", xai.xai_explanation)
        self.assertIn("10.0%", xai.xai_explanation)
        self.assertFalse(contains_accusatory_language(xai.anomaly_summary))
        self.assertFalse(contains_accusatory_language(xai.xai_explanation))

        dims = xai.factor_breakdown["dimensions"]
        total_pct = sum(d["relative_weight_pct"] for d in dims)
        self.assertAlmostEqual(total_pct, 100.0, places=1)

        local_feats = xai.factor_breakdown["local_features"]
        self.assertGreaterEqual(len(local_feats), 2)
        self.assertAlmostEqual(sum(f["contribution_pct"] for f in local_feats), 100.0, places=1)

    def test_duplicate_explanation_names_matched_project_and_distance(self) -> None:
        dup2 = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-DUP-002"].iloc[0].to_dict()
        bundle = self.detection.analyze_project(dup2)
        score_res = self.scorer.score(dup2, bundle)
        xai = self.explainer.explain(dup2, bundle, score_res)

        self.assertIn("MPLADS-EDGE-DUP-001", xai.xai_explanation)
        self.assertIn("meters", xai.xai_explanation.lower())
        self.assertEqual(xai.factor_breakdown["duplicate_ref_project_code"], "MPLADS-EDGE-DUP-001")
        self.assertFalse(contains_accusatory_language(xai.xai_explanation))

    def test_design_principle_7_sanitizer_blocks_accusatory_terms(self) -> None:
        sample = "This project shows fraud and corrupt embezzlement by contractor."
        self.assertTrue(contains_accusatory_language(sample))
        sanitized = sanitize_advisory_text(sample)
        self.assertFalse(contains_accusatory_language(sanitized))
        self.assertIn("risk indicator", sanitized)

    def test_medium_risk_and_empty_matches_duplicate_still_generate_evidence(self) -> None:
        med_proj = {
            "project_code": "MPLADS-MED-01",
            "status": "IN_PROGRESS",
            "agency_code": "AG-1",
            "estimated_cost": 3000000.0,
            "sanctioned_cost": 3000000.0,
            "actual_expenditure": 1000000.0,
            "physical_progress_pct": 30.0,
        }
        med_bundle = {
            "cost_anomaly": {"cost_anomaly_flag": False, "cost_anomaly_score": 0.45, "sor_deviation_pct": 30.0},
            "delay_prediction": {"predicted_delay_days": 18.0, "delay_probability": 0.48, "risk_level": "MEDIUM", "is_stagnant": False},
            "duplicate_detection": {"duplicate_found": False, "alert_level": "NONE", "highest_similarity": 0.0, "matches": []},
            "payment_anomaly": {"payment_anomaly_flag": False, "payment_anomaly_score": 0.35, "triggered_rules": []},
        }
        score_res = self.scorer.score(med_proj, med_bundle)
        self.assertEqual(score_res.risk_level, "MEDIUM")
        xai = self.explainer.explain(med_proj, med_bundle, score_res)
        self.assertGreaterEqual(len(xai.evidence_items), 1)
        self.assertNotIn("No material cost", xai.xai_explanation)

        dup_bundle = {
            "cost_anomaly": {},
            "delay_prediction": {},
            "duplicate_detection": {
                "duplicate_found": True,
                "alert_level": "MODERATE_OVERLAP_ALERT",
                "highest_similarity": 0.72,
                "closest_distance_meters": 280.0,
                "matches": [],
            },
            "payment_anomaly": {},
        }
        dup_score = self.scorer.score(med_proj, dup_bundle)
        dup_xai = self.explainer.explain(med_proj, dup_bundle, dup_score)
        self.assertTrue(any(ev["domain"] == "duplicate" for ev in dup_xai.evidence_items))


if __name__ == "__main__":
    unittest.main()
