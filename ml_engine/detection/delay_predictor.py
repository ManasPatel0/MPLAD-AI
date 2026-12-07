"""Subtask 3.2: Timeline & Project Delay Predictor.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Provides:
- Regression pipeline predicting delay days beyond target completion date
- Classification pipeline predicting delay risk probability
- Stagnant work detection (elapsed time > 70% with < 20% physical progress)
- Top contributing factors formatted for API & XAI consumers
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split

from ml_engine.detection.cost_anomaly import CATEGORY_MAP

DELAY_FEATURE_COLUMNS = [
    "category_encoded",
    "estimated_cost_log",
    "target_duration_days",
    "avg_historical_delay_days",
    "efficiency_rating",
    "monsoon_overlap_months",
    "starts_in_monsoon",
    "is_priority_quota",
    "sanction_latency_days",
    "contractor_concentration_index",
]

FACTOR_LABELS: Dict[str, str] = {
    "avg_historical_delay_days": "Agency Historical Delay Average",
    "efficiency_rating": "Implementing Agency Efficiency Rating",
    "estimated_cost_log": "Project Financial Scale",
    "target_duration_days": "Planned Execution Duration",
    "monsoon_overlap_months": "Monsoon Season Overlap",
    "starts_in_monsoon": "Monsoon Start Window",
    "sanction_latency_days": "Administrative Sanction Latency",
    "contractor_concentration_index": "District Contractor Concentration",
    "is_priority_quota": "SC/ST Statutory Priority Mandate",
    "category_encoded": "Project Sector Complexity",
}


@dataclass
class DelayPredictionResult:
    """Structured delay risk prediction matching /api/v1/ai/predict-delay."""

    predicted_delay_days: float
    delay_probability: float
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    is_stagnant: bool
    time_elapsed_ratio: float
    physical_progress_pct: float
    top_contributing_factors: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _series_or_default(df: pd.DataFrame, col: str, default: Any) -> pd.Series:
    if col in df.columns:
        return df[col]
    return pd.Series(default, index=df.index)


def _parse_mixed_dates(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    iso_mask = series.astype(str).str.strip().str.match(r"^\d{4}[-/]")
    iso_parsed = pd.to_datetime(series.where(iso_mask), errors="coerce", format="mixed", dayfirst=False)
    dayfirst_parsed = pd.to_datetime(series.where(~iso_mask), errors="coerce", format="mixed", dayfirst=True)
    return iso_parsed.combine_first(dayfirst_parsed)


def _compute_monsoon_overlap(sanc_ts: pd.Timestamp, target_ts: pd.Timestamp) -> int:
    if pd.isna(sanc_ts) or pd.isna(target_ts) or target_ts < sanc_ts:
        return 0
    months = pd.date_range(
        start=sanc_ts.to_period("M").to_timestamp(),
        end=target_ts.to_period("M").to_timestamp(),
        freq="MS",
    )
    return int(sum(1 for m in months if m.month in {6, 7, 8, 9}))


class DelayPredictor:
    """Predicts project delay days, delay probability, and stagnant execution risk."""

    def __init__(
        self,
        delay_threshold_days: float = 14.0,
        stagnant_elapsed_threshold: float = 0.70,
        stagnant_progress_threshold: float = 20.0,
        random_state: int = 42,
    ) -> None:
        self.delay_threshold_days = delay_threshold_days
        self.stagnant_elapsed_threshold = stagnant_elapsed_threshold
        self.stagnant_progress_threshold = stagnant_progress_threshold
        self.random_state = random_state

        self.regressor_: Any = None
        self.classifier_: Optional[HistGradientBoostingClassifier] = None
        self.importance_model_: Optional[RandomForestRegressor] = None
        self.feature_importances_: Dict[str, float] = {}
        self.metrics_: Dict[str, Any] = {}
        self.is_fitted_: bool = False

    def _prepare_features(self, df: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=df.index)

        cats = _series_or_default(df, "category", "OTHER").fillna("OTHER").astype(str).str.upper()
        if "category_encoded" in df.columns:
            out["category_encoded"] = pd.to_numeric(df["category_encoded"], errors="coerce").fillna(
                cats.map(CATEGORY_MAP).fillna(7)
            )
        else:
            out["category_encoded"] = cats.map(CATEGORY_MAP).fillna(7).astype(float)

        est_cost = pd.to_numeric(_series_or_default(df, "estimated_cost", 2500000.0), errors="coerce").fillna(2500000.0).clip(lower=1.0)
        if "estimated_cost_log" in df.columns:
            out["estimated_cost_log"] = pd.to_numeric(df["estimated_cost_log"], errors="coerce").fillna(np.log10(est_cost))
        else:
            out["estimated_cost_log"] = np.log10(est_cost)

        rec_date = _parse_mixed_dates(_series_or_default(df, "recommendation_date", pd.NaT))
        sanc_date = _parse_mixed_dates(_series_or_default(df, "sanction_date", pd.NaT)).fillna(rec_date)
        target_date = _parse_mixed_dates(_series_or_default(df, "target_completion_date", pd.NaT))

        if "target_duration_days" in df.columns:
            out["target_duration_days"] = pd.to_numeric(df["target_duration_days"], errors="coerce").fillna(270.0).clip(lower=1.0)
        else:
            planned = (target_date - sanc_date).dt.days
            out["target_duration_days"] = pd.to_numeric(planned, errors="coerce").fillna(270.0).clip(lower=1.0)

        out["avg_historical_delay_days"] = pd.to_numeric(
            _series_or_default(df, "avg_historical_delay_days", 15.0), errors="coerce"
        ).fillna(15.0)
        out["efficiency_rating"] = pd.to_numeric(_series_or_default(df, "efficiency_rating", 3.5), errors="coerce").fillna(3.5)

        if "monsoon_overlap_months" in df.columns:
            out["monsoon_overlap_months"] = pd.to_numeric(df["monsoon_overlap_months"], errors="coerce").fillna(1.0)
        else:
            out["monsoon_overlap_months"] = [
                float(_compute_monsoon_overlap(s, t)) for s, t in zip(sanc_date, target_date)
            ]

        if "starts_in_monsoon" in df.columns:
            out["starts_in_monsoon"] = pd.to_numeric(df["starts_in_monsoon"], errors="coerce").fillna(0.0)
        else:
            out["starts_in_monsoon"] = sanc_date.dt.month.isin({6, 7, 8, 9}).fillna(False).astype(float)

        if "is_priority_quota" in df.columns:
            out["is_priority_quota"] = pd.to_numeric(df["is_priority_quota"], errors="coerce").fillna(0.0)
        else:
            quota = _series_or_default(df, "priority_quota", "GENERAL").fillna("GENERAL").astype(str).str.upper()
            out["is_priority_quota"] = quota.isin({"SC_MANDATE", "ST_MANDATE"}).astype(float)

        if "sanction_latency_days" in df.columns:
            out["sanction_latency_days"] = pd.to_numeric(df["sanction_latency_days"], errors="coerce").fillna(30.0)
        else:
            lat = (sanc_date - rec_date).dt.days
            out["sanction_latency_days"] = pd.to_numeric(lat, errors="coerce").fillna(30.0).clip(lower=0.0)

        out["contractor_concentration_index"] = pd.to_numeric(
            _series_or_default(df, "contractor_concentration_index", 0.25), errors="coerce"
        ).fillna(0.25)

        return out[DELAY_FEATURE_COLUMNS]

    def fit(self, df: pd.DataFrame) -> "DelayPredictor":
        """Train and evaluate delay regressor and delay probability classifier."""
        if df.empty:
            raise ValueError("Cannot fit DelayPredictor on an empty DataFrame.")

        # Prefer completed projects with observed actual_completion_date for true delay supervision
        if "status" in df.columns and (df["status"] == "COMPLETED").sum() >= 50:
            train_df = df[df["status"] == "COMPLETED"].copy()
        else:
            train_df = df.copy()

        train_df = train_df[pd.to_numeric(train_df.get("delay_days"), errors="coerce").notna()].copy()
        if len(train_df) < 20:
            raise ValueError("Insufficient labeled delay_days rows to train DelayPredictor.")

        X = self._prepare_features(train_df)
        y = pd.to_numeric(train_df["delay_days"], errors="coerce").astype(float)
        y_cls = (y > self.delay_threshold_days).astype(int)

        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=0.2, random_state=self.random_state
        )

        candidates: Dict[str, Any] = {
            "HistGradientBoostingRegressor": HistGradientBoostingRegressor(
                loss="absolute_error",
                max_depth=6,
                max_iter=150,
                learning_rate=0.06,
                min_samples_leaf=10,
                random_state=self.random_state,
            ),
            "RandomForestRegressor": RandomForestRegressor(
                n_estimators=200,
                max_depth=10,
                min_samples_split=8,
                random_state=self.random_state,
                n_jobs=-1,
            ),
        }

        try:
            from xgboost import XGBRegressor  # type: ignore

            candidates["XGBRegressor"] = XGBRegressor(
                n_estimators=150,
                max_depth=5,
                learning_rate=0.05,
                subsample=0.85,
                random_state=self.random_state,
                verbosity=0,
            )
        except ImportError:
            pass

        best_name = ""
        best_mae = float("inf")
        best_metrics: Dict[str, float] = {}

        for name, model in candidates.items():
            model.fit(X_train, y_train)
            preds = model.predict(X_val)
            mae = float(mean_absolute_error(y_val, preds))
            rmse = float(root_mean_squared_error(y_val, preds))
            r2 = float(r2_score(y_val, preds))
            if mae < best_mae:
                best_mae = mae
                best_name = name
                best_metrics = {"mae": round(mae, 3), "rmse": round(rmse, 3), "r2": round(r2, 4)}

        # Refit winning regressor and RandomForest for stable feature importance attribution
        self.regressor_ = candidates[best_name]
        self.regressor_.fit(X, y)

        self.importance_model_ = candidates["RandomForestRegressor"]
        if best_name != "RandomForestRegressor":
            self.importance_model_.fit(X, y)
        importances = self.importance_model_.feature_importances_
        self.feature_importances_ = {
            col: round(float(imp), 4) for col, imp in zip(DELAY_FEATURE_COLUMNS, importances)
        }

        self.classifier_ = HistGradientBoostingClassifier(
            max_depth=6,
            max_iter=120,
            learning_rate=0.06,
            random_state=self.random_state,
        )
        self.classifier_.fit(X, y_cls)

        self.metrics_ = {
            "best_model": best_name,
            "train_rows": len(train_df),
            **best_metrics,
        }
        self.is_fitted_ = True
        return self

    def _top_factors(self, feature_row: pd.Series, is_stagnant: bool) -> List[Dict[str, str]]:
        factors: List[Dict[str, str]] = []
        if is_stagnant:
            factors.append({"factor": "Stagnant Execution (Time >70% & Progress <20%)", "impact": "Critical"})

        avg_delay = float(feature_row["avg_historical_delay_days"])
        eff = float(feature_row["efficiency_rating"])
        cost_log = float(feature_row["estimated_cost_log"])
        monsoon = float(feature_row["monsoon_overlap_months"])
        latency = float(feature_row["sanction_latency_days"])

        if avg_delay >= 25.0:
            factors.append({"factor": FACTOR_LABELS["avg_historical_delay_days"], "impact": "High"})
        elif avg_delay >= 15.0:
            factors.append({"factor": FACTOR_LABELS["avg_historical_delay_days"], "impact": "Medium"})

        if eff <= 3.2:
            factors.append({"factor": FACTOR_LABELS["efficiency_rating"], "impact": "High"})

        if cost_log >= 6.6:  # >= ~40 Lakhs
            factors.append({"factor": "Project Scale (>40 Lakhs)", "impact": "Medium"})

        if monsoon >= 2.0:
            factors.append({"factor": FACTOR_LABELS["monsoon_overlap_months"], "impact": "Medium"})

        if latency >= 45.0:
            factors.append({"factor": FACTOR_LABELS["sanction_latency_days"], "impact": "Medium"})

        if not factors:
            # Fall back to top globally important model features
            ranked = sorted(self.feature_importances_.items(), key=lambda kv: kv[1], reverse=True)[:3]
            for feat, imp in ranked:
                impact = "High" if imp >= 0.20 else "Medium"
                factors.append({"factor": FACTOR_LABELS.get(feat, feat), "impact": impact})

        return factors[:4]

    def predict_one(self, record: Mapping[str, Any]) -> DelayPredictionResult:
        """Predict delay days, probability, risk tier, and stagnation for a single project."""
        if not self.is_fitted_:
            raise RuntimeError("DelayPredictor must be fitted before calling predict_one.")
        return self.predict_df(pd.DataFrame([dict(record)]))[0]

    def predict_df(self, df: pd.DataFrame) -> List[DelayPredictionResult]:
        """Batch-predict delay risk for a DataFrame of projects."""
        if not self.is_fitted_ or self.regressor_ is None or self.classifier_ is None:
            raise RuntimeError("DelayPredictor must be fitted before calling predict_df.")
        if df.empty:
            return []

        X = self._prepare_features(df)
        pred_days = self.regressor_.predict(X)
        pred_probs = self.classifier_.predict_proba(X)[:, 1]

        status_series = _series_or_default(df, "status", "IN_PROGRESS").fillna("IN_PROGRESS").astype(str).str.upper()

        if "physical_progress_pct" in df.columns:
            raw_prog = pd.to_numeric(df["physical_progress_pct"], errors="coerce")
            prog_fallback = pd.Series(np.where(status_series == "COMPLETED", 100.0, 0.0), index=df.index)
            progress_series = raw_prog.fillna(prog_fallback).clip(0.0, 100.0)
        else:
            progress_series = pd.Series(np.where(status_series == "COMPLETED", 100.0, 0.0), index=df.index)

        if "time_elapsed_ratio" in df.columns and df["time_elapsed_ratio"].notna().all():
            elapsed_series = pd.to_numeric(df["time_elapsed_ratio"], errors="coerce").fillna(0.0).clip(lower=0.0)
        else:
            rec_dt = _parse_mixed_dates(_series_or_default(df, "recommendation_date", pd.NaT))
            sanc_dt = _parse_mixed_dates(_series_or_default(df, "sanction_date", pd.NaT)).fillna(rec_dt)
            target_dt = _parse_mixed_dates(_series_or_default(df, "target_completion_date", pd.NaT))
            ref_dt = pd.Timestamp.today().normalize()
            planned_days = (target_dt - sanc_dt).dt.days.clip(lower=1)
            elapsed_days = (ref_dt - sanc_dt).dt.days.clip(lower=0)
            computed_elapsed = (elapsed_days / planned_days).fillna(0.0).clip(lower=0.0)
            if "time_elapsed_ratio" in df.columns:
                raw_elapsed = pd.to_numeric(df["time_elapsed_ratio"], errors="coerce")
                elapsed_series = raw_elapsed.fillna(computed_elapsed).clip(lower=0.0)
            else:
                elapsed_series = computed_elapsed

        results: List[DelayPredictionResult] = []
        for idx in range(len(df)):
            days = float(max(0.0, pred_days[idx]))
            prob = float(np.clip(pred_probs[idx], 0.0, 1.0))
            elapsed = float(elapsed_series.iloc[idx])
            progress = float(progress_series.iloc[idx])
            proj_status = str(status_series.iloc[idx])

            # Stagnation only applies to active execution states, not unstarted PROPOSED or finished works
            active_for_stagnation = proj_status not in {"PROPOSED", "COMPLETED", "REJECTED"}
            is_stagnant = (
                active_for_stagnation
                and (elapsed > self.stagnant_elapsed_threshold)
                and (progress < self.stagnant_progress_threshold)
            )
            if is_stagnant:
                prob = max(prob, 0.85 if elapsed > 1.0 else 0.78)
                days = max(days, 45.0)

            if prob >= 0.85 or days >= 60.0:
                risk_level = "CRITICAL"
            elif prob >= 0.60 or days >= 30.0:
                risk_level = "HIGH"
            elif prob >= 0.30 or days >= 14.0:
                risk_level = "MEDIUM"
            else:
                risk_level = "LOW"

            factors = self._top_factors(X.iloc[idx], is_stagnant=is_stagnant)
            results.append(
                DelayPredictionResult(
                    predicted_delay_days=round(days, 1),
                    delay_probability=round(prob, 3),
                    risk_level=risk_level,
                    is_stagnant=bool(is_stagnant),
                    time_elapsed_ratio=round(elapsed, 4),
                    physical_progress_pct=round(progress, 2),
                    top_contributing_factors=factors,
                )
            )

        return results
