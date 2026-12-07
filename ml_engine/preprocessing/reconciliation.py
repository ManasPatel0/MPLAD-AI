"""Subtask 2.2: Multi-Source Data Merging & Reconciliation for MPLAD-AI.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Joins:
- Project recommendations (core project metadata)
- Administrative sanctions
- Milestone physical progress percentages
- Implementing agency / contractor logs
- Payment tranche disbursements

Reconciles discrepancies between sanctioned_cost and cumulative tranche releases.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
import pandas as pd

from ml_engine.preprocessing.cleaning import normalize_date_series


@dataclass
class ReconciliationReport:
    """Summary of multi-source merge and financial reconciliation."""

    total_projects: int = 0
    matched_sanctions: int = 0
    matched_milestones: int = 0
    matched_agencies: int = 0
    matched_payments: int = 0
    over_disbursed_count: int = 0
    unmatched_expenditure_count: int = 0


class MultiSourceReconciler:
    """Merges heterogeneous MPLADS tables on project_code and reconciles financial tranches."""

    def __init__(self, tolerance_inr: float = 1.0) -> None:
        self.tolerance_inr = tolerance_inr

    def merge_and_reconcile(
        self,
        projects_df: pd.DataFrame,
        sanctions_df: Optional[pd.DataFrame] = None,
        milestones_df: Optional[pd.DataFrame] = None,
        agencies_df: Optional[pd.DataFrame] = None,
        payments_df: Optional[pd.DataFrame] = None,
    ) -> Tuple[pd.DataFrame, ReconciliationReport]:
        """Merge multi-source datasets and compute financial reconciliation flags."""
        report = ReconciliationReport(total_projects=len(projects_df))

        if projects_df.empty:
            return projects_df.copy(), report

        merged = projects_df.copy()

        # 1. Merge Administrative Sanctions
        if sanctions_df is not None and not sanctions_df.empty:
            sanc_cols = [
                c
                for c in ["project_code", "sanction_number", "sanction_date", "sanctioned_cost"]
                if c in sanctions_df.columns
            ]
            sanc_dedup = sanctions_df[sanc_cols].drop_duplicates(subset=["project_code"], keep="last")
            merged = merged.merge(sanc_dedup, on="project_code", how="left", suffixes=("", "_sanc"))
            for col in ("sanction_number", "sanction_date", "sanctioned_cost"):
                sanc_col = f"{col}_sanc"
                if sanc_col in merged.columns:
                    merged[col] = merged[sanc_col].combine_first(merged[col])
                    merged = merged.drop(columns=[sanc_col])
            report.matched_sanctions = int(merged["project_code"].isin(sanc_dedup["project_code"]).sum())

        # 2. Aggregate & Merge Milestone Physical Progress
        if milestones_df is not None and not milestones_df.empty:
            m_agg = (
                milestones_df.groupby("project_code", as_index=False)
                .agg(
                    physical_progress_pct=("achieved_percentage", "max"),
                    milestones_completed=("status", lambda s: int((s == "COMPLETED").sum())),
                    total_milestones=("status", "count"),
                )
            )
            merged = merged.merge(m_agg, on="project_code", how="left")
            report.matched_milestones = int(merged["physical_progress_pct"].notna().sum())
            merged["physical_progress_pct"] = merged["physical_progress_pct"].fillna(0.0).clip(0.0, 100.0)
            merged["milestones_completed"] = merged["milestones_completed"].fillna(0).astype(int)
            merged["total_milestones"] = merged["total_milestones"].fillna(0).astype(int)
        else:
            if "physical_progress_pct" not in merged.columns:
                merged["physical_progress_pct"] = np.where(merged.get("status", "") == "COMPLETED", 100.0, 0.0)

        # 3. Merge Implementing Agency / Contractor Logs
        if agencies_df is not None and not agencies_df.empty and "agency_code" in merged.columns:
            ag_cols = [
                c
                for c in ["agency_code", "agency_name", "department", "efficiency_rating", "avg_historical_delay_days"]
                if c in agencies_df.columns
            ]
            ag_dedup = agencies_df[ag_cols].drop_duplicates(subset=["agency_code"], keep="last")
            merged = merged.merge(ag_dedup, on="agency_code", how="left", suffixes=("", "_ag"))
            for col in ("agency_name", "department", "efficiency_rating", "avg_historical_delay_days"):
                ag_col = f"{col}_ag"
                if ag_col in merged.columns:
                    merged[col] = merged[ag_col].combine_first(merged[col]) if col in merged.columns else merged[ag_col]
                    merged = merged.drop(columns=[ag_col])
            report.matched_agencies = int(merged["agency_code"].isin(ag_dedup["agency_code"]).sum())

        # 4. Aggregate & Merge Payment Disbursements
        if payments_df is not None and not payments_df.empty:
            pay_work = payments_df.copy()
            if "payment_date" in pay_work.columns:
                pay_work["payment_date"] = normalize_date_series(pay_work["payment_date"])
            p_agg = (
                pay_work.groupby("project_code", as_index=False)
                .agg(
                    cumulative_tranche_released=("amount", "sum"),
                    tranche_count=("amount", "count"),
                    last_payment_date=("payment_date", "max") if "payment_date" in pay_work.columns else ("amount", "count"),
                )
            )
            if "payment_date" not in pay_work.columns:
                p_agg = p_agg.drop(columns=["last_payment_date"])
            merged = merged.merge(p_agg, on="project_code", how="left")
            report.matched_payments = int(merged["cumulative_tranche_released"].notna().sum())
            merged["cumulative_tranche_released"] = merged["cumulative_tranche_released"].fillna(0.0)
            merged["tranche_count"] = merged["tranche_count"].fillna(0).astype(int)
        else:
            if "cumulative_tranche_released" not in merged.columns:
                merged["cumulative_tranche_released"] = merged.get("actual_expenditure", 0.0)
            if "tranche_count" not in merged.columns:
                merged["tranche_count"] = np.where(merged["cumulative_tranche_released"] > 0, 1, 0)

        # 5. Reconcile sanctioned_cost vs cumulative_tranche_released
        sanctioned = pd.to_numeric(merged.get("sanctioned_cost", 0.0), errors="coerce").fillna(0.0)
        released = pd.to_numeric(merged["cumulative_tranche_released"], errors="coerce").fillna(0.0)

        merged["sanction_tranche_discrepancy"] = released - sanctioned
        merged["is_over_disbursed"] = (released - sanctioned) > self.tolerance_inr
        merged["has_unmatched_expenditure"] = (sanctioned <= 0) & (released > self.tolerance_inr)

        report.over_disbursed_count = int(merged["is_over_disbursed"].sum())
        report.unmatched_expenditure_count = int(merged["has_unmatched_expenditure"].sum())

        return merged, report
