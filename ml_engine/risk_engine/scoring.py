"""Subtasks 4.1 & 4.2: Hybrid Risk Scoring Engine & Four-Tier Risk Stratification.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Combines Member 3's 4 ML/rule detection outputs (Cost Anomaly, Delay Prediction,
Duplicate NLP+Geo Detection, Payment Pattern Anomaly) with deterministic governance
rules and non-dilution escalation guardrails into a transparent 0-100 risk score
and 4 official stratification tiers (LOW, MEDIUM, HIGH, CRITICAL).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np

INDIA_LAT_MIN, INDIA_LAT_MAX = 6.5, 37.5
INDIA_LON_MIN, INDIA_LON_MAX = 68.0, 97.5

RISK_TIER_DEFINITIONS: Tuple[Dict[str, Any], ...] = (
    {
        "level": "LOW",
        "label": "Low Risk",
        "color": "green",
        "hex_color": "#16A34A",
        "action_posture": "Routine monitoring",
        "min_score": 0.0,
        "max_score": 30.0,
    },
    {
        "level": "MEDIUM",
        "label": "Medium Risk",
        "color": "yellow",
        "hex_color": "#EAB308",
        "action_posture": "Periodic review",
        "min_score": 30.01,
        "max_score": 60.0,
    },
    {
        "level": "HIGH",
        "label": "High Risk",
        "color": "orange",
        "hex_color": "#EA580C",
        "action_posture": "Nodal officer inspection recommended",
        "min_score": 60.01,
        "max_score": 80.0,
    },
    {
        "level": "CRITICAL",
        "label": "Critical Risk",
        "color": "red",
        "hex_color": "#DC2626",
        "action_posture": "Immediate audit flag",
        "min_score": 80.01,
        "max_score": 100.0,
    },
)


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        val = float(value)
        if np.isnan(val) or np.isinf(val):
            return default
        return val
    except (TypeError, ValueError):
        return default


def _to_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if isinstance(value, float) and np.isnan(value):
            return default
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    return bool(value)


def _is_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, float) and np.isnan(value):
        return False
    if isinstance(value, str) and value.strip().lower() in {"", "nan", "none", "null", "nat"}:
        return False
    return True


@dataclass
class RiskTierInfo:
    """Official 4-tier risk stratification metadata (Subtask 4.2)."""

    level: str  # LOW, MEDIUM, HIGH, CRITICAL
    label: str
    color: str
    hex_color: str
    action_posture: str
    min_score: float
    max_score: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def classify_risk_tier(risk_score: float) -> RiskTierInfo:
    """Map a continuous 0-100 risk score to one of the 4 official flowchart tiers."""
    score = round(float(np.clip(_to_float(risk_score, 0.0), 0.0, 100.0)), 2)
    if score <= 30.0:
        tier = RISK_TIER_DEFINITIONS[0]
    elif score <= 60.0:
        tier = RISK_TIER_DEFINITIONS[1]
    elif score <= 80.0:
        tier = RISK_TIER_DEFINITIONS[2]
    else:
        tier = RISK_TIER_DEFINITIONS[3]
    return RiskTierInfo(**tier)


@dataclass
class RiskWeightsConfig:
    """Configurable domain weights and alert margins (updatable by Subtask 4.5 calibration)."""

    cost_weight: float = 0.30
    delay_weight: float = 0.25
    duplicate_weight: float = 0.25
    payment_weight: float = 0.20

    # Escalation thresholds (adjustable within safe guardrails during recalibration)
    critical_duplicate_floor: float = 72.0
    moderate_duplicate_floor: float = 40.0
    stagnant_divergence_floor: float = 84.0
    stagnant_only_floor: float = 68.0
    severe_sor_floor: float = 74.0
    over_disbursed_floor: float = 65.0
    multi_domain_2_floor: float = 64.0
    multi_domain_3_floor: float = 82.0
    anomaly_score_threshold: float = 50.0
    calibration_version: int = 1
    last_calibrated_feedback_count: int = 0

    def normalized_weights(self) -> Dict[str, float]:
        """Return strictly positive domain weights normalized to sum to 1.0."""
        raw = {
            "cost": max(0.05, float(self.cost_weight)),
            "delay": max(0.05, float(self.delay_weight)),
            "duplicate": max(0.05, float(self.duplicate_weight)),
            "payment": max(0.05, float(self.payment_weight)),
        }
        total = sum(raw.values())
        return {k: round(v / total, 6) for k, v in raw.items()}

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "RiskWeightsConfig":
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        valid_fields = {f for f in cls.__dataclass_fields__}
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered)


@dataclass
class GovernanceRuleHit:
    """Deterministic administrative/governance compliance rule triggered by project metadata."""

    rule_code: str
    label: str
    points: float
    severity: str
    description: str
    metric_detail: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RiskScoreResult:
    """Complete Subtask 4.1 + 4.2 hybrid risk scoring output."""

    risk_score: float
    risk_level: str
    tier_info: Dict[str, Any]
    is_anomaly: bool
    base_ml_score: float
    governance_bonus: float
    escalation_floor_applied: bool
    escalation_uplift: float
    escalation_reasons: List[str] = field(default_factory=list)
    dimension_signals: Dict[str, float] = field(default_factory=dict)
    dimension_weights: Dict[str, float] = field(default_factory=dict)
    dimension_points: Dict[str, float] = field(default_factory=dict)
    governance_hits: List[Dict[str, Any]] = field(default_factory=list)
    triggered_domains: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class HybridRiskScorer:
    """Aggregates Member 3 detection outputs and governance rules into a 0-100 risk score."""

    def __init__(self, config: Optional[RiskWeightsConfig] = None) -> None:
        self.config = config or RiskWeightsConfig()

    def _compute_cost_signal(self, cost_res: Mapping[str, Any]) -> float:
        base = float(np.clip(_to_float(cost_res.get("cost_anomaly_score"), 0.0), 0.0, 1.0))
        sor_dev = _to_float(cost_res.get("sor_deviation_pct"), 0.0)
        exp_ratio = _to_float(cost_res.get("expenditure_to_progress_ratio"), 0.0)
        zscore = abs(_to_float(cost_res.get("cost_variance_zscore"), 0.0))

        sig = base
        if _to_bool(cost_res.get("is_sor_inflated"), False):
            sor_scaled = float(np.clip(0.55 + (max(0.0, sor_dev - 35.0) / 200.0), 0.55, 1.0))
            sig = max(sig, sor_scaled)
        if _to_bool(cost_res.get("has_progress_divergence"), False):
            div_scaled = float(np.clip(0.60 + (max(0.0, exp_ratio - 2.5) / 10.0), 0.60, 1.0))
            sig = max(sig, div_scaled)
        if zscore >= 4.0 and _to_bool(cost_res.get("cost_anomaly_flag"), False):
            sig = max(sig, float(np.clip(0.60 + (zscore - 4.0) / 15.0, 0.60, 1.0)))
        return round(float(np.clip(sig, 0.0, 1.0)), 4)

    def _compute_delay_signal(self, delay_res: Mapping[str, Any], status_upper: str) -> float:
        prob = float(np.clip(_to_float(delay_res.get("delay_probability"), 0.0), 0.0, 1.0))
        days = max(0.0, _to_float(delay_res.get("predicted_delay_days"), 0.0))
        days_norm = float(np.clip(days / 90.0, 0.0, 1.0))
        sig = 0.65 * prob + 0.35 * days_norm

        if _to_bool(delay_res.get("is_stagnant"), False):
            sig = max(sig, 0.90)
        elif status_upper == "COMPLETED":
            # Historical overrun on an already-finished project carries lower forward risk
            sig *= 0.55

        return round(float(np.clip(sig, 0.0, 1.0)), 4)

    def _compute_duplicate_signal(self, dup_res: Mapping[str, Any]) -> float:
        dup_found = _to_bool(dup_res.get("duplicate_found"), False)
        sim = float(np.clip(_to_float(dup_res.get("highest_similarity"), 0.0), 0.0, 1.0))
        alert = str(dup_res.get("alert_level") or "NONE").upper()
        closest_dist = dup_res.get("closest_distance_meters")

        if not dup_found:
            return 0.0

        proximity_factor = 0.85
        if closest_dist is not None:
            dist_m = _to_float(closest_dist, 500.0)
            if dist_m <= 300.0:
                proximity_factor = 1.0
            elif dist_m <= 500.0:
                proximity_factor = 0.85
            else:
                proximity_factor = 0.70

        sig = sim * proximity_factor
        if alert == "CRITICAL_DUPLICATE_WARNING":
            sig = max(sig, 0.90)
        elif alert == "MODERATE_OVERLAP_ALERT":
            sig = max(sig, 0.55)
        return round(float(np.clip(sig, 0.0, 1.0)), 4)

    def _compute_payment_signal(self, pay_res: Mapping[str, Any]) -> float:
        sig = float(np.clip(_to_float(pay_res.get("payment_anomaly_score"), 0.0), 0.0, 1.0))
        triggered = pay_res.get("triggered_rules") or []
        if _to_bool(pay_res.get("milestone_skipping_flag"), False):
            sig = max(sig, 0.75)
        if _to_bool(pay_res.get("over_disbursed_flag"), False):
            sig = max(sig, 0.65)
        if len(triggered) >= 2:
            sig = max(sig, 0.85)
        return round(float(np.clip(sig, 0.0, 1.0)), 4)

    def _evaluate_governance_rules(
        self,
        project: Mapping[str, Any],
        status_upper: str,
    ) -> List[GovernanceRuleHit]:
        hits: List[GovernanceRuleHit] = []

        actual_exp = max(0.0, _to_float(project.get("actual_expenditure"), 0.0))
        raw_sanc = project.get("sanctioned_cost")
        has_explicit_zero_sanc = (
            raw_sanc is not None
            and _is_present(raw_sanc)
            and _to_float(raw_sanc, 0.0) <= 0.0
        )
        sanc_cost = max(0.0, _to_float(raw_sanc, 0.0))

        # Rule 1: Expenditure recorded prior to sanction, on rejected work, or with explicit zero sanction
        if actual_exp > 0 and (
            status_upper in {"PROPOSED", "REJECTED"}
            or _to_bool(project.get("has_unmatched_expenditure"), False)
            or has_explicit_zero_sanc
        ):
            hits.append(
                GovernanceRuleHit(
                    rule_code="UNSANCTIONED_EXPENDITURE",
                    label="Expenditure Without Valid Sanction",
                    points=12.0,
                    severity="HIGH",
                    description="Funds recorded as spent despite project status or zero sanctioned allocation.",
                    metric_detail=f"status={status_upper or 'UNKNOWN'}, actual_expenditure=INR {actual_exp:,.0f}, sanctioned_cost=INR {sanc_cost:,.0f}",
                )
            )

        # Rule 2: Active execution without an assigned implementing agency
        has_agency = any(
            _is_present(project.get(k)) for k in ("agency_code", "agency_id", "agency_name")
        )
        if status_upper in {"WORK_ORDERED", "IN_PROGRESS", "STALLED"} and not has_agency:
            hits.append(
                GovernanceRuleHit(
                    rule_code="MISSING_AGENCY_IN_EXECUTION",
                    label="Missing Implementing Agency Assignment",
                    points=6.0,
                    severity="MEDIUM",
                    description="Project is in active execution state without an assigned implementing agency.",
                    metric_detail=f"status={status_upper}, agency=unassigned",
                )
            )

        # Rule 3: Geospatial boundary outlier
        lat = project.get("latitude")
        lon = project.get("longitude")
        geo_within_india = project.get("geo_within_india")
        geo_within_district = project.get("geo_within_district")

        coord_outside_india = False
        if _is_present(lat) and _is_present(lon):
            lat_f, lon_f = _to_float(lat, 0.0), _to_float(lon, 0.0)
            coord_outside_india = not (
                INDIA_LAT_MIN <= lat_f <= INDIA_LAT_MAX and INDIA_LON_MIN <= lon_f <= INDIA_LON_MAX
            )

        if (
            coord_outside_india
            or (geo_within_india is not None and not _to_bool(geo_within_india, True))
            or (geo_within_district is not None and not _to_bool(geo_within_district, True))
        ):
            hits.append(
                GovernanceRuleHit(
                    rule_code="GEO_BOUNDARY_OUTLIER",
                    label="Geospatial Boundary Mismatch",
                    points=10.0,
                    severity="HIGH",
                    description="Registered work coordinates fall outside expected district or national geographic bounds.",
                    metric_detail=f"lat={lat}, lon={lon}, within_india={geo_within_india}, within_district={geo_within_district}",
                )
            )

        # Rule 4: Explicitly flagged STALLED status
        if status_upper == "STALLED":
            hits.append(
                GovernanceRuleHit(
                    rule_code="STALLED_WORK_STATUS",
                    label="Project Formally Marked Stalled",
                    points=8.0,
                    severity="HIGH",
                    description="Project lifecycle status is STALLED, requiring administrative intervention.",
                    metric_detail="status=STALLED",
                )
            )

        # Rule 5: Low-trust / chronic-delay agency during active work
        eff = _to_float(project.get("efficiency_rating"), 3.5)
        avg_delay = _to_float(project.get("avg_historical_delay_days"), 0.0)
        if status_upper != "COMPLETED" and eff < 3.0 and avg_delay >= 35.0:
            hits.append(
                GovernanceRuleHit(
                    rule_code="LOW_EFFICIENCY_AGENCY",
                    label="Low Historical Agency Rating",
                    points=5.0,
                    severity="MEDIUM",
                    description="Assigned implementing agency exhibits low historical efficiency and high average delays.",
                    metric_detail=f"efficiency_rating={eff:.2f}/5.0, avg_historical_delay_days={avg_delay:.1f}d",
                )
            )

        return hits

    def score(
        self,
        project: Mapping[str, Any],
        detection_bundle: Mapping[str, Any],
    ) -> RiskScoreResult:
        """Compute hybrid 0-100 risk score and 4-tier classification."""
        cost_res = detection_bundle.get("cost_anomaly", {}) or {}
        delay_res = detection_bundle.get("delay_prediction", {}) or {}
        dup_res = detection_bundle.get("duplicate_detection", {}) or {}
        pay_res = detection_bundle.get("payment_anomaly", {}) or {}

        status_upper = str(project.get("status") or "").strip().upper()

        signals = {
            "cost": self._compute_cost_signal(cost_res),
            "delay": self._compute_delay_signal(delay_res, status_upper=status_upper),
            "duplicate": self._compute_duplicate_signal(dup_res),
            "payment": self._compute_payment_signal(pay_res),
        }
        weights = self.config.normalized_weights()

        ml_domain_points = {
            k: round(100.0 * weights[k] * signals[k], 4)
            for k in ("cost", "delay", "duplicate", "payment")
        }
        base_ml_score = float(sum(ml_domain_points.values()))

        # Deterministic governance rules
        gov_hits = self._evaluate_governance_rules(project, status_upper=status_upper)
        raw_gov_bonus = sum(h.points for h in gov_hits)
        governance_bonus = float(min(20.0, raw_gov_bonus))

        pre_floor_score = float(min(100.0, base_ml_score + governance_bonus))

        # Domain trigger tracking
        triggered_domains: List[str] = []
        cost_flag = _to_bool(cost_res.get("cost_anomaly_flag"), False)
        delay_high = (
            _to_bool(delay_res.get("is_stagnant"), False)
            or (
                status_upper != "COMPLETED"
                and str(delay_res.get("risk_level") or "LOW").upper() in {"HIGH", "CRITICAL"}
            )
        )
        dup_found = _to_bool(dup_res.get("duplicate_found"), False)
        pay_flag = _to_bool(pay_res.get("payment_anomaly_flag"), False)

        if cost_flag:
            triggered_domains.append("cost")
        if delay_high:
            triggered_domains.append("delay")
        if dup_found:
            triggered_domains.append("duplicate")
        if pay_flag:
            triggered_domains.append("payment")

        # Hybrid Escalation Floors (ensures severe single-domain or compound flags are never diluted)
        floors: List[Tuple[float, str, str]] = []  # (floor_score, driver_domain, reason)

        dup_alert = str(dup_res.get("alert_level") or "NONE").upper()
        if dup_alert == "CRITICAL_DUPLICATE_WARNING":
            floors.append(
                (
                    self.config.critical_duplicate_floor,
                    "duplicate",
                    "Critical spatial + semantic duplicate overlap within 300m radius.",
                )
            )
        elif dup_alert == "MODERATE_OVERLAP_ALERT":
            floors.append(
                (
                    self.config.moderate_duplicate_floor,
                    "duplicate",
                    "Moderate spatial + semantic overlap within 500m radius.",
                )
            )

        is_stagnant = _to_bool(delay_res.get("is_stagnant"), False)
        has_div = _to_bool(cost_res.get("has_progress_divergence"), False)
        milestone_skip = _to_bool(pay_res.get("milestone_skipping_flag"), False)
        is_sor_inflated = _to_bool(cost_res.get("is_sor_inflated"), False)
        sor_dev_pct = _to_float(cost_res.get("sor_deviation_pct"), 0.0)
        over_disbursed = _to_bool(pay_res.get("over_disbursed_flag"), False)

        if is_stagnant and (has_div or milestone_skip):
            floors.append(
                (
                    self.config.stagnant_divergence_floor,
                    "delay",
                    "Stagnant timeline (>70% elapsed, <20% progress) compounded by high fund utilization.",
                )
            )
        elif is_stagnant:
            floors.append(
                (
                    self.config.stagnant_only_floor,
                    "delay",
                    "Stagnant project execution (>70% time elapsed with <20% physical progress).",
                )
            )

        if is_sor_inflated and sor_dev_pct >= 100.0:
            floors.append(
                (
                    self.config.severe_sor_floor,
                    "cost",
                    f"Severe Schedule of Rates (SOR) cost inflation (+{sor_dev_pct:.1f}% above norm).",
                )
            )
        elif is_sor_inflated or has_div:
            floors.append(
                (
                    55.0,
                    "cost",
                    "Cost outlier / expenditure-to-progress divergence indicator.",
                )
            )

        if milestone_skip:
            floors.append(
                (
                    72.0,
                    "payment",
                    "Milestone-skipping payment (>=90% funds disbursed at <50% progress).",
                )
            )
        elif over_disbursed:
            floors.append(
                (
                    self.config.over_disbursed_floor,
                    "payment",
                    "Disbursements exceed sanctioned allocation.",
                )
            )

        if len(triggered_domains) >= 3:
            floors.append(
                (
                    self.config.multi_domain_3_floor,
                    "compound",
                    f"Co-occurring anomalies across {len(triggered_domains)} independent risk domains.",
                )
            )
        elif len(triggered_domains) == 2:
            floors.append(
                (
                    self.config.multi_domain_2_floor,
                    "compound",
                    f"Corroborated risk indicators across {len(triggered_domains)} domains ({', '.join(triggered_domains)}).",
                )
            )

        max_floor = max((f[0] for f in floors), default=0.0)
        final_score = round(float(np.clip(max(pre_floor_score, max_floor), 0.0, 100.0)), 2)

        escalation_uplift = round(max(0.0, final_score - pre_floor_score), 2)
        escalation_applied = escalation_uplift > 0.0
        escalation_reasons = [reason for floor_val, _, reason in floors if floor_val >= max_floor - 5.0] if escalation_applied else []

        # Allocate any escalation uplift proportionally across triggered escalation domains for clean 100% attribution
        dimension_points = {
            "cost": ml_domain_points["cost"],
            "delay": ml_domain_points["delay"],
            "duplicate": ml_domain_points["duplicate"],
            "payment": ml_domain_points["payment"],
            "governance": round(governance_bonus, 4),
        }
        if escalation_uplift > 0.0:
            active_drivers = [
                drv
                for _, drv, _ in floors
                if drv in {"cost", "delay", "duplicate", "payment"}
            ]
            if not active_drivers:
                active_drivers = [d for d in triggered_domains if d in dimension_points]
            if not active_drivers:
                active_drivers = ["cost"]
            unique_drivers = list(dict.fromkeys(active_drivers))
            share_weights = [max(0.05, signals[d]) for d in unique_drivers]
            w_sum = sum(share_weights)
            for drv, sw in zip(unique_drivers, share_weights):
                dimension_points[drv] = round(dimension_points[drv] + escalation_uplift * (sw / w_sum), 4)

        raw_sum = sum(dimension_points.values())
        if raw_sum > final_score and raw_sum > 0.0:
            # Proportionally scale down when uncapped ML + governance sum exceeds 100.0
            scale_factor = final_score / raw_sum
            dimension_points = {k: v * scale_factor for k, v in dimension_points.items()}

        rounded_points = {k: round(v, 2) for k, v in dimension_points.items()}
        # Ensure exact accounting parity with final_score (residual <= a few cents from rounding)
        if final_score > 0.0:
            diff = round(final_score - sum(rounded_points.values()), 2)
            if abs(diff) >= 0.01:
                dominant_key = max(rounded_points, key=lambda k: rounded_points[k])
                rounded_points[dominant_key] = round(max(0.0, rounded_points[dominant_key] + diff), 2)

        tier = classify_risk_tier(final_score)
        is_anomaly = bool(
            final_score >= self.config.anomaly_score_threshold
            or cost_flag
            or dup_found
            or pay_flag
            or is_stagnant
        )

        return RiskScoreResult(
            risk_score=final_score,
            risk_level=tier.level,
            tier_info=tier.to_dict(),
            is_anomaly=is_anomaly,
            base_ml_score=round(base_ml_score, 2),
            governance_bonus=round(governance_bonus, 2),
            escalation_floor_applied=escalation_applied,
            escalation_uplift=escalation_uplift,
            escalation_reasons=escalation_reasons,
            dimension_signals=signals,
            dimension_weights=weights,
            dimension_points=rounded_points,
            governance_hits=[h.to_dict() for h in gov_hits],
            triggered_domains=triggered_domains,
        )
