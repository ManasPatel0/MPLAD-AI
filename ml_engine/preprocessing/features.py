"""Subtask 2.3: Domain-Specific Feature Engineering for MPLAD-AI.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Computes analytical features for anomaly detection & delay prediction:
- expenditure_to_progress_ratio
- time_elapsed_ratio
- expenditure_velocity (INR / month)
- contractor_concentration_index (district-level agency share)
- estimated_cost_log, target_duration_days, sanction_latency_days, cost_to_duration_ratio, delay_days
"""

from __future__ import annotations

from typing import Any, Optional

import numpy as np
import pandas as pd

from ml_engine.preprocessing.cleaning import normalize_date_series


class FeatureEngineer:
    """Computes domain-specific MPLADS analytical features."""

    def __init__(self, reference_date: Optional[pd.Timestamp] = None) -> None:
        self.reference_date = reference_date or pd.Timestamp.today().normalize()

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add domain-specific engineered features to a cleaned/merged MPLADS DataFrame."""
        if df.empty:
            return df.copy()

        out = df.copy()
        ref = self.reference_date

        # Ensure numeric types
        def _col(name: str, default: Any) -> pd.Series:
            return out[name] if name in out.columns else pd.Series(default, index=out.index)

        est_cost = pd.to_numeric(_col("estimated_cost", 0.0), errors="coerce").fillna(0.0)
        sanc_cost = pd.to_numeric(_col("sanctioned_cost", est_cost), errors="coerce").fillna(0.0)
        expenditure = pd.to_numeric(_col("actual_expenditure", 0.0), errors="coerce").fillna(0.0)
        progress_pct = pd.to_numeric(_col("physical_progress_pct", 0.0), errors="coerce").fillna(0.0).clip(0.0, 100.0)

        # Ensure datetime types (handling mixed ISO YYYY-MM-DD & Indian DD/MM/YYYY formats)
        rec_date = normalize_date_series(_col("recommendation_date", pd.NaT))
        sanc_date = normalize_date_series(_col("sanction_date", pd.NaT)).fillna(rec_date)
        target_date = normalize_date_series(_col("target_completion_date", pd.NaT))
        actual_date = normalize_date_series(_col("actual_completion_date", pd.NaT))

        # 1. expenditure_to_progress_ratio: Cumulative Expenditure / Physical Progress %
        # Normalized by sanctioned_cost so ratio ~ 1.0 means expenditure % matches progress %
        expenditure_pct = np.where(sanc_cost > 0, (expenditure / sanc_cost) * 100.0, 0.0)
        out["expenditure_pct"] = np.round(expenditure_pct, 2)
        out["expenditure_to_progress_ratio"] = np.where(
            progress_pct > 0,
            np.round(expenditure_pct / progress_pct, 4),
            np.where(expenditure > 0, 99.0, 0.0),
        )

        # 2. time_elapsed_ratio: (Current Date - Sanction Date) / (Target Date - Sanction Date)
        planned_days = (target_date - sanc_date).dt.days.clip(lower=1).fillna(270)
        elapsed_days = (ref - sanc_date).dt.days.clip(lower=0).fillna(0)
        out["target_duration_days"] = planned_days.astype(int)
        out["time_elapsed_ratio"] = np.round(elapsed_days / planned_days, 4)

        # 3. expenditure_velocity: Average monthly spend rate (INR / month)
        months_elapsed = np.maximum(1.0, elapsed_days / 30.44)
        out["expenditure_velocity"] = np.round(expenditure / months_elapsed, 2)

        # 4. contractor_concentration_index: Proportion of district works assigned to a single agency
        if "district_name" in out.columns and "agency_code" in out.columns:
            dist_total = out.groupby("district_name")["project_code"].transform("count").clip(lower=1)
            ag_dist_count = out.groupby(["district_name", "agency_code"])["project_code"].transform("count")
            out["contractor_concentration_index"] = np.round(
                np.where(out["agency_code"].notna(), ag_dist_count / dist_total, 0.0), 4
            )
        else:
            out["contractor_concentration_index"] = 0.0

        # 5. Additional ML_SPECIFICATION.md features for Member 3
        out["estimated_cost_log"] = np.round(np.log10(np.maximum(1.0, est_cost)), 4)
        out["sanction_latency_days"] = (sanc_date - rec_date).dt.days.clip(lower=0).fillna(0).astype(int)
        out["cost_to_duration_ratio"] = np.round(est_cost / planned_days, 2)

        # Delay days (target label for Delay Regressor)
        completed_delay = (actual_date - target_date).dt.days
        ongoing_overdue = np.where(ref > target_date, (ref - target_date).dt.days, 0)
        out["delay_days"] = np.where(actual_date.notna(), completed_delay, ongoing_overdue).astype(float)

        return out
