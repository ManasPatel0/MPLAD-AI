"""Unit tests for Subtask 4.4: Recommended Remedial Action Generator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.detection.inference import get_detection_service
from ml_engine.risk_engine.explainer import contains_accusatory_language
from ml_engine.risk_engine.remedial import RemedialActionGenerator
from ml_engine.risk_engine.scoring import HybridRiskScorer

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "processed_mplads_data.parquet"
EDGE_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"


class TestRemedialActionGenerator(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.detection = get_detection_service()
        cls.scorer = HybridRiskScorer()
        cls.generator = RemedialActionGenerator()
        cls.edge_df = pd.read_parquet(EDGE_PATH)
        cls.normal_df = pd.read_parquet(DATA_PATH)
        cls.normal_df = cls.normal_df[cls.normal_df["edge_case_type"] == "NONE"]

    def test_duplicate_generates_cross_reference_action(self) -> None:
        dup2 = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-DUP-002"].iloc[0].to_dict()
        bundle = self.detection.analyze_project(dup2)
        score_res = self.scorer.score(dup2, bundle)
        plan = self.generator.generate(dup2, bundle, score_res)

        codes = {a["action_code"] for a in plan.remedial_actions}
        self.assertIn("CROSS_REF_DUPLICATE_SCHEMES", codes)
        self.assertIn("MPLADS-EDGE-DUP-001", plan.recommended_action)
        self.assertFalse(contains_accusatory_language(plan.recommended_action))

    def test_stagnant_project_generates_inspection_and_tranche_hold(self) -> None:
        stag = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-STAG-001"].iloc[0].to_dict()
        bundle = self.detection.analyze_project(stag)
        score_res = self.scorer.score(stag, bundle)
        plan = self.generator.generate(stag, bundle, score_res)

        codes = {a["action_code"] for a in plan.remedial_actions}
        self.assertIn("DEPLOY_GEOTAGGED_FIELD_INSPECTION", codes)
        self.assertIn("HOLD_TRANCHE_PENDING_UC", codes)
        self.assertEqual(plan.remedial_actions[0]["priority"], "IMMEDIATE")

    def test_cost_inflation_generates_sor_boq_audit(self) -> None:
        cost_edge = self.edge_df[self.edge_df["project_code"] == "MPLADS-EDGE-COST-001"].iloc[0].to_dict()
        bundle = self.detection.analyze_project(cost_edge)
        score_res = self.scorer.score(cost_edge, bundle)
        plan = self.generator.generate(cost_edge, bundle, score_res)

        codes = {a["action_code"] for a in plan.remedial_actions}
        self.assertIn("AUDIT_BOQ_AGAINST_SOR", codes)

    def test_clean_low_risk_project_gets_routine_monitoring(self) -> None:
        clean = self.normal_df[
            (self.normal_df["status"] == "COMPLETED")
            & (self.normal_df["efficiency_rating"] >= 4.0)
        ].iloc[0].to_dict()
        bundle = self.detection.analyze_project(clean)
        score_res = self.scorer.score(clean, bundle)
        plan = self.generator.generate(clean, bundle, score_res)

        self.assertEqual(len(plan.remedial_actions), 1)
        self.assertEqual(plan.remedial_actions[0]["action_code"], "ROUTINE_MONITORING")


if __name__ == "__main__":
    unittest.main()
