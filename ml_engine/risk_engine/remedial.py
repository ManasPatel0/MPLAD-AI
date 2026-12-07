"""Subtask 4.4: Recommended Remedial Action Generator for MPLAD-AI.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Generates actionable, role-assigned remediation checklists for District Collectors,
Nodal Officers, and Auditors based on triggered detection and governance flags.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping

from ml_engine.risk_engine.explainer import sanitize_advisory_text
from ml_engine.risk_engine.scoring import RiskScoreResult, _to_bool, _to_float

PRIORITY_ORDER = {"IMMEDIATE": 0, "HIGH": 1, "MEDIUM": 2, "ROUTINE": 3}

CONVERGENT_SCHEME_BY_CATEGORY: Dict[str, str] = {
    "ROADS_BRIDGES": "PMGSY / State PWD road database",
    "DRINKING_WATER": "Jal Jeevan Mission (JJM) / State PHED asset registry",
    "SANITATION": "Swachh Bharat Mission (SBM) asset registry",
    "EDUCATION": "Samagra Shiksha / State Education infrastructure registry",
    "PUBLIC_HEALTH": "National Health Mission (NHM) facility registry",
    "IRRIGATION": "PMKSY / Minor Irrigation asset registry",
    "COMMUNITY_INFRASTRUCTURE": "MGNREGA / Gram Panchayat asset registry",
    "OTHER": "State convergent public asset registries",
}


@dataclass
class RemedialActionItem:
    """Single recommended verification or corrective step for human reviewers."""

    action_code: str
    priority: str  # IMMEDIATE, HIGH, MEDIUM, ROUTINE
    target_role: str  # DISTRICT_COLLECTOR, AUDITOR, MOSPI_ADMIN, IMPLEMENTING_AGENCY
    title: str
    description: str
    trigger_source: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RemedialPlanResult:
    """Structured checklist + flattened text for AIRiskAssessment.recommended_action."""

    recommended_action: str
    remedial_actions: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class RemedialActionGenerator:
    """Maps active anomaly indicators and governance hits to concrete next steps."""

    def generate(
        self,
        project: Mapping[str, Any],
        detection_bundle: Mapping[str, Any],
        score_result: RiskScoreResult,
    ) -> RemedialPlanResult:
        cost_res = detection_bundle.get("cost_anomaly", {}) or {}
        delay_res = detection_bundle.get("delay_prediction", {}) or {}
        dup_res = detection_bundle.get("duplicate_detection", {}) or {}
        pay_res = detection_bundle.get("payment_anomaly", {}) or {}

        actions_by_code: Dict[str, RemedialActionItem] = {}

        def _add(item: RemedialActionItem) -> None:
            item.description = sanitize_advisory_text(item.description)
            existing = actions_by_code.get(item.action_code)
            if existing is None or PRIORITY_ORDER[item.priority] < PRIORITY_ORDER[existing.priority]:
                actions_by_code[item.action_code] = item

        category = str(project.get("category") or "OTHER").strip().upper()
        convergent_db = CONVERGENT_SCHEME_BY_CATEGORY.get(category, CONVERGENT_SCHEME_BY_CATEGORY["OTHER"])
        status_upper = str(project.get("status") or "").strip().upper()

        # 1. Duplicate / spatial overlap actions
        if _to_bool(dup_res.get("duplicate_found"), False):
            alert_level = str(dup_res.get("alert_level") or "MODERATE_OVERLAP_ALERT").upper()
            matches = dup_res.get("matches") or []
            ref_info = ""
            if matches:
                top_m = matches[0]
                ref_info = f" (compare with {top_m.get('project_code', 'nearby asset')} at {_to_float(top_m.get('distance_meters'), 0.0):.1f}m)"

            _add(
                RemedialActionItem(
                    action_code="CROSS_REF_DUPLICATE_SCHEMES",
                    priority="IMMEDIATE" if alert_level == "CRITICAL_DUPLICATE_WARNING" else "HIGH",
                    target_role="DISTRICT_COLLECTOR",
                    title="Verify Non-Duplication & Cross-Reference Convergent Schemes",
                    description=(
                        f"Cross-reference site coordinates with existing MPLADS records{ref_info} and "
                        f"{convergent_db} to confirm non-duplication before administrative sanction or fund release."
                    ),
                    trigger_source=alert_level,
                )
            )

        # 2. Stagnant progress / spend-vs-progress divergence -> field inspection + hold tranche
        is_stagnant = _to_bool(delay_res.get("is_stagnant"), False)
        has_div = _to_bool(cost_res.get("has_progress_divergence"), False)
        milestone_skip = _to_bool(pay_res.get("milestone_skipping_flag"), False)

        if is_stagnant or has_div or milestone_skip:
            _add(
                RemedialActionItem(
                    action_code="DEPLOY_GEOTAGGED_FIELD_INSPECTION",
                    priority="IMMEDIATE" if (is_stagnant or milestone_skip) else "HIGH",
                    target_role="DISTRICT_COLLECTOR",
                    title="Deploy Geotagged Field Inspection Team",
                    description=(
                        "Deploy field inspection team with geotagged photo verification (enforcing 200m "
                        "anti-spoofing coordinate tolerance) to verify ground physical milestones."
                    ),
                    trigger_source="STAGNANT_PROGRESS" if is_stagnant else "PROGRESS_DIVERGENCE",
                )
            )

        if has_div or milestone_skip or is_stagnant:
            _add(
                RemedialActionItem(
                    action_code="HOLD_TRANCHE_PENDING_UC",
                    priority="IMMEDIATE" if (milestone_skip or (is_stagnant and has_div)) else "HIGH",
                    target_role="DISTRICT_COLLECTOR",
                    title="Hold Subsequent Financial Tranche Pending UC",
                    description=(
                        "Hold subsequent financial tranche pending verified Utilization Certificate (UC) "
                        "and reconciled milestone completion evidence."
                    ),
                    trigger_source="MILESTONE_SKIPPING_PAYMENT" if milestone_skip else "EXPENDITURE_DIVERGENCE",
                )
            )

        # 3. Cost / SOR inflation actions
        if _to_bool(cost_res.get("is_sor_inflated"), False) or _to_bool(cost_res.get("cost_anomaly_flag"), False):
            if _to_bool(cost_res.get("is_sor_inflated"), False):
                sor_dev = _to_float(cost_res.get("sor_deviation_pct"), 0.0)
                _add(
                    RemedialActionItem(
                        action_code="AUDIT_BOQ_AGAINST_SOR",
                        priority="IMMEDIATE" if sor_dev >= 100.0 else "HIGH",
                        target_role="AUDITOR",
                        title="Audit Technical Estimate Against Regional SOR",
                        description=(
                            f"Conduct technical scrutiny of Bill of Quantities (BoQ) against district "
                            f"Schedule of Rates (SOR) norms (current estimate variance: +{sor_dev:.1f}%)."
                        ),
                        trigger_source="SOR_COST_INFLATION",
                    )
                )
            elif not has_div:
                _add(
                    RemedialActionItem(
                        action_code="REVIEW_MULTIVARIATE_COST_PROFILE",
                        priority="MEDIUM",
                        target_role="AUDITOR",
                        title="Review Unit Cost & Duration Benchmark",
                        description=(
                            "Review project cost-to-duration assumptions and material rate breakdown with "
                            "district engineering cell."
                        ),
                        trigger_source="ISOLATION_FOREST_OUTLIER",
                    )
                )

        # 4. Payment pattern anomalies
        if _to_bool(pay_res.get("march_rush_flag"), False):
            _add(
                RemedialActionItem(
                    action_code="AUDIT_MARCH_RUSH_DISBURSEMENT",
                    priority="HIGH",
                    target_role="AUDITOR",
                    title="Audit Fiscal Year-End Tranche Releases",
                    description=(
                        "Inspect March fiscal year-end disbursements against actual physical site "
                        "measurement books and bank scroll entries."
                    ),
                    trigger_source="MARCH_RUSH_SPENDING",
                )
            )

        if _to_bool(pay_res.get("unverified_vendor_burst_flag"), False):
            _add(
                RemedialActionItem(
                    action_code="VERIFY_VENDOR_AND_TRANCHE_CADENCE",
                    priority="HIGH",
                    target_role="AUDITOR",
                    title="Verify Vendor Credentials & Tranche Approvals",
                    description=(
                        "Verify implementing vendor registration, bank mandate KYC, and authorization "
                        "memos for rapid multi-tranche disbursements."
                    ),
                    trigger_source="UNVERIFIED_VENDOR_BURST",
                )
            )

        if _to_bool(pay_res.get("over_disbursed_flag"), False):
            _add(
                RemedialActionItem(
                    action_code="RECONCILE_OVER_DISBURSEMENT",
                    priority="IMMEDIATE",
                    target_role="MOSPI_ADMIN",
                    title="Reconcile Over-Disbursement Against Sanctioned Cap",
                    description=(
                        "Freeze additional payouts and reconcile cumulative tranche releases against the "
                        "approved Administrative & Financial Sanction (AS & FS) ceiling."
                    ),
                    trigger_source="OVER_DISBURSEMENT",
                )
            )

        # 5. Delay risk (when not already covered by stagnation)
        delay_level = str(delay_res.get("risk_level") or "LOW").upper()
        if not is_stagnant and status_upper != "COMPLETED" and delay_level in {"HIGH", "CRITICAL"}:
            _add(
                RemedialActionItem(
                    action_code="ESTABLISH_MILESTONE_RECOVERY_PLAN",
                    priority="HIGH" if delay_level == "CRITICAL" else "MEDIUM",
                    target_role="IMPLEMENTING_AGENCY",
                    title="Mandate Milestone Recovery Schedule",
                    description=(
                        "Require implementing agency to submit a revised milestone recovery schedule "
                        "and schedule fortnightly District Nodal Officer progress reviews."
                    ),
                    trigger_source=f"DELAY_RISK_{delay_level}",
                )
            )

        # 6. Governance rule hits
        for hit in score_result.governance_hits:
            rule_code = str(hit.get("rule_code") or "")
            if rule_code == "UNSANCTIONED_EXPENDITURE":
                _add(
                    RemedialActionItem(
                        action_code="VERIFY_SANCTION_AUTHORIZATION",
                        priority="IMMEDIATE",
                        target_role="DISTRICT_COLLECTOR",
                        title="Verify Sanction Order Before Further Expenditure",
                        description=(
                            "Verify Administrative & Financial Sanction (AS & FS) order and suspend "
                            "expenditure booking until sanction record is formally regularized."
                        ),
                        trigger_source=rule_code,
                    )
                )
            elif rule_code == "GEO_BOUNDARY_OUTLIER":
                _add(
                    RemedialActionItem(
                        action_code="VALIDATE_SITE_GPS_COORDINATES",
                        priority="HIGH",
                        target_role="DISTRICT_COLLECTOR",
                        title="Re-Verify Registered GPS Site Coordinates",
                        description=(
                            "Re-capture and validate site latitude/longitude coordinates within the "
                            "target district and parliamentary constituency boundary."
                        ),
                        trigger_source=rule_code,
                    )
                )
            elif rule_code == "MISSING_AGENCY_IN_EXECUTION":
                _add(
                    RemedialActionItem(
                        action_code="ASSIGN_IMPLEMENTING_AGENCY",
                        priority="MEDIUM",
                        target_role="DISTRICT_COLLECTOR",
                        title="Assign Accredited Implementing Agency",
                        description=(
                            "Link an accredited Implementing Agency to the active work record prior "
                            "to logging physical milestones or releasing tranches."
                        ),
                        trigger_source=rule_code,
                    )
                )
            elif rule_code == "STALLED_WORK_STATUS":
                _add(
                    RemedialActionItem(
                        action_code="RESOLVE_STALLED_WORK_BOTTLENECKS",
                        priority="HIGH",
                        target_role="DISTRICT_COLLECTOR",
                        title="Conduct Stalled Work Bottleneck Review",
                        description=(
                            "Convene District Nodal Officer and agency review to resolve execution "
                            "bottlenecks and issue formal resumption or re-tendering directives."
                        ),
                        trigger_source=rule_code,
                    )
                )
            elif rule_code == "LOW_EFFICIENCY_AGENCY":
                _add(
                    RemedialActionItem(
                        action_code="INCREASE_AGENCY_SUPERVISION",
                        priority="MEDIUM",
                        target_role="DISTRICT_COLLECTOR",
                        title="Increase Milestone Supervision for Low-Rated Agency",
                        description=(
                            "Enforce bi-weekly milestone tracking and pre-disbursement physical "
                            "verification due to elevated historical agency delay patterns."
                        ),
                        trigger_source=rule_code,
                    )
                )

        # 7. Fallback / routine posture
        if not actions_by_code:
            if score_result.risk_level == "MEDIUM":
                _add(
                    RemedialActionItem(
                        action_code="PERIODIC_DESK_REVIEW",
                        priority="MEDIUM",
                        target_role="DISTRICT_COLLECTOR",
                        title="Schedule Periodic Milestone & Cost Review",
                        description=(
                            "Include project in periodic district review meeting and verify next "
                            "milestone progress update on schedule."
                        ),
                        trigger_source="MEDIUM_RISK_TIER",
                    )
                )
            else:
                _add(
                    RemedialActionItem(
                        action_code="ROUTINE_MONITORING",
                        priority="ROUTINE",
                        target_role="IMPLEMENTING_AGENCY",
                        title="Continue Routine Monitoring & Standard Inspections",
                        description=(
                            "Maintain standard quarterly milestone reporting and routine geotagged "
                            "inspection schedule."
                        ),
                        trigger_source="LOW_RISK_TIER",
                    )
                )

        ordered = sorted(
            actions_by_code.values(),
            key=lambda a: (PRIORITY_ORDER.get(a.priority, 99), a.action_code),
        )
        recommended_action_text = " | ".join(
            f"[{item.priority}] {item.description}" for item in ordered
        )

        return RemedialPlanResult(
            recommended_action=recommended_action_text,
            remedial_actions=[item.to_dict() for item in ordered],
        )
