"""Unit tests for Subtask 4.5: Reviewer Feedback & Continuous Monitoring Loop."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.risk_engine.feedback import FeedbackLoopManager, normalize_feedback_outcome


class TestFeedbackLoopManager(unittest.TestCase):
    def test_outcome_normalization_accepts_official_labels(self) -> None:
        self.assertEqual(normalize_feedback_outcome("Confirmed Anomaly"), "CONFIRMED_ANOMALY")
        self.assertEqual(normalize_feedback_outcome("False Positive"), "FALSE_POSITIVE")
        self.assertEqual(normalize_feedback_outcome("Resolved"), "RESOLVED")
        self.assertEqual(normalize_feedback_outcome("confirmed_anomaly"), "CONFIRMED_ANOMALY")

        with self.assertRaises(ValueError):
            normalize_feedback_outcome("INVALID_VERDICT")

    def test_submit_feedback_and_summary_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            mgr = FeedbackLoopManager(
                feedback_path=tmp / "feedback.jsonl",
                calibration_path=tmp / "calibration.json",
            )

            mgr.submit_feedback(
                project_code="MPLADS-EDGE-COST-001",
                outcome="Confirmed Anomaly",
                reviewer_role="AUDITOR",
                primary_domain="cost",
                risk_score_snapshot=74.0,
                risk_level_snapshot="HIGH",
                notes="Verified BoQ inflation against state SOR.",
            )
            mgr.submit_feedback(
                project_code="MPLADS-SYN-00013",
                outcome="False Positive",
                reviewer_role="DISTRICT_COLLECTOR",
                primary_domain="duplicate",
                risk_score_snapshot=45.0,
                risk_level_snapshot="MEDIUM",
                notes="Distinct site verified by tehsildar.",
            )
            mgr.submit_feedback(
                project_code="MPLADS-EDGE-STAG-001",
                outcome="Resolved",
                reviewer_role="DISTRICT_COLLECTOR",
                primary_domain="delay",
                risk_score_snapshot=84.0,
                risk_level_snapshot="CRITICAL",
            )

            summary = mgr.get_summary()
            self.assertEqual(summary["total_feedback"], 3)
            self.assertEqual(summary["outcome_counts"]["CONFIRMED_ANOMALY"], 1)
            self.assertEqual(summary["outcome_counts"]["FALSE_POSITIVE"], 1)
            self.assertEqual(summary["outcome_counts"]["RESOLVED"], 1)
            self.assertAlmostEqual(summary["precision_estimate"], 0.5, places=4)
            self.assertAlmostEqual(summary["false_positive_rate"], 0.5, places=4)

    def test_calibration_adjusts_noisy_domain_weights_within_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            mgr = FeedbackLoopManager(
                feedback_path=tmp / "feedback.jsonl",
                calibration_path=tmp / "calibration.json",
            )

            # Log 6 false positives for duplicate domain (>35% FP threshold)
            for i in range(6):
                mgr.submit_feedback(
                    project_code=f"MPLADS-FP-{i}",
                    outcome="False Positive",
                    primary_domain="duplicate",
                    risk_score_snapshot=42.0,
                    risk_level_snapshot="MEDIUM",
                )
            # Log 6 confirmed anomalies for cost domain
            for i in range(6):
                mgr.submit_feedback(
                    project_code=f"MPLADS-CONF-{i}",
                    outcome="Confirmed Anomaly",
                    primary_domain="cost",
                    risk_score_snapshot=75.0,
                    risk_level_snapshot="HIGH",
                )

            report = mgr.calibrate_thresholds_and_weights(min_samples_per_domain=5)
            self.assertEqual(report["status"], "CALIBRATED")
            self.assertEqual(report["calibration_version"], 2)

            # Repeating calibration with no new feedback must not mutate weights again
            repeat_report = mgr.calibrate_thresholds_and_weights(min_samples_per_domain=5)
            self.assertEqual(repeat_report["status"], "ALREADY_CALIBRATED")
            self.assertEqual(repeat_report["calibration_version"], 2)
            cfg = report["config"]
            self.assertGreater(cfg["cost_weight"], cfg["duplicate_weight"])
            self.assertAlmostEqual(
                cfg["cost_weight"] + cfg["delay_weight"] + cfg["duplicate_weight"] + cfg["payment_weight"],
                1.0,
                places=4,
            )
            self.assertTrue((tmp / "calibration.json").exists())

    def test_continuous_retraining_hook_rebuilds_models(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            mgr = FeedbackLoopManager(
                feedback_path=tmp / "feedback.jsonl",
                calibration_path=tmp / "calibration.json",
            )
            for i in range(5):
                mgr.submit_feedback(
                    project_code=f"MPLADS-RET-{i}",
                    outcome="Confirmed Anomaly",
                    primary_domain="cost",
                    risk_score_snapshot=74.0,
                    risk_level_snapshot="HIGH",
                )

            out = mgr.trigger_continuous_retraining(
                models_dir=tmp / "models",
                min_samples_per_domain=5,
            )
            self.assertTrue(out["retrained"])
            self.assertTrue((tmp / "models" / "cost_model.joblib").exists())
            self.assertTrue((tmp / "models" / "delay_model.joblib").exists())
            self.assertTrue((tmp / "models" / "duplicate_index.joblib").exists())


if __name__ == "__main__":
    unittest.main()
