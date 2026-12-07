"""Subtask 4.5: Reviewer Feedback & Continuous Monitoring Loop (Flowchart Box 8).

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Provides:
- Structured validation & persistent logging of auditor/official verdicts:
  CONFIRMED_ANOMALY, FALSE_POSITIVE, RESOLVED
- Domain & tier precision / false-positive telemetry
- Bounded weight & threshold recalibration from accumulated reviewer feedback
- Continuous retraining hook triggering Member 3 model refresh & cache invalidation
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from ml_engine.risk_engine.scoring import RiskWeightsConfig

DEFAULT_FEEDBACK_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "feedback" / "reviewer_feedback.jsonl"
)
DEFAULT_CALIBRATION_PATH = (
    Path(__file__).resolve().parents[1] / "saved_models" / "risk_calibration.json"
)

CANONICAL_OUTCOMES = {"CONFIRMED_ANOMALY", "FALSE_POSITIVE", "RESOLVED"}
OUTCOME_ALIASES = {
    "CONFIRMED_ANOMALY": "CONFIRMED_ANOMALY",
    "CONFIRMED ANOMALY": "CONFIRMED_ANOMALY",
    "CONFIRMED": "CONFIRMED_ANOMALY",
    "FALSE_POSITIVE": "FALSE_POSITIVE",
    "FALSE POSITIVE": "FALSE_POSITIVE",
    "RESOLVED": "RESOLVED",
}

VALID_DOMAINS = {"cost", "delay", "duplicate", "payment", "governance", "overall"}


def normalize_feedback_outcome(outcome: str) -> str:
    """Normalize human-readable or enum feedback verdicts into canonical codes."""
    key = str(outcome or "").strip().upper().replace("-", "_")
    key_spaces = " ".join(key.replace("_", " ").split())
    canonical = OUTCOME_ALIASES.get(key) or OUTCOME_ALIASES.get(key_spaces)
    if not canonical or canonical not in CANONICAL_OUTCOMES:
        raise ValueError(
            f"Invalid feedback outcome '{outcome}'. Must be one of: "
            "'Confirmed Anomaly', 'False Positive', or 'Resolved'."
        )
    return canonical


@dataclass
class FeedbackRecord:
    """Immutable reviewer feedback entry logged to the continuous monitoring ledger."""

    feedback_id: str
    project_code: str
    outcome: str  # CONFIRMED_ANOMALY | FALSE_POSITIVE | RESOLVED
    reviewer_id: str
    reviewer_role: str
    primary_domain: str
    risk_score_snapshot: float
    risk_level_snapshot: str
    submitted_at: str
    project_id: Optional[str] = None
    assessment_id: Optional[str] = None
    notes: Optional[str] = None
    dimension_signals_snapshot: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class FeedbackLoopManager:
    """Manages reviewer feedback intake, analytics, calibration, and retraining triggers."""

    def __init__(
        self,
        feedback_path: Optional[Path] = None,
        calibration_path: Optional[Path] = None,
    ) -> None:
        self.feedback_path = Path(feedback_path) if feedback_path else DEFAULT_FEEDBACK_PATH
        self.calibration_path = Path(calibration_path) if calibration_path else DEFAULT_CALIBRATION_PATH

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
    ) -> FeedbackRecord:
        """Validate and append a reviewer feedback verdict to the JSONL ledger."""
        clean_code = str(project_code or "").strip().upper()
        if not clean_code:
            raise ValueError("project_code is required when submitting reviewer feedback.")

        canonical_outcome = normalize_feedback_outcome(outcome)
        domain = str(primary_domain or "overall").strip().lower()
        if domain not in VALID_DOMAINS:
            domain = "overall"

        level = str(risk_level_snapshot or "LOW").strip().upper()
        if level not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
            level = "LOW"

        signals = {
            str(k): round(float(v), 4)
            for k, v in (dimension_signals_snapshot or {}).items()
            if isinstance(v, (int, float))
        }

        record = FeedbackRecord(
            feedback_id=str(uuid.uuid4()),
            project_code=clean_code,
            outcome=canonical_outcome,
            reviewer_id=str(reviewer_id or "auditor").strip(),
            reviewer_role=str(reviewer_role or "AUDITOR").strip().upper(),
            primary_domain=domain,
            risk_score_snapshot=round(float(max(0.0, min(100.0, risk_score_snapshot))), 2),
            risk_level_snapshot=level,
            submitted_at=datetime.now(timezone.utc).isoformat(),
            project_id=str(project_id) if project_id else None,
            assessment_id=str(assessment_id) if assessment_id else None,
            notes=notes.strip() if isinstance(notes, str) and notes.strip() else None,
            dimension_signals_snapshot=signals,
        )

        self.feedback_path.parent.mkdir(parents=True, exist_ok=True)
        with self.feedback_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record.to_dict()) + "\n")

        return record

    def load_feedback(self) -> List[FeedbackRecord]:
        """Read all recorded feedback verdicts from disk."""
        if not self.feedback_path.exists():
            return []
        records: List[FeedbackRecord] = []
        valid_fields = {f for f in FeedbackRecord.__dataclass_fields__}
        for line in self.feedback_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            try:
                data = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            filtered = {k: v for k, v in data.items() if k in valid_fields}
            records.append(FeedbackRecord(**filtered))
        return records

    def get_summary(self) -> Dict[str, Any]:
        """Compute precision, false-positive rate, and domain/tier feedback telemetry."""
        records = self.load_feedback()
        outcome_counts = {
            "CONFIRMED_ANOMALY": 0,
            "FALSE_POSITIVE": 0,
            "RESOLVED": 0,
        }
        by_domain: Dict[str, Dict[str, int]] = {}
        by_tier: Dict[str, Dict[str, int]] = {}

        for rec in records:
            outcome_counts[rec.outcome] = outcome_counts.get(rec.outcome, 0) + 1

            dom_bucket = by_domain.setdefault(
                rec.primary_domain,
                {"CONFIRMED_ANOMALY": 0, "FALSE_POSITIVE": 0, "RESOLVED": 0, "total": 0},
            )
            dom_bucket[rec.outcome] += 1
            dom_bucket["total"] += 1

            tier_bucket = by_tier.setdefault(
                rec.risk_level_snapshot,
                {"CONFIRMED_ANOMALY": 0, "FALSE_POSITIVE": 0, "RESOLVED": 0, "total": 0},
            )
            tier_bucket[rec.outcome] += 1
            tier_bucket["total"] += 1

        decided = outcome_counts["CONFIRMED_ANOMALY"] + outcome_counts["FALSE_POSITIVE"]
        precision = (
            round(outcome_counts["CONFIRMED_ANOMALY"] / decided, 4) if decided > 0 else None
        )
        fp_rate = (
            round(outcome_counts["FALSE_POSITIVE"] / decided, 4) if decided > 0 else None
        )

        domain_metrics: Dict[str, Any] = {}
        for dom, counts in by_domain.items():
            dom_decided = counts["CONFIRMED_ANOMALY"] + counts["FALSE_POSITIVE"]
            domain_metrics[dom] = {
                **counts,
                "precision": round(counts["CONFIRMED_ANOMALY"] / dom_decided, 4)
                if dom_decided > 0
                else None,
                "false_positive_rate": round(counts["FALSE_POSITIVE"] / dom_decided, 4)
                if dom_decided > 0
                else None,
            }

        return {
            "total_feedback": len(records),
            "outcome_counts": outcome_counts,
            "precision_estimate": precision,
            "false_positive_rate": fp_rate,
            "by_domain": domain_metrics,
            "by_risk_level": by_tier,
        }

    def load_calibration_config(self) -> RiskWeightsConfig:
        """Load persisted calibrated RiskWeightsConfig (or defaults if none saved)."""
        return RiskWeightsConfig.load(self.calibration_path)

    def calibrate_thresholds_and_weights(
        self,
        min_samples_per_domain: int = 5,
        high_fp_threshold: float = 0.35,
        high_precision_threshold: float = 0.80,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Fine-tune domain weights and alert margins within safe guardrails."""
        summary = self.get_summary()
        prev_cfg = self.load_calibration_config()

        decided_global = (
            summary["outcome_counts"]["CONFIRMED_ANOMALY"]
            + summary["outcome_counts"]["FALSE_POSITIVE"]
        )
        if not force and decided_global <= prev_cfg.last_calibrated_feedback_count and prev_cfg.calibration_version > 1:
            return {
                "status": "ALREADY_CALIBRATED",
                "calibration_version": prev_cfg.calibration_version,
                "config": prev_cfg.to_dict(),
                "adjustments": [],
                "feedback_summary": summary,
            }

        new_cfg = RiskWeightsConfig(**prev_cfg.to_dict())

        weight_attr_map = {
            "cost": "cost_weight",
            "delay": "delay_weight",
            "duplicate": "duplicate_weight",
            "payment": "payment_weight",
        }

        adjustments: List[str] = []
        by_domain = summary["by_domain"]

        for dom, attr in weight_attr_map.items():
            stats = by_domain.get(dom)
            if not stats:
                continue
            decided = stats["CONFIRMED_ANOMALY"] + stats["FALSE_POSITIVE"]
            if decided < min_samples_per_domain:
                continue

            fp_rate = stats["false_positive_rate"]
            precision = stats["precision"]
            cur_w = getattr(new_cfg, attr)

            if fp_rate is not None and fp_rate > high_fp_threshold:
                updated_w = round(max(0.12, cur_w * 0.88), 4)
                setattr(new_cfg, attr, updated_w)
                adjustments.append(
                    f"Reduced '{dom}' weight from {cur_w:.4f} to {updated_w:.4f} (FP rate {fp_rate:.1%})."
                )
            elif precision is not None and precision >= high_precision_threshold:
                updated_w = round(min(0.45, cur_w * 1.08), 4)
                setattr(new_cfg, attr, updated_w)
                adjustments.append(
                    f"Reinforced '{dom}' weight from {cur_w:.4f} to {updated_w:.4f} (precision {precision:.1%})."
                )

        # Normalize domain weights cleanly back to 1.0
        norm = new_cfg.normalized_weights()
        new_cfg.cost_weight = norm["cost"]
        new_cfg.delay_weight = norm["delay"]
        new_cfg.duplicate_weight = norm["duplicate"]
        new_cfg.payment_weight = norm["payment"]

        # Adjust overall anomaly score gate gently based on global false-positive rate
        global_fp = summary["false_positive_rate"]
        decided_global = (
            summary["outcome_counts"]["CONFIRMED_ANOMALY"]
            + summary["outcome_counts"]["FALSE_POSITIVE"]
        )
        if decided_global >= min_samples_per_domain and global_fp is not None:
            if global_fp > high_fp_threshold:
                old_thr = new_cfg.anomaly_score_threshold
                new_cfg.anomaly_score_threshold = round(min(62.0, old_thr + 2.5), 2)
                if new_cfg.anomaly_score_threshold != old_thr:
                    adjustments.append(
                        f"Raised anomaly_score_threshold from {old_thr:.1f} to {new_cfg.anomaly_score_threshold:.1f}."
                    )
            elif global_fp < 0.15 and new_cfg.anomaly_score_threshold > 50.0:
                old_thr = new_cfg.anomaly_score_threshold
                new_cfg.anomaly_score_threshold = round(max(48.0, old_thr - 1.5), 2)
                adjustments.append(
                    f"Tightened anomaly_score_threshold from {old_thr:.1f} to {new_cfg.anomaly_score_threshold:.1f}."
                )

        if not adjustments:
            return {
                "status": "NO_ADJUSTMENT_NEEDED"
                if summary["total_feedback"] >= min_samples_per_domain
                else "INSUFFICIENT_DATA",
                "calibration_version": prev_cfg.calibration_version,
                "config": prev_cfg.to_dict(),
                "adjustments": [],
                "feedback_summary": summary,
            }

        new_cfg.calibration_version = prev_cfg.calibration_version + 1
        new_cfg.last_calibrated_feedback_count = decided_global
        new_cfg.save(self.calibration_path)

        return {
            "status": "CALIBRATED",
            "calibration_version": new_cfg.calibration_version,
            "previous_config": prev_cfg.to_dict(),
            "config": new_cfg.to_dict(),
            "adjustments": adjustments,
            "feedback_summary": summary,
        }

    def trigger_continuous_retraining(
        self,
        data_path: Optional[Path] = None,
        models_dir: Optional[Path] = None,
        edge_path: Optional[Path] = None,
        min_samples_per_domain: int = 5,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Recalibrate risk weights from reviewer feedback and retrain detection models."""
        from ml_engine.detection.inference import clear_detection_service_cache
        from ml_engine.detection.train import train_and_save_models

        calibration_report = self.calibrate_thresholds_and_weights(
            min_samples_per_domain=min_samples_per_domain,
            force=force,
        )
        training_metrics = train_and_save_models(
            data_path=data_path,
            models_dir=models_dir,
            edge_path=edge_path,
        )
        clear_detection_service_cache()

        return {
            "retrained": True,
            "calibration": calibration_report,
            "training_metrics": training_metrics,
        }
