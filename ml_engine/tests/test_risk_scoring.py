"""Unit tests for Subtasks 4.1 & 4.2: Hybrid Risk Scoring Engine & 4-Tier Stratification."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.detection.inference import get_detection_service
from ml_engine.risk_engine.scoring import (
    HybridRiskScorer,
    RiskWeightsConfig,
    classify_risk_tier,
)

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "processed_mplads_data.parquet"
EDGE_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"


class TestHybridRiskScoringAndTiers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.detection = get_detection_service()
        cls.scorer = HybridRiskScorer()
        cls.edge_df = pd.read_parquet(EDGE_PATH)
        cls.normal_df = pd.read_parquet(DATA_PATH)
        cls.normal_df = cls.normal_df[cls.normal_df["edge_case_type"] == "NONE"]

    def test_four_tier_stratification_boundaries(self) -> None:
        self.assertEqual(classify_risk_tier(0.0).level, "LOW")
        self.assertEqual(classify_risk_tier(30.0).level, "LOW")
        self.assertEqual(classify_risk_tier(30.0).color, "green")

        self.assertEqual(classify_risk_tier(30.01).level, "MEDIUM")
        self.assertEqual(classify_risk_tier(60.0).level, "MEDIUM")
        self.assertEqual(classify_risk_tier(60.0).color, "yellow")

        self.assertEqual(classify_risk_tier(60.01).level, "HIGH")
        self.assertEqual(classify_risk_tier(80.0).level, "HIGH")
        self.assertEqual(classify_risk_tier(80.0).color, "orange")

        self.assertEqual(classify_risk_tier(80.01).level, "CRITICAL")
        self.assertEqual(classify_risk_tier(100.0).level, "CRITICAL")
        self.assertEqual(classify_risk_tier(100.0).color, "red")

    def test_edge_case_duplicate_not_diluted_into_low_tier(self) -> None:
        dup2 = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-DUP-002"].iloc[0].to_dict()
        bundle = self.detection.analyze_project(dup2)
        res = self.scorer.score(dup2, bundle)
        self.assertIn(res.risk_level, {"HIGH", "CRITICAL"})
        self.assertGreaterEqual(res.risk_score, 61.0)
        self.assertAlmostEqual(sum(res.dimension_points.values()), res.risk_score, places=2)
        self.assertTrue(res.is_anomaly)
        self.assertIn("duplicate", res.triggered_domains)

    def test_edge_case_cost_inflation_scores_high_or_critical(self) -> None:
        cost_edge = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-COST-001"].iloc[0].to_dict()
        bundle = self.detection.analyze_project(cost_edge)
        res = self.scorer.score(cost_edge, bundle)
        self.assertIn(res.risk_level, {"HIGH", "CRITICAL"})
        self.assertGreaterEqual(res.risk_score, 70.0)
        self.assertIn("cost", res.triggered_domains)

    def test_edge_case_stagnant_progress_scores_critical(self) -> None:
        stag_edge = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-STAG-001"].iloc[0].to_dict()
        bundle = self.detection.analyze_project(stag_edge)
        res = self.scorer.score(stag_edge, bundle)
        self.assertEqual(res.risk_level, "CRITICAL")
        self.assertGreaterEqual(res.risk_score, 81.0)
        self.assertTrue(res.is_anomaly)

    def test_clean_completed_project_scores_low(self) -> None:
        clean = self.normal_df[
            (self.normal_df["status"] == "COMPLETED")
            & (self.normal_df["efficiency_rating"] >= 4.0)
        ].iloc[0].to_dict()
        bundle = self.detection.analyze_project(clean)
        res = self.scorer.score(clean, bundle)
        self.assertEqual(res.risk_level, "LOW")
        self.assertLessEqual(res.risk_score, 30.0)
        self.assertFalse(res.is_anomaly)

    def test_governance_rules_trigger_on_unsanctioned_spend_and_geo_outlier(self) -> None:
        bad_proj = {
            "project_code": "MPLADS-GOV-001",
            "title": "Check Dam Repair",
            "description": "Repair check dam structure",
            "category": "IRRIGATION",
            "status": "PROPOSED",
            "estimated_cost": 1500000.0,
            "sanctioned_cost": 0.0,
            "actual_expenditure": 750000.0,
            "physical_progress_pct": 10.0,
            "latitude": 51.5074,  # Outside India
            "longitude": -0.1278,
        }
        bundle = self.detection.analyze_project(bad_proj)
        res = self.scorer.score(bad_proj, bundle)
        hit_codes = {h["rule_code"] for h in res.governance_hits}
        self.assertIn("UNSANCTIONED_EXPENDITURE", hit_codes)
        self.assertIn("GEO_BOUNDARY_OUTLIER", hit_codes)
        self.assertGreater(res.governance_bonus, 10.0)

    def test_custom_weights_normalization(self) -> None:
        cfg = RiskWeightsConfig(cost_weight=6.0, delay_weight=2.0, duplicate_weight=1.0, payment_weight=1.0)
        weights = cfg.normalized_weights()
        self.assertAlmostEqual(sum(weights.values()), 1.0, places=5)
        self.assertAlmostEqual(weights["cost"], 0.6, places=5)

    def test_over_100_cap_scales_dimension_points_proportionally(self) -> None:
        heavy_proj = {
            "project_code": "MPLADS-CAP-001",
            "status": "STALLED",
            "estimated_cost": 25000000.0,
            "sanctioned_cost": 0.0,
            "actual_expenditure": 26000000.0,
            "physical_progress_pct": 5.0,
            "latitude": 51.5,
            "longitude": -0.1,
            "efficiency_rating": 2.0,
            "avg_historical_delay_days": 60.0,
        }
        heavy_bundle = {
            "cost_anomaly": {
                "cost_anomaly_flag": True,
                "cost_anomaly_score": 1.0,
                "is_sor_inflated": True,
                "sor_deviation_pct": 200.0,
                "has_progress_divergence": True,
                "expenditure_to_progress_ratio": 10.0,
                "cost_variance_zscore": 12.0,
            },
            "delay_prediction": {
                "predicted_delay_days": 90.0,
                "delay_probability": 0.99,
                "risk_level": "CRITICAL",
                "is_stagnant": True,
            },
            "duplicate_detection": {
                "duplicate_found": True,
                "alert_level": "CRITICAL_DUPLICATE_WARNING",
                "highest_similarity": 0.98,
                "closest_distance_meters": 50.0,
                "matches": [{"project_code": "D-1", "distance_meters": 50.0, "text_similarity_score": 0.98}],
            },
            "payment_anomaly": {
                "payment_anomaly_flag": True,
                "payment_anomaly_score": 1.0,
                "milestone_skipping_flag": True,
                "over_disbursed_flag": True,
                "triggered_rules": ["MILESTONE_SKIPPING_PAYMENT", "OVER_DISBURSEMENT"],
            },
        }
        res = self.scorer.score(heavy_proj, heavy_bundle)
        self.assertEqual(res.risk_score, 100.0)
        self.assertAlmostEqual(sum(res.dimension_points.values()), 100.0, places=2)
        # Cost (weight 0.30) must remain >= governance (capped at 20 pts)
        self.assertGreater(res.dimension_points["cost"], res.dimension_points["governance"])

    def test_explicit_zero_sanction_expenditure_flagged_even_in_progress(self) -> None:
        proj = {
            "project_code": "MPLADS-ZERO-SANC-01",
            "title": "Solar Pump Installation",
            "description": "Solar water pump installation",
            "category": "DRINKING_WATER",
            "status": "IN_PROGRESS",
            "estimated_cost": 1500000.0,
            "sanctioned_cost": 0.0,
            "actual_expenditure": 500000.0,
            "physical_progress_pct": 10.0,
            "latitude": 25.3176,
            "longitude": 82.9739,
        }
        bundle = self.detection.analyze_project(proj)
        res = self.scorer.score(proj, bundle)
        hit_codes = {h["rule_code"] for h in res.governance_hits}
        self.assertIn("UNSANCTIONED_EXPENDITURE", hit_codes)
        self.assertIn(res.risk_level, {"HIGH", "CRITICAL"})


if __name__ == "__main__":
    unittest.main()
