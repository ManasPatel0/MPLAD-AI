"""Member 4: Risk Scoring Engine & Explainable AI (XAI) Package for MPLAD-AI."""

from ml_engine.risk_engine.explainer import (
    DESIGN_PRINCIPLE_7_NOTICE,
    EvidenceItem,
    RiskExplainer,
    XAIExplanationResult,
    contains_accusatory_language,
    sanitize_advisory_text,
)
from ml_engine.risk_engine.feedback import (
    CANONICAL_OUTCOMES,
    FeedbackLoopManager,
    FeedbackRecord,
    normalize_feedback_outcome,
)
from ml_engine.risk_engine.remedial import (
    RemedialActionGenerator,
    RemedialActionItem,
    RemedialPlanResult,
)
from ml_engine.risk_engine.scoring import (
    GovernanceRuleHit,
    HybridRiskScorer,
    RiskScoreResult,
    RiskTierInfo,
    RiskWeightsConfig,
    classify_risk_tier,
)
from ml_engine.risk_engine.service import (
    RiskEngineService,
    assess_project_risk,
    assess_projects_batch,
    build_orm_assessment_payload,
    clear_risk_engine_cache,
    get_feedback_summary,
    get_risk_engine_service,
    recalibrate_risk_engine,
    submit_reviewer_feedback,
    summarize_batch_assessments,
)

__all__ = [
    "CANONICAL_OUTCOMES",
    "DESIGN_PRINCIPLE_7_NOTICE",
    "EvidenceItem",
    "FeedbackLoopManager",
    "FeedbackRecord",
    "GovernanceRuleHit",
    "HybridRiskScorer",
    "RemedialActionGenerator",
    "RemedialActionItem",
    "RemedialPlanResult",
    "RiskEngineService",
    "RiskExplainer",
    "RiskScoreResult",
    "RiskTierInfo",
    "RiskWeightsConfig",
    "XAIExplanationResult",
    "assess_project_risk",
    "assess_projects_batch",
    "build_orm_assessment_payload",
    "classify_risk_tier",
    "clear_risk_engine_cache",
    "contains_accusatory_language",
    "get_feedback_summary",
    "get_risk_engine_service",
    "normalize_feedback_outcome",
    "recalibrate_risk_engine",
    "sanitize_advisory_text",
    "submit_reviewer_feedback",
    "summarize_batch_assessments",
]
