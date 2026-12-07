"""Subtask 4.3: Explainable AI (XAI) Diagnostic Module for MPLAD-AI.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Adheres strictly to Design Principle 7:
"Flag risk indicators for review, not automatically declare fraud."

Generates:
- Concise executive anomaly summaries
- Plain-language XAI explanations backed by concrete financial/timeline/geo metrics
- Relative percentage factor breakdowns for PostgreSQL JSONB and UI Radar/Bar charts
- Structured "Why this project was flagged" evidence cards
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional

from ml_engine.risk_engine.scoring import RiskScoreResult, _to_bool, _to_float

DESIGN_PRINCIPLE_7_NOTICE = (
    "Advisory Risk Indicator (Design Principle 7): Automated scores highlight statistical "
    "and compliance indicators for administrative review and do not constitute a finding of wrongdoing."
)

# Guardrail preventing accusatory/fraud-declaring phrasing
FORBIDDEN_ACCUSATORY_PATTERN = re.compile(
    r"\b(fraud|fraudulent|fraudster|scam|scammer|corrupt|corruption|embezzl\w*|bribe\w*|guilty|criminal)\b",
    flags=re.IGNORECASE,
)

DOMAIN_DISPLAY_LABELS: Dict[str, str] = {
    "cost": "Cost & SOR Variance",
    "delay": "Timeline & Delay Risk",
    "duplicate": "Duplicate & Spatial Overlap",
    "payment": "Payment & Tranche Pattern",
    "governance": "Governance & Compliance Rules",
}


def sanitize_advisory_text(text: str) -> str:
    """Replace any prohibited accusatory wording with neutral audit-review terminology."""
    cleaned = FORBIDDEN_ACCUSATORY_PATTERN.sub("risk indicator", text or "")
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def contains_accusatory_language(text: str) -> bool:
    """Return True if text violates Design Principle 7 neutral-language rules."""
    return bool(FORBIDDEN_ACCUSATORY_PATTERN.search(text or ""))


def _allocate_percentages(values: List[float]) -> List[float]:
    """Convert non-negative magnitudes into percentages summing cleanly to 100.0 (or 0.0 if all zero)."""
    total = sum(max(0.0, v) for v in values)
    if total <= 0.0:
        return [0.0 for _ in values]
    raw_pcts = [(max(0.0, v) / total) * 100.0 for v in values]
    rounded = [round(p, 1) for p in raw_pcts]
    diff = round(100.0 - sum(rounded), 1)
    if abs(diff) >= 0.05:
        max_idx = max(range(len(raw_pcts)), key=lambda i: raw_pcts[i])
        rounded[max_idx] = round(max(0.0, rounded[max_idx] + diff), 1)
    return rounded


@dataclass
class EvidenceItem:
    """Single human-readable evidence card explaining why a risk factor fired."""

    domain: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    headline: str
    explanation: str
    metric_label: str
    observed_value: str
    benchmark_or_threshold: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class XAIExplanationResult:
    """Complete Explainable AI diagnostic output for API, DB, and UI rendering."""

    anomaly_summary: str
    xai_explanation: str
    design_principle_7_notice: str
    evidence_items: List[Dict[str, Any]] = field(default_factory=list)
    factor_breakdown: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class RiskExplainer:
    """Generates transparent, neutral-language XAI diagnostics from detection & risk scores."""

    def explain(
        self,
        project: Mapping[str, Any],
        detection_bundle: Mapping[str, Any],
        score_result: RiskScoreResult,
    ) -> XAIExplanationResult:
        cost_res = detection_bundle.get("cost_anomaly", {}) or {}
        delay_res = detection_bundle.get("delay_prediction", {}) or {}
        dup_res = detection_bundle.get("duplicate_detection", {}) or {}
        pay_res = detection_bundle.get("payment_anomaly", {}) or {}

        # 1. Dimension breakdown with exact relative percentages summing to 100%
        dim_keys = ["cost", "delay", "duplicate", "payment", "governance"]
        dim_pts = [float(score_result.dimension_points.get(k, 0.0)) for k in dim_keys]
        dim_pcts = _allocate_percentages(dim_pts)

        dimensions: List[Dict[str, Any]] = []
        for k, pts, pct in zip(dim_keys, dim_pts, dim_pcts):
            raw_sig = (
                score_result.dimension_signals.get(k, 0.0)
                if k != "governance"
                else min(1.0, score_result.governance_bonus / 20.0)
            )
            dimensions.append(
                {
                    "domain": k,
                    "label": DOMAIN_DISPLAY_LABELS[k],
                    "raw_signal": round(float(raw_sig), 4),
                    "points_contributed": round(pts, 2),
                    "relative_weight_pct": pct,
                }
            )

        # 2. Collect concrete metric-backed evidence items
        evidence: List[EvidenceItem] = []

        est_cost = max(0.0, _to_float(project.get("estimated_cost"), 0.0))
        sanc_cost = max(0.0, _to_float(project.get("sanctioned_cost"), est_cost))
        if sanc_cost <= 0:
            sanc_cost = est_cost
        actual_exp = max(0.0, _to_float(project.get("actual_expenditure"), 0.0))
        exp_pct = (actual_exp / sanc_cost) * 100.0 if sanc_cost > 0 else max(0.0, _to_float(project.get("expenditure_pct"), 0.0))
        progress_pct = max(0.0, min(100.0, _to_float(delay_res.get("physical_progress_pct"), _to_float(project.get("physical_progress_pct"), 0.0))))

        # Cost & SOR evidence
        if _to_bool(cost_res.get("is_sor_inflated"), False):
            sor_dev = _to_float(cost_res.get("sor_deviation_pct"), 0.0)
            sor_bench = _to_float(cost_res.get("sor_benchmark_cost"), 0.0)
            evidence.append(
                EvidenceItem(
                    domain="cost",
                    severity="CRITICAL" if sor_dev >= 100.0 else "HIGH",
                    headline="Estimated Cost Above Regional Schedule of Rates (SOR)",
                    explanation=(
                        f"Submitted estimate (INR {est_cost:,.0f}) exceeds the category/district SOR "
                        f"benchmark (INR {sor_bench:,.0f}) by {sor_dev:.1f}%."
                    ),
                    metric_label="SOR Deviation %",
                    observed_value=f"+{sor_dev:.1f}%",
                    benchmark_or_threshold="<= +35.0% regional norm",
                )
            )

        if _to_bool(cost_res.get("has_progress_divergence"), False):
            ratio = _to_float(cost_res.get("expenditure_to_progress_ratio"), 0.0)
            evidence.append(
                EvidenceItem(
                    domain="cost",
                    severity="CRITICAL" if exp_pct >= 75.0 and progress_pct < 25.0 else "HIGH",
                    headline="Expenditure Outpaces Physical Progress",
                    explanation=(
                        f"Expenditure is {exp_pct:.1f}% (INR {actual_exp:,.0f}), whereas verified "
                        f"physical progress is only {progress_pct:.1f}% (divergence ratio {ratio:.2f}x)."
                    ),
                    metric_label="Spend vs. Progress",
                    observed_value=f"{exp_pct:.1f}% spent / {progress_pct:.1f}% done",
                    benchmark_or_threshold="Expected ratio ~1.0x (flag >= 2.5x)",
                )
            )

        if _to_bool(cost_res.get("cost_anomaly_flag"), False) and not (
            _to_bool(cost_res.get("is_sor_inflated"), False)
            or _to_bool(cost_res.get("has_progress_divergence"), False)
        ):
            iso = _to_float(cost_res.get("isolation_forest_score"), 0.0)
            zscore = _to_float(cost_res.get("cost_variance_zscore"), 0.0)
            evidence.append(
                EvidenceItem(
                    domain="cost",
                    severity="MEDIUM",
                    headline="Multivariate Cost Pattern Outlier",
                    explanation=(
                        f"Isolation Forest flagged an unusual cost-to-duration profile "
                        f"(score {iso:.3f}, Z-score {zscore:.2f})."
                    ),
                    metric_label="Isolation Score",
                    observed_value=f"{iso:.3f}",
                    benchmark_or_threshold=">= -0.150 normal range",
                )
            )

        # Delay & Stagnation evidence
        is_stagnant = _to_bool(delay_res.get("is_stagnant"), False)
        pred_days = _to_float(delay_res.get("predicted_delay_days"), 0.0)
        delay_prob = _to_float(delay_res.get("delay_probability"), 0.0)
        elapsed_ratio = _to_float(delay_res.get("time_elapsed_ratio"), 0.0)

        if is_stagnant:
            evidence.append(
                EvidenceItem(
                    domain="delay",
                    severity="CRITICAL",
                    headline="Stagnant Execution Timeline Indicator",
                    explanation=(
                        f"Elapsed timeline has reached {elapsed_ratio * 100:.1f}% while physical "
                        f"progress remains at {progress_pct:.1f}% (stagnant threshold: >70% time, <20% progress)."
                    ),
                    metric_label="Time Elapsed vs. Progress",
                    observed_value=f"{elapsed_ratio * 100:.0f}% time / {progress_pct:.1f}% work",
                    benchmark_or_threshold=">=20% progress after 70% elapsed time",
                )
            )
        elif str(project.get("status") or "").upper() != "COMPLETED" and (
            delay_prob >= 0.50 or pred_days >= 20.0
        ):
            evidence.append(
                EvidenceItem(
                    domain="delay",
                    severity="HIGH" if delay_prob >= 0.70 or pred_days >= 35.0 else "MEDIUM",
                    headline="Elevated Timeline Delay Risk",
                    explanation=(
                        f"Predictive delay model estimates +{pred_days:.1f} days overrun "
                        f"with {delay_prob * 100:.1f}% delay probability."
                    ),
                    metric_label="Predicted Delay",
                    observed_value=f"+{pred_days:.1f} days ({delay_prob * 100:.0f}% prob)",
                    benchmark_or_threshold="<= 14 days / < 50% prob",
                )
            )

        # Duplicate & Spatial Overlap evidence
        dup_matches = dup_res.get("matches") or []
        top_dup_code: Optional[str] = None
        if _to_bool(dup_res.get("duplicate_found"), False):
            alert_lvl = str(dup_res.get("alert_level") or "MODERATE_OVERLAP_ALERT")
            if dup_matches:
                top_m = dup_matches[0]
                top_dup_code = str(top_m.get("project_code") or top_m.get("project_id") or "")
                dist_m = _to_float(top_m.get("distance_meters"), 0.0)
                sim = _to_float(top_m.get("text_similarity_score"), 0.0)
                title_str = str(top_m.get("title") or "Unknown")
                dup_expl = (
                    f"Text similarity of {sim * 100:.1f}% detected with existing project "
                    f"'{title_str}' ({top_dup_code}) located {dist_m:.1f} meters away."
                )
            else:
                dist_m = _to_float(dup_res.get("closest_distance_meters"), 0.0)
                sim = _to_float(dup_res.get("highest_similarity"), 0.0)
                dup_expl = (
                    f"Spatial and textual duplicate overlap detected ({sim * 100:.1f}% similarity "
                    f"within {dist_m:.1f} meters)."
                )
            evidence.append(
                EvidenceItem(
                    domain="duplicate",
                    severity="CRITICAL" if alert_lvl == "CRITICAL_DUPLICATE_WARNING" else "HIGH",
                    headline="Potential Duplicate or Overlapping Work Nearby",
                    explanation=dup_expl,
                    metric_label="Geo + NLP Match",
                    observed_value=f"{sim * 100:.1f}% sim at {dist_m:.1f}m",
                    benchmark_or_threshold="Alert if <=500m & >=50% sim",
                )
            )

        # Payment pattern evidence
        if _to_bool(pay_res.get("payment_anomaly_flag"), False):
            rules = pay_res.get("triggered_rules") or []
            reasons = pay_res.get("reasons") or []
            sev = "CRITICAL" if _to_bool(pay_res.get("milestone_skipping_flag"), False) else "HIGH"
            evidence.append(
                EvidenceItem(
                    domain="payment",
                    severity=sev,
                    headline=f"Irregular Disbursement Pattern ({', '.join(rules) or 'PAYMENT_FLAG'})",
                    explanation=" ".join(reasons) if reasons else "Disbursement rules flagged anomalous tranche timing.",
                    metric_label="Triggered Rules",
                    observed_value=", ".join(rules) if rules else "1 rule",
                    benchmark_or_threshold="0 irregular payment rules",
                )
            )

        # Governance rule hits
        for hit in score_result.governance_hits:
            evidence.append(
                EvidenceItem(
                    domain="governance",
                    severity=str(hit.get("severity") or "MEDIUM"),
                    headline=str(hit.get("label") or hit.get("rule_code")),
                    explanation=str(hit.get("description") or ""),
                    metric_label=str(hit.get("rule_code") or "RULE"),
                    observed_value=str(hit.get("metric_detail") or ""),
                    benchmark_or_threshold="Compliance policy satisfied",
                )
            )

        # Ensure non-LOW risk scores always emit at least one concrete evidence item
        if not evidence and score_result.risk_level != "LOW":
            top_dims = sorted(
                [d for d in dimensions if d["points_contributed"] > 0],
                key=lambda d: d["points_contributed"],
                reverse=True,
            )[:2]
            dim_summary = ", ".join(
                f"{d['label']} ({d['points_contributed']:.1f} pts / {d['relative_weight_pct']:.1f}%)"
                for d in top_dims
            )
            evidence.append(
                EvidenceItem(
                    domain=top_dims[0]["domain"] if top_dims else "cost",
                    severity="HIGH" if score_result.risk_level in {"HIGH", "CRITICAL"} else "MEDIUM",
                    headline="Composite Multi-Factor Risk Elevation",
                    explanation=(
                        f"Combined moderate indicators across multiple scoring dimensions elevated risk "
                        f"into {score_result.risk_level} tier ({dim_summary or 'weighted signals'})."
                    ),
                    metric_label="Composite Score",
                    observed_value=f"{score_result.risk_score:.1f}/100",
                    benchmark_or_threshold="<= 30.0 Low Risk baseline",
                )
            )

        # Enforce Design Principle 7 neutral terminology inside every evidence item
        for ev in evidence:
            ev.headline = sanitize_advisory_text(ev.headline)
            ev.explanation = sanitize_advisory_text(ev.explanation)

        # 3. Local feature attribution list for Frontend Radar/Bar charts
        local_features = self._build_local_feature_attributions(
            project=project,
            cost_res=cost_res,
            delay_res=delay_res,
            dup_res=dup_res,
            pay_res=pay_res,
            dimensions=dimensions,
        )

        # 4. Build concise summary + plain-language narrative
        tier_label = score_result.tier_info.get("label", score_result.risk_level)
        sorted_dims = sorted(
            [d for d in dimensions if d["points_contributed"] > 0],
            key=lambda d: d["relative_weight_pct"],
            reverse=True,
        )

        if evidence:
            primary = evidence[0]
            anomaly_summary = sanitize_advisory_text(
                f"{tier_label} ({score_result.risk_score:.1f}/100): {primary.headline} — {primary.explanation}"
            )
            factor_clauses = [
                f"{d['label']} ({d['relative_weight_pct']:.1f}%)" for d in sorted_dims[:3]
            ]
            evidence_sentences = " ".join(ev.explanation for ev in evidence[:3])
            xai_explanation = sanitize_advisory_text(
                f"Risk Score {score_result.risk_score:.2f}/100 ({tier_label}). "
                f"Key contributing factors: {', '.join(factor_clauses)}. "
                f"Diagnostic findings: {evidence_sentences} "
                f"{DESIGN_PRINCIPLE_7_NOTICE}"
            )
        else:
            anomaly_summary = sanitize_advisory_text(
                f"{tier_label} ({score_result.risk_score:.1f}/100): Project metrics fall within routine operational thresholds."
            )
            xai_explanation = sanitize_advisory_text(
                f"Risk Score {score_result.risk_score:.2f}/100 ({tier_label}). "
                f"No material cost, timeline, duplicate overlap, or payment anomalies were flagged. "
                f"{DESIGN_PRINCIPLE_7_NOTICE}"
            )

        factor_breakdown: Dict[str, Any] = {
            "risk_score": score_result.risk_score,
            "risk_level": score_result.risk_level,
            "base_ml_score": score_result.base_ml_score,
            "governance_bonus": score_result.governance_bonus,
            "escalation_floor_applied": score_result.escalation_floor_applied,
            "escalation_reasons": [sanitize_advisory_text(r) for r in score_result.escalation_reasons],
            "dimensions": dimensions,
            "local_features": local_features,
            "evidence_items": [e.to_dict() for e in evidence],
            "governance_hits": score_result.governance_hits,
            "duplicate_ref_project_code": top_dup_code,
            "design_principle_7_notice": DESIGN_PRINCIPLE_7_NOTICE,
        }

        return XAIExplanationResult(
            anomaly_summary=anomaly_summary,
            xai_explanation=xai_explanation,
            design_principle_7_notice=DESIGN_PRINCIPLE_7_NOTICE,
            evidence_items=[e.to_dict() for e in evidence],
            factor_breakdown=factor_breakdown,
        )

    def _build_local_feature_attributions(
        self,
        project: Mapping[str, Any],
        cost_res: Mapping[str, Any],
        delay_res: Mapping[str, Any],
        dup_res: Mapping[str, Any],
        pay_res: Mapping[str, Any],
        dimensions: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Produce fine-grained feature attribution percentages for Radar/Bar UI charts."""
        dim_map = {d["domain"]: d["points_contributed"] for d in dimensions}
        candidates: List[Dict[str, Any]] = []

        sor_dev = max(0.0, _to_float(cost_res.get("sor_deviation_pct"), 0.0))
        exp_ratio = max(0.0, _to_float(cost_res.get("expenditure_to_progress_ratio"), 0.0))
        cost_pts = dim_map.get("cost", 0.0)
        if cost_pts > 0:
            cost_sub: List[Dict[str, Any]] = []
            if _to_bool(cost_res.get("is_sor_inflated"), False) or sor_dev > 15.0:
                cost_sub.append(
                    {
                        "feature": "SOR Cost Deviation %",
                        "domain": "cost",
                        "sub_weight": 0.65 if sor_dev > 35.0 else 0.45,
                        "value_display": f"+{sor_dev:.1f}%",
                    }
                )
            if _to_bool(cost_res.get("has_progress_divergence"), False) or exp_ratio > 1.3:
                cost_sub.append(
                    {
                        "feature": "Expenditure-to-Progress Ratio",
                        "domain": "cost",
                        "sub_weight": 0.55,
                        "value_display": f"{exp_ratio:.2f}x",
                    }
                )
            if not cost_sub:
                cost_sub.append(
                    {
                        "feature": "Multivariate Cost Profile",
                        "domain": "cost",
                        "sub_weight": 1.0,
                        "value_display": f"score {_to_float(cost_res.get('cost_anomaly_score'), 0.0):.2f}",
                    }
                )
            sub_total = sum(s["sub_weight"] for s in cost_sub)
            for item in cost_sub:
                candidates.append(
                    {
                        "feature": item["feature"],
                        "domain": "cost",
                        "raw_magnitude": round(cost_pts * (item["sub_weight"] / sub_total), 2),
                        "value_display": item["value_display"],
                    }
                )

        if dim_map.get("delay", 0.0) > 0:
            if _to_bool(delay_res.get("is_stagnant"), False):
                candidates.append(
                    {
                        "feature": "Stagnation (Elapsed vs Progress)",
                        "domain": "delay",
                        "raw_magnitude": round(dim_map["delay"] * 0.70, 2),
                        "value_display": f"{_to_float(delay_res.get('time_elapsed_ratio'), 0.0) * 100:.0f}% elapsed",
                    }
                )
            delay_days = _to_float(delay_res.get("predicted_delay_days"), 0.0)
            candidates.append(
                {
                    "feature": "Predicted Overrun & Agency Track",
                    "domain": "delay",
                    "raw_magnitude": round(dim_map["delay"] * (0.30 if _to_bool(delay_res.get("is_stagnant"), False) else 1.0), 2),
                    "value_display": f"+{delay_days:.1f} days",
                }
            )

        if dim_map.get("duplicate", 0.0) > 0:
            sim = _to_float(dup_res.get("highest_similarity"), 0.0)
            dist = dup_res.get("closest_distance_meters")
            dist_str = f"{_to_float(dist, 0.0):.0f}m" if dist is not None else "nearby"
            candidates.append(
                {
                    "feature": "NLP + Geospatial Overlap",
                    "domain": "duplicate",
                    "raw_magnitude": round(dim_map["duplicate"], 2),
                    "value_display": f"{sim * 100:.0f}% @ {dist_str}",
                }
            )

        if dim_map.get("payment", 0.0) > 0:
            rules = pay_res.get("triggered_rules") or ["TRANCHE_ANOMALY"]
            candidates.append(
                {
                    "feature": "Payment & Tranche Pattern",
                    "domain": "payment",
                    "raw_magnitude": round(dim_map["payment"], 2),
                    "value_display": ", ".join(rules),
                }
            )

        if dim_map.get("governance", 0.0) > 0:
            candidates.append(
                {
                    "feature": "Governance & Compliance Checks",
                    "domain": "governance",
                    "raw_magnitude": round(dim_map["governance"], 2),
                    "value_display": f"{len(project)} fields checked",
                }
            )

        if not candidates:
            return []

        candidates.sort(key=lambda c: c["raw_magnitude"], reverse=True)
        shares = _allocate_percentages([c["raw_magnitude"] for c in candidates])
        for cand, share in zip(candidates, shares):
            cand["contribution_pct"] = share
            cand["impact"] = (
                "Critical"
                if share >= 40.0
                else ("High" if share >= 25.0 else ("Medium" if share >= 12.0 else "Low"))
            )
        return candidates
