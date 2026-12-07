"""Subtask 2.4: Geospatial, Demographic & Seasonal Normalization for MPLAD-AI.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Handles:
- Indian national & district-level coordinate bounding validation
- Statutory demographic quota encoding (15% SC / 7.5% ST mandates)
- Monsoon seasonality overlap calculation (June - September)
- Category encoding for downstream Scikit-learn pipelines
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd

from ml_engine.preprocessing.cleaning import normalize_date_series

# India geographic bounding box
INDIA_LAT_BOUNDS: Tuple[float, float] = (6.5, 37.5)
INDIA_LON_BOUNDS: Tuple[float, float] = (68.0, 97.5)

MONSOON_MONTHS = {6, 7, 8, 9}

# Reference district bounding boxes (lat_min, lat_max, lon_min, lon_max)
DISTRICT_BBOXES: Dict[str, Tuple[float, float, float, float]] = {
    "Varanasi": (25.15, 25.55, 82.75, 83.20),
    "Wayanad": (11.45, 11.95, 75.85, 76.45),
    "New Delhi": (28.45, 28.80, 77.05, 77.35),
    "Bengaluru Urban": (12.75, 13.15, 77.40, 77.80),
    "Pune": (18.00, 18.85, 73.50, 74.75),
}


def count_monsoon_overlap_months(start_date: pd.Timestamp, end_date: pd.Timestamp) -> int:
    """Count how many months between start_date and end_date fall in June-September."""
    if pd.isna(start_date) or pd.isna(end_date) or end_date < start_date:
        return 0
    months = pd.date_range(
        start=start_date.to_period("M").to_timestamp(),
        end=end_date.to_period("M").to_timestamp(),
        freq="MS",
    )
    return int(sum(1 for m in months if m.month in MONSOON_MONTHS))


class GeoDemographicNormalizer:
    """Validates geospatial bounds and encodes demographic & seasonal features."""

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return df.copy()

        out = df.copy()

        def _col(name: str, default: Any = None) -> pd.Series:
            return out[name] if name in out.columns else pd.Series(default, index=out.index)

        # 1. Geospatial bounding validation
        lat = pd.to_numeric(_col("latitude", np.nan), errors="coerce")
        lon = pd.to_numeric(_col("longitude", np.nan), errors="coerce")
        in_india = lat.between(*INDIA_LAT_BOUNDS) & lon.between(*INDIA_LON_BOUNDS)
        out["geo_within_india"] = in_india.fillna(False)

        if "district_name" in out.columns:
            within_dist = []
            for d_name, la, lo, india_ok in zip(out["district_name"], lat, lon, out["geo_within_india"]):
                bbox = DISTRICT_BBOXES.get(str(d_name))
                if bbox and pd.notna(la) and pd.notna(lo):
                    within_dist.append(bbox[0] <= la <= bbox[1] and bbox[2] <= lo <= bbox[3])
                else:
                    within_dist.append(bool(india_ok))
            out["geo_within_district"] = within_dist
        else:
            out["geo_within_district"] = out["geo_within_india"]

        # 2. Demographic Priority Quota Indicators (15% SC / 7.5% ST statutory mandates)
        quota_col = out.get("priority_quota", pd.Series("GENERAL", index=out.index)).astype(str).str.upper()
        out["is_sc_mandate"] = (quota_col == "SC_MANDATE").astype(int)
        out["is_st_mandate"] = (quota_col == "ST_MANDATE").astype(int)
        out["is_priority_quota"] = ((out["is_sc_mandate"] == 1) | (out["is_st_mandate"] == 1)).astype(int)

        # 3. Monsoon Seasonality Flags (June to September)
        rec_date = normalize_date_series(_col("recommendation_date", pd.NaT))
        sanc_date = normalize_date_series(_col("sanction_date", pd.NaT)).fillna(rec_date)
        target_date = normalize_date_series(_col("target_completion_date", pd.NaT))

        out["monsoon_overlap_months"] = [
            count_monsoon_overlap_months(s, t) for s, t in zip(sanc_date, target_date)
        ]
        out["starts_in_monsoon"] = sanc_date.dt.month.isin(MONSOON_MONTHS).fillna(False).astype(int)

        # 4. Deterministic Category Integer Encoding
        if "category" in out.columns:
            cat_map = {
                "DRINKING_WATER": 0,
                "EDUCATION": 1,
                "PUBLIC_HEALTH": 2,
                "SANITATION": 3,
                "ROADS_BRIDGES": 4,
                "IRRIGATION": 5,
                "COMMUNITY_INFRASTRUCTURE": 6,
                "OTHER": 7,
            }
            out["category_encoded"] = out["category"].map(cat_map).fillna(7).astype(int)

        return out
