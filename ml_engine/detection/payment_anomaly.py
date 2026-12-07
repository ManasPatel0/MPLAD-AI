"""Subtask 3.4: Payment Anomaly & Tranche Pattern Detector.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Detects irregular disbursement patterns:
1. March-rush spending (disproportionate funds released right before March 31 fiscal year-end)
2. Milestone-skipping payments (90-100% funds disbursed while physical progress < 50%)
3. Unusually high payment frequency to unverified / low-trust vendors
4. Over-disbursement / unmatched expenditure flags from reconciliation
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd


@dataclass
class PaymentAnomalyResult:
    """Structured output for payment and tranche pattern anomaly detection."""

    payment_anomaly_flag: bool
    payment_anomaly_score: float  # Normalized [0.0, 1.0] for Risk Engine
    march_rush_flag: bool
    milestone_skipping_flag: bool
    unverified_vendor_burst_flag: bool
    over_disbursed_flag: bool
    triggered_rules: List[str] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_mixed_dates(series: pd.Series) -> pd.Series:
    """Parse both ISO (YYYY-MM-DD) and Indian day-first (DD/MM/YYYY) dates accurately."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    iso_mask = series.astype(str).str.strip().str.match(r"^\d{4}[-/]")
    iso_parsed = pd.to_datetime(series.where(iso_mask), errors="coerce", format="mixed", dayfirst=False)
    dayfirst_parsed = pd.to_datetime(series.where(~iso_mask), errors="coerce", format="mixed", dayfirst=True)
    return iso_parsed.combine_first(dayfirst_parsed)


def _to_bool(value: Any, default: bool = False) -> bool:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


class PaymentAnomalyDetector:
    """Rule-based detector for irregular MPLADS payment and tranche patterns."""

    def __init__(
        self,
        march_share_threshold: float = 0.40,
        milestone_skip_expenditure_pct: float = 90.0,
        milestone_skip_max_progress_pct: float = 50.0,
        burst_tranche_threshold: int = 4,
        burst_window_days: int = 30,
        low_rating_threshold: float = 3.0,
    ) -> None:
        self.march_share_threshold = march_share_threshold
        self.milestone_skip_expenditure_pct = milestone_skip_expenditure_pct
        self.milestone_skip_max_progress_pct = milestone_skip_max_progress_pct
        self.burst_tranche_threshold = burst_tranche_threshold
        self.burst_window_days = burst_window_days
        self.low_rating_threshold = low_rating_threshold

    def _analyze_tranche_logs(
        self,
        payments: Sequence[Mapping[str, Any]],
        sanctioned_cost: float,
    ) -> Dict[str, Any]:
        """Inspect granular payment tranche logs for March-rush & burst frequency."""
        if not payments:
            return {
                "march_share": 0.0,
                "march_vs_sanctioned": 0.0,
                "march_amount": 0.0,
                "max_window_tranches": 0,
                "has_unverified_tranche": False,
                "total_amount": 0.0,
            }

        p_df = pd.DataFrame([dict(p) for p in payments])
        p_df["amount"] = pd.to_numeric(p_df["amount"], errors="coerce").fillna(0.0) if "amount" in p_df.columns else 0.0
        total_amt = float(p_df["amount"].sum())

        march_amt = 0.0
        max_window_tranches = len(p_df)
        if "payment_date" in p_df.columns:
            p_df["payment_date"] = _parse_mixed_dates(p_df["payment_date"])
            valid_dates = p_df.dropna(subset=["payment_date"]).sort_values("payment_date")
            if not valid_dates.empty:
                march_amt = float(valid_dates.loc[valid_dates["payment_date"].dt.month == 3, "amount"].sum())

                # Sliding window count of tranches within burst_window_days
                dates_ns = valid_dates["payment_date"].to_numpy()
                max_window_tranches = 1
                left = 0
                window_delta = np.timedelta64(self.burst_window_days, "D")
                for right in range(len(dates_ns)):
                    while dates_ns[right] - dates_ns[left] > window_delta:
                        left += 1
                    max_window_tranches = max(max_window_tranches, right - left + 1)

        denom = max(total_amt, sanctioned_cost, 1.0)
        march_share = march_amt / total_amt if total_amt > 0 else 0.0
        march_vs_sanctioned = march_amt / denom

        has_unverified = False
        if "vendor_verified" in p_df.columns:
            verified_flags = p_df["vendor_verified"].apply(lambda v: _to_bool(v, False))
            has_unverified = bool((~verified_flags).any())

        return {
            "march_share": march_share,
            "march_vs_sanctioned": march_vs_sanctioned,
            "march_amount": march_amt,
            "max_window_tranches": max_window_tranches,
            "has_unverified_tranche": has_unverified,
            "total_amount": total_amt,
        }

    def detect_one(
        self,
        record: Mapping[str, Any],
        payments: Optional[Sequence[Mapping[str, Any]]] = None,
    ) -> PaymentAnomalyResult:
        """Detect payment irregularities for a single project and optional tranche list."""
        est_cost = max(0.0, _to_float(record.get("estimated_cost"), 0.0))
        raw_sanc = record.get("sanctioned_cost")
        has_explicit_zero_sanc = (
            raw_sanc is not None
            and not (isinstance(raw_sanc, float) and np.isnan(raw_sanc))
            and str(raw_sanc).strip().lower() not in {"", "nan", "none", "null"}
            and _to_float(raw_sanc, 0.0) <= 0.0
        )
        sanc_cost = max(0.0, _to_float(raw_sanc, est_cost))
        if sanc_cost <= 0:
            sanc_cost = est_cost

        # 1. Granular tranche inspection (if provided)
        tranche_stats = self._analyze_tranche_logs(payments or [], sanc_cost)

        raw_exp = record.get("actual_expenditure")
        if raw_exp is None or (isinstance(raw_exp, float) and np.isnan(raw_exp)):
            actual_exp = tranche_stats["total_amount"] if payments else 0.0
        else:
            actual_exp = _to_float(raw_exp, 0.0)

        status_str = str(record.get("status") or "").strip().upper()
        raw_prog = record.get("physical_progress_pct")
        if raw_prog is None or (isinstance(raw_prog, float) and np.isnan(raw_prog)):
            progress = 100.0 if status_str == "COMPLETED" else 0.0
        else:
            progress = float(np.clip(_to_float(raw_prog, 0.0), 0.0, 100.0))

        exp_pct = _to_float(record.get("expenditure_pct"), -1.0)
        if exp_pct < 0:
            exp_pct = (actual_exp / sanc_cost) * 100.0 if sanc_cost > 0 else 0.0

        tranche_count = int(_to_float(record.get("tranche_count"), 0.0))
        eff_rating = _to_float(record.get("efficiency_rating"), 3.5)
        vendor_verified = record.get("vendor_verified")
        is_unverified_vendor = (
            (vendor_verified is not None and not _to_bool(vendor_verified, True))
            or (vendor_verified is None and eff_rating < self.low_rating_threshold)
        )

        if payments:
            is_unverified_vendor = is_unverified_vendor or tranche_stats["has_unverified_tranche"]

        # Rule A: March-Rush Spending
        march_rush_flag = False
        march_share_meta = _to_float(record.get("march_expenditure_share"), -1.0)
        if payments:
            if (
                tranche_stats["march_share"] >= self.march_share_threshold
                and tranche_stats["march_amount"] > 0
                and tranche_stats["march_vs_sanctioned"] >= 0.25
            ):
                march_rush_flag = True
        elif march_share_meta >= self.march_share_threshold:
            march_rush_flag = True
        elif record.get("last_payment_date") is not None and not pd.isna(record.get("last_payment_date")):
            last_dt = _parse_mixed_dates(pd.Series([record.get("last_payment_date")])).iloc[0]
            if pd.notna(last_dt) and last_dt.month == 3 and exp_pct >= 40.0:
                march_rush_flag = True

        # Rule B: Milestone-Skipping Payments (e.g. 90-100% disbursed with < 50% progress)
        milestone_skipping_flag = bool(
            exp_pct >= self.milestone_skip_expenditure_pct
            and progress < self.milestone_skip_max_progress_pct
        )

        # Rule C: High Payment Frequency to Unverified Vendors
        effective_burst = tranche_stats["max_window_tranches"] if payments else tranche_count
        unverified_vendor_burst_flag = bool(
            is_unverified_vendor and effective_burst >= self.burst_tranche_threshold
        )

        # Rule D: Over-disbursement / Unmatched Expenditure (from Member 2 reconciliation or explicit 0 sanction)
        over_disbursed_flag = bool(
            _to_bool(record.get("is_over_disbursed"), False)
            or _to_bool(record.get("has_unmatched_expenditure"), False)
            or (has_explicit_zero_sanc and actual_exp > 0)
            or (sanc_cost > 0 and actual_exp > sanc_cost * 1.01)
        )

        triggered_rules: List[str] = []
        reasons: List[str] = []

        if march_rush_flag:
            triggered_rules.append("MARCH_RUSH_SPENDING")
            pct_str = (
                f"{tranche_stats['march_share'] * 100:.0f}%"
                if payments
                else (f"{march_share_meta * 100:.0f}%" if march_share_meta >= 0 else f"{exp_pct:.0f}%")
            )
            reasons.append(
                f"March-rush disbursement pattern detected ({pct_str} funds released before fiscal year-end)."
            )

        if milestone_skipping_flag:
            triggered_rules.append("MILESTONE_SKIPPING_PAYMENT")
            reasons.append(
                f"Milestone-skipping payment: {exp_pct:.1f}% of sanctioned funds disbursed "
                f"with only {progress:.1f}% physical progress."
            )

        if unverified_vendor_burst_flag:
            triggered_rules.append("UNVERIFIED_VENDOR_BURST")
            reasons.append(
                f"High-frequency disbursements ({effective_burst} tranches) to unverified/low-rated vendor."
            )

        if over_disbursed_flag:
            triggered_rules.append("OVER_DISBURSEMENT")
            effective_sanc_display = 0.0 if has_explicit_zero_sanc else sanc_cost
            reasons.append(
                f"Cumulative disbursement (INR {actual_exp:,.0f}) exceeds sanctioned cost (INR {effective_sanc_display:,.0f})."
            )

        score = (
            (0.35 if milestone_skipping_flag else 0.0)
            + (0.25 if march_rush_flag else 0.0)
            + (0.25 if unverified_vendor_burst_flag else 0.0)
            + (0.15 if over_disbursed_flag else 0.0)
        )
        # Boost slightly if multiple severe rules co-occur
        if len(triggered_rules) >= 2:
            score = min(1.0, score + 0.10)

        return PaymentAnomalyResult(
            payment_anomaly_flag=len(triggered_rules) > 0,
            payment_anomaly_score=round(float(np.clip(score, 0.0, 1.0)), 4),
            march_rush_flag=march_rush_flag,
            milestone_skipping_flag=milestone_skipping_flag,
            unverified_vendor_burst_flag=unverified_vendor_burst_flag,
            over_disbursed_flag=over_disbursed_flag,
            triggered_rules=triggered_rules,
            reasons=reasons,
        )

    def predict_df(
        self,
        df: pd.DataFrame,
        payments_df: Optional[pd.DataFrame] = None,
    ) -> List[PaymentAnomalyResult]:
        """Batch-detect payment anomalies across a DataFrame of projects."""
        if df.empty:
            return []

        payments_by_code: Dict[str, List[Dict[str, Any]]] = {}
        if payments_df is not None and not payments_df.empty and "project_code" in payments_df.columns:
            for code, grp in payments_df.groupby("project_code"):
                payments_by_code[str(code)] = grp.to_dict(orient="records")

        results: List[PaymentAnomalyResult] = []
        for _, row in df.iterrows():
            rec = row.to_dict()
            code = str(rec.get("project_code") or "")
            p_list = payments_by_code.get(code)
            results.append(self.detect_one(rec, payments=p_list))
        return results
