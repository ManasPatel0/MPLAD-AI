"""Subtask 3.5: Modular Inference Service for FastAPI & Risk Engine Integration.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Provides:
- DetectionService loading serialized .joblib artifacts (with optional auto-train fallback)
- Clean Python inference functions callable by Member 1's FastAPI routers and Member 4's Risk Engine
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence

import joblib

from ml_engine.detection.cost_anomaly import CostAnomalyDetector
from ml_engine.detection.delay_predictor import DelayPredictor
from ml_engine.detection.duplicate_detector import DuplicateDetector
from ml_engine.detection.payment_anomaly import PaymentAnomalyDetector

DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[1] / "saved_models"


class DetectionService:
    """Unified inference gateway wrapping Member 3's 4 detection modules."""

    def __init__(
        self,
        models_dir: Optional[Path] = None,
        auto_train_if_missing: bool = True,
    ) -> None:
        self.models_dir = Path(models_dir) if models_dir else DEFAULT_MODELS_DIR
        self.auto_train_if_missing = auto_train_if_missing

        self.cost_detector: Optional[CostAnomalyDetector] = None
        self.delay_predictor: Optional[DelayPredictor] = None
        self.duplicate_detector: Optional[DuplicateDetector] = None
        self.payment_detector: PaymentAnomalyDetector = PaymentAnomalyDetector()
        self._load_models()

    def _load_models(self) -> None:
        cost_path = self.models_dir / "cost_model.joblib"
        delay_path = self.models_dir / "delay_model.joblib"
        dup_path = self.models_dir / "duplicate_index.joblib"

        missing = not (cost_path.exists() and delay_path.exists() and dup_path.exists())
        if missing:
            if not self.auto_train_if_missing:
                raise FileNotFoundError(
                    f"Serialized detection models missing in {self.models_dir}. "
                    "Run `python -m ml_engine.detection.train` first."
                )
            from ml_engine.detection.train import train_and_save_models

            train_and_save_models(models_dir=self.models_dir)

        self.cost_detector = joblib.load(cost_path)
        self.delay_predictor = joblib.load(delay_path)
        self.duplicate_detector = joblib.load(dup_path)

    def detect_cost_anomaly(self, project: Mapping[str, Any]) -> Dict[str, Any]:
        """Run Cost Anomaly & SOR Variance detection on a single project payload."""
        if self.cost_detector is None:
            raise RuntimeError("CostAnomalyDetector is not loaded.")
        return self.cost_detector.predict_one(project).to_dict()

    def predict_delay(self, project: Mapping[str, Any]) -> Dict[str, Any]:
        """Run Timeline & Project Delay prediction matching /api/v1/ai/predict-delay."""
        if self.delay_predictor is None:
            raise RuntimeError("DelayPredictor is not loaded.")
        return self.delay_predictor.predict_one(project).to_dict()

    def detect_duplicates(
        self,
        project: Mapping[str, Any],
        radius_meters: float = 500.0,
        min_similarity: float = 0.50,
    ) -> Dict[str, Any]:
        """Run NLP + Geospatial duplicate check matching /api/v1/ai/detect-duplicates."""
        if self.duplicate_detector is None:
            raise RuntimeError("DuplicateDetector is not loaded.")
        return self.duplicate_detector.detect_one(
            project,
            radius_meters=radius_meters,
            min_similarity=min_similarity,
        ).to_dict()

    def detect_payment_anomaly(
        self,
        project: Mapping[str, Any],
        payments: Optional[Sequence[Mapping[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Run rule-based disbursement & tranche anomaly detection."""
        return self.payment_detector.detect_one(project, payments=payments).to_dict()

    def analyze_project(
        self,
        project: Mapping[str, Any],
        payments: Optional[Sequence[Mapping[str, Any]]] = None,
        duplicate_radius_meters: float = 500.0,
    ) -> Dict[str, Any]:
        """Run all 4 detection engines and return a unified bundle for FastAPI & Risk Engine."""
        cost_res = self.detect_cost_anomaly(project)
        delay_res = self.predict_delay(project)
        dup_res = self.detect_duplicates(project, radius_meters=duplicate_radius_meters)
        pay_res = self.detect_payment_anomaly(project, payments=payments)

        any_anomaly = bool(
            cost_res["cost_anomaly_flag"]
            or delay_res["is_stagnant"]
            or delay_res["risk_level"] in {"HIGH", "CRITICAL"}
            or dup_res["duplicate_found"]
            or pay_res["payment_anomaly_flag"]
        )

        if dup_res["duplicate_found"]:
            precheck_msg = (
                f"Potential duplicate work detected ({dup_res['alert_level']}, "
                f"similarity={dup_res['highest_similarity']:.2f})."
            )
        elif cost_res["cost_anomaly_flag"]:
            precheck_msg = "Cost anomaly / SOR deviation flagged for administrative scrutiny."
        elif pay_res["payment_anomaly_flag"]:
            precheck_msg = "Irregular payment or tranche pattern flagged for review."
        elif delay_res["is_stagnant"]:
            precheck_msg = "Project flagged as stagnant based on elapsed timeline vs physical progress."
        else:
            precheck_msg = "Project passed initial automated eligibility and non-duplication pre-checks."

        return {
            "project_code": project.get("project_code"),
            "cost_anomaly": cost_res,
            "delay_prediction": delay_res,
            "duplicate_detection": dup_res,
            "payment_anomaly": pay_res,
            "summary_flags": {
                "cost_anomaly_flag": cost_res["cost_anomaly_flag"],
                "cost_anomaly_score": cost_res["cost_anomaly_score"],
                "cost_variance_zscore": cost_res["cost_variance_zscore"],
                "predicted_delay_days": delay_res["predicted_delay_days"],
                "delay_probability": delay_res["delay_probability"],
                "delay_risk_level": delay_res["risk_level"],
                "is_stagnant": delay_res["is_stagnant"],
                "duplicate_detected": dup_res["duplicate_found"],
                "duplicate_similarity_score": dup_res["highest_similarity"],
                "payment_anomaly_flag": pay_res["payment_anomaly_flag"],
                "payment_anomaly_score": pay_res["payment_anomaly_score"],
                "any_anomaly_detected": any_anomaly,
            },
            "ai_precheck": {
                "duplicate_flag": dup_res["duplicate_found"],
                "cost_anomaly_flag": cost_res["cost_anomaly_flag"],
                "predicted_delay_days": delay_res["predicted_delay_days"],
                "message": precheck_msg,
            },
        }


@lru_cache(maxsize=4)
def get_detection_service(models_dir: Optional[str | Path] = None) -> DetectionService:
    """Cached singleton DetectionService for FastAPI dependency injection."""
    resolved = Path(models_dir) if models_dir else None
    return DetectionService(models_dir=resolved, auto_train_if_missing=True)


def clear_detection_service_cache() -> None:
    """Clear the cached DetectionService instances (useful for testing or model reloads)."""
    get_detection_service.cache_clear()


def detect_cost_anomaly(project: Mapping[str, Any]) -> Dict[str, Any]:
    """Module-level helper for single-project cost anomaly detection."""
    return get_detection_service().detect_cost_anomaly(project)


def predict_delay(project: Mapping[str, Any]) -> Dict[str, Any]:
    """Module-level helper for single-project delay prediction."""
    return get_detection_service().predict_delay(project)


def detect_duplicates(
    project: Mapping[str, Any],
    radius_meters: float = 500.0,
    min_similarity: float = 0.50,
) -> Dict[str, Any]:
    """Module-level helper for single-project duplicate detection."""
    return get_detection_service().detect_duplicates(
        project,
        radius_meters=radius_meters,
        min_similarity=min_similarity,
    )


def detect_payment_anomaly(
    project: Mapping[str, Any],
    payments: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Module-level helper for single-project payment pattern detection."""
    return get_detection_service().detect_payment_anomaly(project, payments=payments)


def analyze_project(
    project: Mapping[str, Any],
    payments: Optional[Sequence[Mapping[str, Any]]] = None,
    duplicate_radius_meters: float = 500.0,
) -> Dict[str, Any]:
    """Module-level helper executing all 4 detection pipelines on a project."""
    return get_detection_service().analyze_project(
        project,
        payments=payments,
        duplicate_radius_meters=duplicate_radius_meters,
    )
