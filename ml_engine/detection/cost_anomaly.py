"""Subtask 3.1: Cost Anomaly & Schedule of Rates (SOR) Variance Detector.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Detects:
- Severe divergence between funds spent and physical progress on the ground
- Cost inflation exceeding regional Schedule of Rates (SOR) norms (> 35% default)
- Multivariate cost outliers via Scikit-learn Isolation Forest
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

CATEGORY_MAP: Dict[str, int] = {
    "DRINKING_WATER": 0,
    "EDUCATION": 1,
    "PUBLIC_HEALTH": 2,
    "SANITATION": 3,
    "ROADS_BRIDGES": 4,
    "IRRIGATION": 5,
    "COMMUNITY_INFRASTRUCTURE": 6,
    "OTHER": 7,
}

DEFAULT_CATEGORY_SOR_INR: Dict[str, float] = {
    "DRINKING_WATER": 2500000.0,
    "EDUCATION": 3200000.0,
    "PUBLIC_HEALTH": 5500000.0,
    "SANITATION": 1800000.0,
    "ROADS_BRIDGES": 7500000.0,
    "IRRIGATION": 4800000.0,
    "COMMUNITY_INFRASTRUCTURE": 2200000.0,
    "OTHER": 2500000.0,
}

COST_FEATURE_COLUMNS = [
    "estimated_cost_log",
    "cost_to_duration_ratio",
    "sor_deviation_ratio",
    "expenditure_to_progress_ratio",
    "category_encoded",
]


@dataclass
class CostAnomalyResult:
    """Structured output for cost anomaly and SOR variance detection."""

    cost_anomaly_flag: bool
    cost_anomaly_score: float  # Normalized [0.0, 1.0] severity for Risk Engine
    isolation_forest_score: float
    sor_benchmark_cost: float
    sor_deviation_pct: float
    cost_variance_zscore: float
    expenditure_to_progress_ratio: float
    is_sor_inflated: bool
    has_progress_divergence: bool
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _series_or_default(df: pd.DataFrame, col: str, default: Any) -> pd.Series:
    if col in df.columns:
        return df[col]
    return pd.Series(default, index=df.index)


def _effective_progress_series(df: pd.DataFrame) -> pd.Series:
    """Resolve physical_progress_pct, defaulting COMPLETED projects with omitted progress to 100%."""
    status_s = _series_or_default(df, "status", "").fillna("").astype(str).str.strip().str.upper()
    if "physical_progress_pct" in df.columns:
        raw_prog = pd.to_numeric(df["physical_progress_pct"], errors="coerce")
        fallback = pd.Series(np.where(status_s == "COMPLETED", 100.0, 0.0), index=df.index)
        return raw_prog.fillna(fallback).clip(0.0, 100.0)
    return pd.Series(np.where(status_s == "COMPLETED", 100.0, 0.0), index=df.index)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


class CostAnomalyDetector:
    """Hybrid SOR benchmark + fund-progress divergence + Isolation Forest detector."""

    def __init__(
        self,
        sor_inflation_threshold_pct: float = 35.0,
        contamination: float = 0.05,
        isolation_score_threshold: float = -0.15,
        random_state: int = 42,
    ) -> None:
        self.sor_inflation_threshold_pct = sor_inflation_threshold_pct
        self.contamination = contamination
        self.isolation_score_threshold = isolation_score_threshold
        self.random_state = random_state

        self.category_sor_stats_: Dict[str, Dict[str, float]] = {}
        self.district_cost_factors_: Dict[str, float] = {}
        self.global_median_cost_: float = 2500000.0
        self.pipeline_: Optional[Pipeline] = None
        self.is_fitted_: bool = False

    def fit(self, df: pd.DataFrame) -> "CostAnomalyDetector":
        """Fit SOR category/district benchmarks and Isolation Forest outlier pipeline."""
        if df.empty:
            raise ValueError("Cannot fit CostAnomalyDetector on an empty DataFrame.")

        work = df.copy()
        work["category"] = _series_or_default(work, "category", "OTHER").fillna("OTHER").astype(str).str.upper()
        work["estimated_cost"] = pd.to_numeric(_series_or_default(work, "estimated_cost", 0.0), errors="coerce").fillna(0.0)

        valid_costs = work.loc[work["estimated_cost"] > 0, "estimated_cost"]
        self.global_median_cost_ = float(valid_costs.median()) if not valid_costs.empty else 2500000.0

        # 1. Category SOR norms (median, mean, std)
        self.category_sor_stats_ = {}
        for cat, grp in work.groupby("category"):
            costs = grp.loc[grp["estimated_cost"] > 0, "estimated_cost"]
            if costs.empty:
                med = DEFAULT_CATEGORY_SOR_INR.get(cat, self.global_median_cost_)
                mean_v, std_v = med, max(1.0, med * 0.2)
            else:
                med = float(costs.median())
                mean_v = float(costs.mean())
                std_v = float(costs.std(ddof=0))
                if std_v <= 1.0:
                    std_v = max(1.0, med * 0.2)
            self.category_sor_stats_[str(cat)] = {
                "median": med,
                "mean": mean_v,
                "std": std_v,
            }

        # 2. District cost factor relative to category median
        self.district_cost_factors_ = {}
        if "district_name" in work.columns:
            cat_med_series = work["category"].map(
                lambda c: self.category_sor_stats_.get(c, {}).get("median", self.global_median_cost_)
            )
            rel_ratio = work["estimated_cost"] / cat_med_series.replace(0.0, self.global_median_cost_)
            work["_rel_cost_ratio"] = rel_ratio
            for dist, grp in work.groupby("district_name"):
                if pd.notna(dist):
                    factor = float(np.clip(grp["_rel_cost_ratio"].median(), 0.85, 1.25))
                    self.district_cost_factors_[str(dist).strip().lower()] = factor

        # 3. Build feature matrix & fit Isolation Forest
        features = self._build_feature_matrix(work)
        self.pipeline_ = Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "isolation_forest",
                    IsolationForest(
                        contamination=self.contamination,
                        random_state=self.random_state,
                        n_estimators=150,
                    ),
                ),
            ]
        )
        self.pipeline_.fit(features[COST_FEATURE_COLUMNS])
        self.is_fitted_ = True
        return self

    def _sor_reference(self, category: str, district_name: Optional[str]) -> Dict[str, float]:
        cat_key = str(category or "OTHER").strip().upper()
        stats = self.category_sor_stats_.get(cat_key)
        if stats is None:
            fallback = DEFAULT_CATEGORY_SOR_INR.get(cat_key, self.global_median_cost_)
            stats = {"median": fallback, "mean": fallback, "std": max(1.0, fallback * 0.2)}

        dist_factor = 1.0
        if district_name:
            dist_factor = self.district_cost_factors_.get(str(district_name).strip().lower(), 1.0)

        benchmark = max(1.0, stats["median"] * dist_factor)
        return {
            "benchmark": benchmark,
            "mean": stats["mean"],
            "std": max(1.0, stats["std"]),
        }

    def _build_feature_matrix(self, df: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=df.index)

        raw_est = pd.to_numeric(_series_or_default(df, "estimated_cost", 0.0), errors="coerce").fillna(0.0)
        raw_sanc = pd.to_numeric(_series_or_default(df, "sanctioned_cost", raw_est), errors="coerce").fillna(raw_est)
        est_cost = np.where((raw_est <= 0) & (raw_sanc > 0), raw_sanc, raw_est)
        est_cost = pd.Series(est_cost, index=df.index).clip(lower=1.0)
        sanc_cost = pd.Series(np.where(raw_sanc > 0, raw_sanc, est_cost), index=df.index)
        expenditure = pd.to_numeric(_series_or_default(df, "actual_expenditure", 0.0), errors="coerce").fillna(0.0)
        progress = _effective_progress_series(df)
        planned_days = pd.to_numeric(_series_or_default(df, "target_duration_days", 270), errors="coerce").fillna(270).clip(lower=1.0)

        cats = df.get("category", pd.Series("OTHER", index=df.index)).fillna("OTHER").astype(str).str.upper()
        dists = (
            df["district_name"].fillna("").astype(str)
            if "district_name" in df.columns
            else pd.Series("", index=df.index)
        )

        benchmarks = np.array(
            [self._sor_reference(c, d)["benchmark"] for c, d in zip(cats, dists)],
            dtype=float,
        )

        if "estimated_cost_log" in df.columns:
            out["estimated_cost_log"] = pd.to_numeric(df["estimated_cost_log"], errors="coerce").fillna(
                np.log10(est_cost)
            )
        else:
            out["estimated_cost_log"] = np.log10(est_cost)

        if "cost_to_duration_ratio" in df.columns:
            out["cost_to_duration_ratio"] = pd.to_numeric(df["cost_to_duration_ratio"], errors="coerce").fillna(
                est_cost / planned_days
            )
        else:
            out["cost_to_duration_ratio"] = est_cost / planned_days

        out["sor_deviation_ratio"] = est_cost / np.maximum(1.0, benchmarks)

        if "expenditure_to_progress_ratio" in df.columns and df["expenditure_to_progress_ratio"].notna().all():
            out["expenditure_to_progress_ratio"] = pd.to_numeric(
                df["expenditure_to_progress_ratio"], errors="coerce"
            ).fillna(0.0)
        else:
            exp_pct = np.where(sanc_cost > 0, (expenditure / sanc_cost) * 100.0, 0.0)
            zero_prog_ratio = np.where(exp_pct >= 5.0, np.clip(exp_pct / 2.0, 1.0, 15.0), 0.0)
            out["expenditure_to_progress_ratio"] = np.where(
                progress > 0,
                exp_pct / progress,
                zero_prog_ratio,
            )

        if "category_encoded" in df.columns:
            out["category_encoded"] = pd.to_numeric(df["category_encoded"], errors="coerce").fillna(
                cats.map(CATEGORY_MAP).fillna(7)
            )
        else:
            out["category_encoded"] = cats.map(CATEGORY_MAP).fillna(7).astype(float)

        return out

    def predict_one(self, record: Mapping[str, Any]) -> CostAnomalyResult:
        """Evaluate a single project dictionary/Series for cost anomalies."""
        if not self.is_fitted_ or self.pipeline_ is None:
            raise RuntimeError("CostAnomalyDetector must be fitted before calling predict_one.")

        row_df = pd.DataFrame([dict(record)])
        return self.predict_df(row_df)[0]

    def predict_df(self, df: pd.DataFrame) -> List[CostAnomalyResult]:
        """Batch-evaluate a DataFrame of projects for cost anomalies."""
        if not self.is_fitted_ or self.pipeline_ is None:
            raise RuntimeError("CostAnomalyDetector must be fitted before calling predict_df.")
        if df.empty:
            return []

        features = self._build_feature_matrix(df)
        iso_scores = self.pipeline_.decision_function(features[COST_FEATURE_COLUMNS])

        raw_est_costs = pd.to_numeric(_series_or_default(df, "estimated_cost", 0.0), errors="coerce").fillna(0.0)
        raw_sanc_costs = pd.to_numeric(_series_or_default(df, "sanctioned_cost", raw_est_costs), errors="coerce").fillna(raw_est_costs)
        est_costs = pd.Series(np.where((raw_est_costs <= 0) & (raw_sanc_costs > 0), raw_sanc_costs, raw_est_costs), index=df.index)
        sanc_costs = raw_sanc_costs
        expenditures = pd.to_numeric(_series_or_default(df, "actual_expenditure", 0.0), errors="coerce").fillna(0.0)
        progresses = _effective_progress_series(df)
        cats = df.get("category", pd.Series("OTHER", index=df.index)).fillna("OTHER").astype(str).str.upper()
        dists = (
            df["district_name"].fillna("").astype(str)
            if "district_name" in df.columns
            else pd.Series("", index=df.index)
        )

        results: List[CostAnomalyResult] = []
        for idx in range(len(df)):
            est_cost = float(est_costs.iloc[idx])
            sanc_cost = float(sanc_costs.iloc[idx]) if float(sanc_costs.iloc[idx]) > 0 else est_cost
            expenditure = float(expenditures.iloc[idx])
            progress = float(progresses.iloc[idx])
            cat = str(cats.iloc[idx])
            dist = str(dists.iloc[idx])

            ref = self._sor_reference(cat, dist)
            benchmark = ref["benchmark"]
            sor_dev_pct = ((est_cost - benchmark) / benchmark) * 100.0
            zscore = (est_cost - ref["mean"]) / ref["std"]

            exp_pct = (expenditure / sanc_cost) * 100.0 if sanc_cost > 0 else 0.0
            exp_to_prog = _safe_float(features["expenditure_to_progress_ratio"].iloc[idx], 0.0)
            iso_score = float(iso_scores[idx])

            is_sor_inflated = sor_dev_pct > self.sor_inflation_threshold_pct
            has_progress_divergence = (exp_pct >= 50.0 and progress < 25.0) or (
                exp_to_prog >= 2.5 and exp_pct >= 25.0
            )
            is_iso_outlier = iso_score < self.isolation_score_threshold

            reasons: List[str] = []
            if is_sor_inflated:
                reasons.append(
                    f"Estimated cost exceeds {cat} regional SOR norm by {sor_dev_pct:.1f}% "
                    f"(threshold: {self.sor_inflation_threshold_pct:.0f}%)."
                )
            if has_progress_divergence:
                reasons.append(
                    f"Severe expenditure-to-progress divergence: {exp_pct:.1f}% funds spent "
                    f"at {progress:.1f}% physical progress (ratio {exp_to_prog:.2f}x)."
                )
            if is_iso_outlier:
                reasons.append(
                    f"Multivariate Isolation Forest outlier detected (score: {iso_score:.3f})."
                )

            # Normalized [0, 1] composite cost severity score for Risk Engine
            sor_component = float(np.clip(max(0.0, sor_dev_pct) / 100.0, 0.0, 1.0))
            div_component = float(np.clip(max(0.0, exp_to_prog - 1.0) / 4.0, 0.0, 1.0)) if exp_pct >= 25.0 else 0.0
            iso_component = float(np.clip((-iso_score) / 0.35, 0.0, 1.0)) if iso_score < 0 else 0.0
            composite_score = float(
                np.clip(0.45 * sor_component + 0.35 * div_component + 0.20 * iso_component, 0.0, 1.0)
            )

            anomaly_flag = bool(is_sor_inflated or has_progress_divergence or is_iso_outlier)

            results.append(
                CostAnomalyResult(
                    cost_anomaly_flag=anomaly_flag,
                    cost_anomaly_score=round(composite_score, 4),
                    isolation_forest_score=round(iso_score, 4),
                    sor_benchmark_cost=round(benchmark, 2),
                    sor_deviation_pct=round(sor_dev_pct, 2),
                    cost_variance_zscore=round(zscore, 2),
                    expenditure_to_progress_ratio=round(exp_to_prog, 4),
                    is_sor_inflated=bool(is_sor_inflated),
                    has_progress_divergence=bool(has_progress_divergence),
                    reasons=reasons,
                )
            )

        return results
