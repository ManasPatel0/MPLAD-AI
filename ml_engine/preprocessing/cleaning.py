"""Subtask 2.1: Automated Data Cleaning & Imputation Pipeline for MPLAD-AI.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Handles:
- Currency unit normalization (INR, Lakhs, Crores, formatted strings -> INR float)
- Multi-format date parsing and chronological imputation
- Corrupted sanction/project code sanitization
- Null/invalid coordinate detection and district-centroid imputation
- Invalid budget input detection and imputation
- Category, priority_quota, and status normalization
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

VALID_CATEGORIES = {
    "DRINKING_WATER",
    "EDUCATION",
    "PUBLIC_HEALTH",
    "SANITATION",
    "ROADS_BRIDGES",
    "IRRIGATION",
    "COMMUNITY_INFRASTRUCTURE",
    "OTHER",
}

VALID_STATUSES = {
    "PROPOSED",
    "SCRUTINIZED",
    "SANCTIONED",
    "WORK_ORDERED",
    "IN_PROGRESS",
    "COMPLETED",
    "REJECTED",
    "STALLED",
}

VALID_QUOTAS = {"GENERAL", "SC_MANDATE", "ST_MANDATE"}

# Fallback Indian district centroids (lat, lon) for null coordinate imputation
DEFAULT_INDIA_CENTROID: Tuple[float, float] = (20.5937, 78.9629)


@dataclass
class CleaningReport:
    """Summary of data quality issues detected and repaired."""

    total_rows: int = 0
    rows_after_cleaning: int = 0
    invalid_codes_fixed: int = 0
    currencies_normalized: int = 0
    dates_imputed: int = 0
    coordinates_imputed: int = 0
    budgets_repaired: int = 0
    dropped_rows: int = 0
    warnings: List[str] = field(default_factory=list)


def normalize_currency_to_inr(value: Any) -> Optional[float]:
    """Convert raw currency values (INR, Lakhs, Crores, formatted strings) to INR float.

    Examples:
        "₹ 45.5 Lakh" -> 4550000.0
        "1.2 Cr" -> 12000000.0
        "45,00,000" -> 4500000.0
        "-500" -> None (invalid negative budget)
    """
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    if isinstance(value, (int, float, np.number)):
        val = float(value)
        return val if val >= 0 else None

    raw = str(value).strip()
    if not raw or raw.lower() in {"nan", "none", "null", "n/a", "na", "-"}:
        return None

    # Detect multiplier
    multiplier = 1.0
    lower = raw.lower()
    if re.search(r"\b(cr|crore|crores)\b", lower):
        multiplier = 1e7
    elif re.search(r"\b(lac|lacs|lakh|lakhs)\b", lower):
        multiplier = 1e5
    elif re.search(r"\b(k|thousand)\b", lower):
        multiplier = 1e3

    # Strip currency symbols, commas, spaces, and unit words
    cleaned = re.sub(r"[₹$,\s]", "", lower)
    cleaned = re.sub(r"(inr|rs\.?|cr|crore|crores|lac|lacs|lakh|lakhs|thousand|k)", "", cleaned)
    match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    if not match:
        return None

    num = float(match.group(0)) * multiplier
    return num if num >= 0 else None


def normalize_date_series(series: pd.Series) -> pd.Series:
    """Parse heterogeneous date strings into normalized pandas Timestamp (NaT on failure)."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    # Parse ISO YYYY-MM-DD dates with dayfirst=False and Indian DD/MM/YYYY dates with dayfirst=True
    iso_mask = series.astype(str).str.strip().str.match(r"^\d{4}[-/]")
    iso_parsed = pd.to_datetime(series.where(iso_mask), errors="coerce", format="mixed", dayfirst=False)
    dayfirst_parsed = pd.to_datetime(series.where(~iso_mask), errors="coerce", format="mixed", dayfirst=True)
    return iso_parsed.combine_first(dayfirst_parsed)


def sanitize_code(value: Any, prefix: str = "MPLADS-UNK", fallback_idx: int = 0) -> Tuple[str, bool]:
    """Clean corrupted project codes or sanction numbers. Returns (cleaned_code, was_fixed)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return f"{prefix}-{fallback_idx:05d}", True
    raw = str(value).strip().upper()
    if not raw or raw in {"NAN", "NONE", "NULL", "N/A", "NA"}:
        return f"{prefix}-{fallback_idx:05d}", True
    cleaned = re.sub(r"[^A-Z0-9\-_/]", "-", raw)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-")
    if len(cleaned) < 3:
        return f"{prefix}-{fallback_idx:05d}", True
    return cleaned, (cleaned != raw)


class MPLADSDataCleaner:
    """Automated Pandas cleaning and imputation pipeline for raw MPLADS datasets."""

    def __init__(self, default_duration_days: int = 270) -> None:
        self.default_duration_days = default_duration_days

    def clean(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, CleaningReport]:
        """Run full cleaning & imputation pipeline on a raw MPLADS DataFrame."""
        report = CleaningReport(total_rows=len(df))
        if df.empty:
            return df.copy(), report

        cleaned = df.copy()
        cleaned.columns = [str(c).strip().lower().replace(" ", "_") for c in cleaned.columns]

        # 1. Sanitize project_code & sanction_number
        if "project_code" in cleaned.columns:
            codes: List[str] = []
            for idx, val in enumerate(cleaned["project_code"]):
                code, fixed = sanitize_code(val, prefix="MPLADS-GEN", fallback_idx=idx + 1)
                if fixed:
                    report.invalid_codes_fixed += 1
                codes.append(code)
            cleaned["project_code"] = codes
            cleaned = cleaned.drop_duplicates(subset=["project_code"], keep="first").reset_index(drop=True)

        if "sanction_number" in cleaned.columns:
            s_codes: List[Optional[str]] = []
            for idx, val in enumerate(cleaned["sanction_number"]):
                if pd.isna(val) or str(val).strip() == "":
                    s_codes.append(None)
                else:
                    code, fixed = sanitize_code(val, prefix="SANC", fallback_idx=idx + 1)
                    if fixed:
                        report.invalid_codes_fixed += 1
                    s_codes.append(code)
            cleaned["sanction_number"] = s_codes

        # 2. Standardize currency columns
        for col in ("estimated_cost", "sanctioned_cost", "actual_expenditure"):
            if col in cleaned.columns:
                original_non_null = cleaned[col].notna().sum()
                cleaned[col] = cleaned[col].apply(normalize_currency_to_inr)
                report.currencies_normalized += int(original_non_null)

        # Impute invalid/missing budgets
        if "estimated_cost" in cleaned.columns:
            invalid_est = cleaned["estimated_cost"].isna() | (cleaned["estimated_cost"] <= 0)
            if invalid_est.any():
                report.budgets_repaired += int(invalid_est.sum())
                if "category" in cleaned.columns:
                    cat_medians = cleaned.loc[~invalid_est].groupby("category")["estimated_cost"].transform("median")
                    global_med = cleaned.loc[~invalid_est, "estimated_cost"].median()
                    global_med = 2500000.0 if pd.isna(global_med) else float(global_med)
                    cleaned.loc[invalid_est, "estimated_cost"] = cat_medians.reindex(cleaned.index).fillna(global_med)
                else:
                    global_med = cleaned.loc[~invalid_est, "estimated_cost"].median()
                    cleaned.loc[invalid_est, "estimated_cost"] = 2500000.0 if pd.isna(global_med) else float(global_med)

        if "sanctioned_cost" in cleaned.columns:
            missing_sanc = cleaned["sanctioned_cost"].isna()
            if missing_sanc.any():
                report.budgets_repaired += int(missing_sanc.sum())
                cleaned.loc[missing_sanc, "sanctioned_cost"] = cleaned.loc[missing_sanc, "estimated_cost"] if "estimated_cost" in cleaned.columns else 0.0

        if "actual_expenditure" in cleaned.columns:
            missing_exp = cleaned["actual_expenditure"].isna()
            if missing_exp.any():
                report.budgets_repaired += int(missing_exp.sum())
                cleaned.loc[missing_exp, "actual_expenditure"] = 0.0

        # 3. Normalize date columns & impute missing timestamps
        date_cols = [
            "recommendation_date",
            "sanction_date",
            "work_order_date",
            "target_completion_date",
            "actual_completion_date",
        ]
        for col in date_cols:
            if col in cleaned.columns:
                cleaned[col] = normalize_date_series(cleaned[col])

        if "recommendation_date" in cleaned.columns:
            missing_rec = cleaned["recommendation_date"].isna()
            if missing_rec.any():
                report.dates_imputed += int(missing_rec.sum())
                median_rec = cleaned["recommendation_date"].median()
                cleaned.loc[missing_rec, "recommendation_date"] = (
                    pd.Timestamp("2024-01-15") if pd.isna(median_rec) else median_rec
                )

        if "target_completion_date" in cleaned.columns and "recommendation_date" in cleaned.columns:
            invalid_target = cleaned["target_completion_date"].isna() | (
                cleaned["target_completion_date"] < cleaned["recommendation_date"]
            )
            if invalid_target.any():
                report.dates_imputed += int(invalid_target.sum())
                cleaned.loc[invalid_target, "target_completion_date"] = cleaned.loc[
                    invalid_target, "recommendation_date"
                ] + pd.Timedelta(days=self.default_duration_days)

        # 4. Null / out-of-bounds coordinate detection & imputation
        if "latitude" in cleaned.columns and "longitude" in cleaned.columns:
            cleaned["latitude"] = pd.to_numeric(cleaned["latitude"], errors="coerce")
            cleaned["longitude"] = pd.to_numeric(cleaned["longitude"], errors="coerce")
            invalid_coords = (
                cleaned["latitude"].isna()
                | cleaned["longitude"].isna()
                | ~cleaned["latitude"].between(-90.0, 90.0)
                | ~cleaned["longitude"].between(-180.0, 180.0)
                | ((cleaned["latitude"] == 0.0) & (cleaned["longitude"] == 0.0))
            )
            if invalid_coords.any():
                report.coordinates_imputed += int(invalid_coords.sum())
                if "district_name" in cleaned.columns:
                    dist_lat = cleaned.loc[~invalid_coords].groupby("district_name")["latitude"].median()
                    dist_lon = cleaned.loc[~invalid_coords].groupby("district_name")["longitude"].median()
                    cleaned.loc[invalid_coords, "latitude"] = (
                        cleaned.loc[invalid_coords, "district_name"].map(dist_lat).fillna(DEFAULT_INDIA_CENTROID[0])
                    )
                    cleaned.loc[invalid_coords, "longitude"] = (
                        cleaned.loc[invalid_coords, "district_name"].map(dist_lon).fillna(DEFAULT_INDIA_CENTROID[1])
                    )
                else:
                    cleaned.loc[invalid_coords, "latitude"] = DEFAULT_INDIA_CENTROID[0]
                    cleaned.loc[invalid_coords, "longitude"] = DEFAULT_INDIA_CENTROID[1]

        # 5. Normalize categorical columns
        if "category" in cleaned.columns:
            cleaned["category"] = (
                cleaned["category"]
                .fillna("COMMUNITY_INFRASTRUCTURE")
                .astype(str)
                .str.strip()
                .str.upper()
                .str.replace(" ", "_", regex=False)
                .apply(lambda x: x if x in VALID_CATEGORIES else "COMMUNITY_INFRASTRUCTURE")
            )

        if "priority_quota" in cleaned.columns:
            cleaned["priority_quota"] = (
                cleaned["priority_quota"]
                .fillna("GENERAL")
                .astype(str)
                .str.strip()
                .str.upper()
                .str.replace(" ", "_", regex=False)
                .apply(lambda x: x if x in VALID_QUOTAS else "GENERAL")
            )

        if "status" in cleaned.columns:
            cleaned["status"] = (
                cleaned["status"]
                .fillna("PROPOSED")
                .astype(str)
                .str.strip()
                .str.upper()
                .str.replace(" ", "_", regex=False)
                .apply(lambda x: x if x in VALID_STATUSES else "PROPOSED")
            )

        report.rows_after_cleaning = len(cleaned)
        report.dropped_rows = report.total_rows - report.rows_after_cleaning
        return cleaned, report
