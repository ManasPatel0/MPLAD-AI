"""Unified Risk Scoring, XAI & Feedback Service for MPLAD-AI (Member 4).

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Provides:
- RiskEngineService orchestrating Member 3 detection + Subtasks 4.1-4.5
- Fast batch assessment leveraging Member 3's vectorized predict_df pipelines
- build_orm_assessment_payload() mapping outputs 1:1 to backend AIRiskAssessment columns
- Module-level singleton helpers callable from FastAPI routers
"""

from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from ml_engine.detection.inference import DetectionService, get_detection_service
from ml_engine.risk_engine.explainer import RiskExplainer, XAIExplanationResult
from ml_engine.risk_engine.feedback import FeedbackLoopManager
from ml_engine.risk_engine.remedial import RemedialActionGenerator, RemedialPlanResult
from ml_engine.risk_engine.scoring import (
    HybridRiskScorer,
    RiskScoreResult,
    RiskWeightsConfig,
    _to_bool,
    _to_float,
)


def _coerce_project_mapping(project: Any) -> Dict[str, Any]:
    """Convert dict, Mapping, pandas Series, or Pydantic model into a plain dict."""
    if isinstance(project, pd.Series):
        return project.to_dict()
    if hasattr(project, "model_dump"):
        return dict(project.model_dump())
    if isinstance(project, Mapping):
        return dict(project)
    raise TypeError(f"Unsupported project payload type: {type(project).__name__}")


def _safe_uuid_str(value: Any) -> Optional[str]:
    """Return canonical UUID string if value is a valid UUID, else None."""
    if value is None:
        return None
    try:
        return str(uuid.UUID(str(value).strip()))
    except (ValueError, TypeError, AttributeError):
        return None


def build_orm_assessment_payload(
    project: Mapping[str, Any],
    detection_bundle: Mapping[str, Any],
    score_result: RiskScoreResult,
    xai_result: XAIExplanationResult,
    remedial_result: RemedialPlanResult,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a dictionary strictly matching backend/app/models/ai_risk.py AIRiskAssessment columns."""
    cost_res = detection_bundle.get("cost_anomaly", {}) or {}
    delay_res = detection_bundle.get("delay_prediction", {}) or {}
    dup_res = detection_bundle.get("duplicate_detection", {}) or {}
    pay_res = detection_bundle.get("payment_anomaly", {}) or {}

    matches = dup_res.get("matches") or []
    dup_ref_uuid = None
    if matches:
        dup_ref_uuid = _safe_uuid_str(matches[0].get("project_id"))

    resolved_project_id = _safe_uuid_str(
        project_id or project.get("id") or project.get("project_id")
    )

    factor_payload = dict(xai_result.factor_breakdown)
    factor_payload["remedial_actions"] = remedial_result.remedial_actions

    zscore = float(np.clip(_to_float(cost_res.get("cost_variance_zscore"), 0.0), -9999.99, 9999.99))
    pred_days = float(np.clip(_to_float(delay_res.get("predicted_delay_days"), 0.0), 0.0, 99999.9))
    delay_prob = float(np.clip(_to_float(delay_res.get("delay_probability"), 0.0), 0.0, 1.0))
    dup_sim = float(np.clip(_to_float(dup_res.get("highest_similarity"), 0.0), 0.0, 1.0))

    return {
        "project_id": resolved_project_id,
        "risk_score": round(score_result.risk_score, 2),
        "risk_level": score_result.risk_level,
        "predicted_delay_days": round(pred_days, 1),
        "delay_probability": round(delay_prob, 3),
        "duplicate_detected": _to_bool(dup_res.get("duplicate_found"), False),
        "duplicate_ref_project_id": dup_ref_uuid,
        "duplicate_similarity_score": round(dup_sim, 3),
        "cost_anomaly_flag": _to_bool(cost_res.get("cost_anomaly_flag"), False),
        "cost_variance_zscore": round(zscore, 2),
        "payment_anomaly_flag": _to_bool(pay_res.get("payment_anomaly_flag"), False),
        "anomaly_summary": xai_result.anomaly_summary,
        "xai_explanation": xai_result.xai_explanation,
        "recommended_action": remedial_result.recommended_action,
        "factor_breakdown": factor_payload,
    }


def summarize_batch_assessments(assessments: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Summarize tier distribution and aggregate scores across batch assessments."""
    counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    scores: List[float] = []
    anomaly_count = 0

    for item in assessments:
        lvl = str(item.get("risk_level") or "LOW").upper()
        if lvl in counts:
            counts[lvl] += 1
        scores.append(_to_float(item.get("risk_score"), 0.0))
        if _to_bool(item.get("is_anomaly"), False):
            anomaly_count += 1

    total = len(assessments)
    return {
        "total_projects": total,
        "tier_counts": counts,
        "anomaly_count": anomaly_count,
        "mean_risk_score": round(sum(scores) / total, 2) if total > 0 else 0.0,
        "max_risk_score": round(max(scores), 2) if total > 0 else 0.0,
    }


class RiskEngineService:
    """Unified gateway combining DetectionService, HybridRiskScorer, XAI, Remedial, and Feedback."""

    def __init__(
        self,
        detection_service: Optional[DetectionService] = None,
        models_dir: Optional[Path] = None,
        feedback_path: Optional[Path] = None,
        calibration_path: Optional[Path] = None,
    ) -> None:
        self._models_dir = Path(models_dir) if models_dir else None
        self._injected_detection_service = detection_service is not None
        self.detection_service = detection_service or get_detection_service(models_dir=self._models_dir)
        self.feedback_manager = FeedbackLoopManager(
            feedback_path=feedback_path,
            calibration_path=calibration_path,
        )
        config: RiskWeightsConfig = self.feedback_manager.load_calibration_config()
        self.scorer = HybridRiskScorer(config=config)
        self.explainer = RiskExplainer()
        self.remedial = RemedialActionGenerator()

    def refresh_calibration(self) -> RiskWeightsConfig:
        """Reload calibrated weights and thresholds from disk."""
        config = self.feedback_manager.load_calibration_config()
        self.scorer = HybridRiskScorer(config=config)
        return config

    def _assemble_assessment(
        self,
        project: Mapping[str, Any],
        detection_bundle: Mapping[str, Any],
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        score_res = self.scorer.score(project, detection_bundle)
        xai_res = self.explainer.explain(project, detection_bundle, score_res)
        remedial_res = self.remedial.generate(project, detection_bundle, score_res)
        orm_payload = build_orm_assessment_payload(
            project=project,
            detection_bundle=detection_bundle,
            score_result=score_res,
            xai_result=xai_res,
            remedial_result=remedial_res,
            project_id=project_id,
        )

        return {
            "project_code": project.get("project_code"),
            "risk_score": score_res.risk_score,
            "risk_level": score_res.risk_level,
            "tier_info": score_res.tier_info,
            "is_anomaly": score_res.is_anomaly,
            "anomaly_summary": xai_res.anomaly_summary,
            "xai_explanation": xai_res.xai_explanation,
            "recommended_action": remedial_res.recommended_action,
            "evidence_items": xai_res.evidence_items,
            "remedial_actions": remedial_res.remedial_actions,
            "factor_breakdown": orm_payload["factor_breakdown"],
            "score_details": score_res.to_dict(),
            "detection_bundle": dict(detection_bundle),
            "ai_risk_assessment_record": orm_payload,
            "project_updates": {
                "delay_risk_score": score_res.risk_score,
                "is_anomaly": score_res.is_anomaly,
            },
        }

    def assess_project(
        self,
        project: Mapping[str, Any] | pd.Series,
        payments: Optional[Sequence[Mapping[str, Any]]] = None,
        detection_bundle: Optional[Mapping[str, Any]] = None,
        duplicate_radius_meters: float = 500.0,
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run end-to-end anomaly detection + hybrid risk scoring + XAI + remedial plan."""
        proj_dict = _coerce_project_mapping(project)
        bundle = (
            detection_bundle
            if detection_bundle is not None
            else self.detection_service.analyze_project(
                proj_dict,
                payments=payments,
                duplicate_radius_meters=duplicate_radius_meters,
            )
        )
        return self._assemble_assessment(proj_dict, bundle, project_id=project_id)

    def assess_batch(
        self,
        df: pd.DataFrame,
        payments_df: Optional[pd.DataFrame] = None,
        duplicate_radius_meters: float = 500.0,
    ) -> List[Dict[str, Any]]:
        """Batch-assess a DataFrame using Member 3's vectorized predict_df pipelines."""
        if df.empty:
            return []

        if self.detection_service.cost_detector is None:
            raise RuntimeError("CostAnomalyDetector is not loaded.")
        if self.detection_service.delay_predictor is None:
            raise RuntimeError("DelayPredictor is not loaded.")
        if self.detection_service.duplicate_detector is None:
            raise RuntimeError("DuplicateDetector is not loaded.")

        cost_list = self.detection_service.cost_detector.predict_df(df)
        delay_list = self.detection_service.delay_predictor.predict_df(df)
        dup_list = self.detection_service.duplicate_detector.predict_df(
            df, radius_meters=duplicate_radius_meters
        )
        pay_list = self.detection_service.payment_detector.predict_df(df, payments_df=payments_df)

        assessments: List[Dict[str, Any]] = []
        records = df.to_dict(orient="records")
        for rec, cost_r, delay_r, dup_r, pay_r in zip(records, cost_list, delay_list, dup_list, pay_list):
            cost_d = cost_r.to_dict()
            delay_d = delay_r.to_dict()
            dup_d = dup_r.to_dict()
            pay_d = pay_r.to_dict()
            any_anomaly = bool(
                cost_d["cost_anomaly_flag"]
                or delay_d["is_stagnant"]
                or delay_d["risk_level"] in {"HIGH", "CRITICAL"}
                or dup_d["duplicate_found"]
                or pay_d["payment_anomaly_flag"]
            )
            if dup_d["duplicate_found"]:
                precheck_msg = (
                    f"Potential duplicate work detected ({dup_d['alert_level']}, "
                    f"similarity={dup_d['highest_similarity']:.2f})."
                )
            elif cost_d["cost_anomaly_flag"]:
                precheck_msg = "Cost anomaly / SOR deviation flagged for administrative scrutiny."
            elif pay_d["payment_anomaly_flag"]:
                precheck_msg = "Irregular payment or tranche pattern flagged for review."
            elif delay_d["is_stagnant"]:
                precheck_msg = "Project flagged as stagnant based on elapsed timeline vs physical progress."
            else:
                precheck_msg = "Project passed initial automated eligibility and non-duplication pre-checks."

            bundle = {
                "project_code": rec.get("project_code"),
                "cost_anomaly": cost_d,
                "delay_prediction": delay_d,
                "duplicate_detection": dup_d,
                "payment_anomaly": pay_d,
                "summary_flags": {
                    "cost_anomaly_flag": cost_d["cost_anomaly_flag"],
                    "cost_anomaly_score": cost_d["cost_anomaly_score"],
                    "cost_variance_zscore": cost_d["cost_variance_zscore"],
                    "predicted_delay_days": delay_d["predicted_delay_days"],
                    "delay_probability": delay_d["delay_probability"],
                    "delay_risk_level": delay_d["risk_level"],
                    "is_stagnant": delay_d["is_stagnant"],
                    "duplicate_detected": dup_d["duplicate_found"],
                    "duplicate_similarity_score": dup_d["highest_similarity"],
                    "payment_anomaly_flag": pay_d["payment_anomaly_flag"],
                    "payment_anomaly_score": pay_d["payment_anomaly_score"],
                    "any_anomaly_detected": any_anomaly,
                },
                "ai_precheck": {
                    "duplicate_flag": dup_d["duplicate_found"],
                    "cost_anomaly_flag": cost_d["cost_anomaly_flag"],
                    "predicted_delay_days": delay_d["predicted_delay_days"],
                    "message": precheck_msg,
                },
            }
            assessments.append(self._assemble_assessment(rec, bundle))

        return assessments

    def submit_feedback(
        self,
        project_code: str,
        outcome: str,
        reviewer_id: str = "auditor",
        reviewer_role: str = "AUDITOR",
        primary_domain: str = "overall",
        risk_score_snapshot: float = 0.0,
        risk_level_snapshot: str = "LOW",
        project_id: Optional[str] = None,
        assessment_id: Optional[str] = None,
        notes: Optional[str] = None,
        dimension_signals_snapshot: Optional[Mapping[str, float]] = None,
    ) -> Dict[str, Any]:
        """Record a reviewer verdict into the continuous monitoring loop."""
        rec = self.feedback_manager.submit_feedback(
            project_code=project_code,
            outcome=outcome,
            reviewer_id=reviewer_id,
            reviewer_role=reviewer_role,
            primary_domain=primary_domain,
            risk_score_snapshot=risk_score_snapshot,
            risk_level_snapshot=risk_level_snapshot,
            project_id=project_id,
            assessment_id=assessment_id,
            notes=notes,
            dimension_signals_snapshot=dimension_signals_snapshot,
        )
        return rec.to_dict()

    def get_feedback_summary(self) -> Dict[str, Any]:
        """Retrieve precision, false-positive rate, and verdict distribution."""
        return self.feedback_manager.get_summary()

    def recalibrate_and_retrain(
        self,
        retrain_models: bool = False,
        min_samples_per_domain: int = 5,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Calibrate risk weights/thresholds (and optionally retrain Member 3 models)."""
        if retrain_models:
            report = self.feedback_manager.trigger_continuous_retraining(
                models_dir=self._models_dir,
                min_samples_per_domain=min_samples_per_domain,
                force=force,
            )
            if not self._injected_detection_service:
                self.detection_service = get_detection_service(models_dir=self._models_dir)
        else:
            report = {
                "retrained": False,
                "calibration": self.feedback_manager.calibrate_thresholds_and_weights(
                    min_samples_per_domain=min_samples_per_domain,
                    force=force,
                ),
            }
        self.refresh_calibration()
        return report


@lru_cache(maxsize=4)
def get_risk_engine_service(
    models_dir: Optional[str | Path] = None,
    feedback_path: Optional[str | Path] = None,
    calibration_path: Optional[str | Path] = None,
) -> RiskEngineService:
    """Cached singleton RiskEngineService for FastAPI dependency injection."""
    return RiskEngineService(
        models_dir=Path(models_dir) if models_dir else None,
        feedback_path=Path(feedback_path) if feedback_path else None,
        calibration_path=Path(calibration_path) if calibration_path else None,
    )


def clear_risk_engine_cache() -> None:
    """Clear cached RiskEngineService instances (useful after recalibration/testing)."""
    get_risk_engine_service.cache_clear()


def assess_project_risk(
    project: Mapping[str, Any],
    payments: Optional[Sequence[Mapping[str, Any]]] = None,
    detection_bundle: Optional[Mapping[str, Any]] = None,
    duplicate_radius_meters: float = 500.0,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Module-level helper returning complete 0-100 risk assessment, XAI, and remedial plan."""
    return get_risk_engine_service().assess_project(
        project,
        payments=payments,
        detection_bundle=detection_bundle,
        duplicate_radius_meters=duplicate_radius_meters,
        project_id=project_id,
    )


def assess_projects_batch(
    df: pd.DataFrame,
    payments_df: Optional[pd.DataFrame] = None,
    duplicate_radius_meters: float = 500.0,
) -> List[Dict[str, Any]]:
    """Module-level helper for batch risk scoring across a DataFrame."""
    return get_risk_engine_service().assess_batch(
        df,
        payments_df=payments_df,
        duplicate_radius_meters=duplicate_radius_meters,
    )


def submit_reviewer_feedback(
    project_code: str,
    outcome: str,
    reviewer_id: str = "auditor",
    reviewer_role: str = "AUDITOR",
    primary_domain: str = "overall",
    risk_score_snapshot: float = 0.0,
    risk_level_snapshot: str = "LOW",
    project_id: Optional[str] = None,
    assessment_id: Optional[str] = None,
    notes: Optional[str] = None,
    dimension_signals_snapshot: Optional[Mapping[str, float]] = None,
) -> Dict[str, Any]:
    """Module-level helper logging reviewer verdict to Flowchart Box 8 feedback loop."""
    return get_risk_engine_service().submit_feedback(
        project_code=project_code,
        outcome=outcome,
        reviewer_id=reviewer_id,
        reviewer_role=reviewer_role,
        primary_domain=primary_domain,
        risk_score_snapshot=risk_score_snapshot,
        risk_level_snapshot=risk_level_snapshot,
        project_id=project_id,
        assessment_id=assessment_id,
        notes=notes,
        dimension_signals_snapshot=dimension_signals_snapshot,
    )


def get_feedback_summary() -> Dict[str, Any]:
    """Module-level helper returning feedback precision & verdict telemetry."""
    return get_risk_engine_service().get_feedback_summary()


def recalibrate_risk_engine(
    retrain_models: bool = False,
    min_samples_per_domain: int = 5,
    force: bool = False,
) -> Dict[str, Any]:
    """Module-level helper triggering threshold calibration and optional retraining."""
    return get_risk_engine_service().recalibrate_and_retrain(
        retrain_models=retrain_models,
        min_samples_per_domain=min_samples_per_domain,
        force=force,
    )
