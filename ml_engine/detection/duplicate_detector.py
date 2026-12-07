"""Subtask 3.3: Duplicate Project Detection Engine (NLP + Geospatial).

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Dual-stage duplicate & overlap detection:
1. Spatial proximity filtering via BallTree + exact Haversine distance (default 500m radius)
2. Semantic text similarity via TF-IDF (1-3 n-grams) + Cosine Similarity
3. Tiered alerts:
   - CRITICAL_DUPLICATE_WARNING: distance <= 300m and similarity >= 0.70
   - MODERATE_OVERLAP_ALERT: distance <= 500m and similarity >= 0.50
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.neighbors import BallTree

EARTH_RADIUS_METERS = 6371000.0


def haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute geodesic distance in meters between two WGS84 coordinates."""
    phi1, lam1, phi2, lam2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dphi = phi2 - phi1
    dlam = lam2 - lam1
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return float(2.0 * EARTH_RADIUS_METERS * math.asin(min(1.0, math.sqrt(a))))


@dataclass
class DuplicateMatch:
    """Matched existing/historical work overlapping spatially and textually."""

    project_id: Optional[str]
    project_code: str
    title: str
    status: str
    category: str
    distance_meters: float
    text_similarity_score: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DuplicateDetectionResult:
    """Structured output matching /api/v1/ai/detect-duplicates."""

    duplicate_found: bool
    alert_level: str  # NONE, MODERATE_OVERLAP_ALERT, CRITICAL_DUPLICATE_WARNING
    highest_similarity: float
    closest_distance_meters: Optional[float]
    matches: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _clean_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)) or pd.isna(value):
        return ""
    return str(value).strip()


def _compose_text(title: Any, description: Any) -> str:
    return f"{_clean_str(title)} {_clean_str(description)}".strip()


class DuplicateDetector:
    """TF-IDF + Cosine Similarity + Haversine BallTree duplicate work detector."""

    def __init__(
        self,
        default_radius_meters: float = 500.0,
        critical_radius_meters: float = 300.0,
        critical_similarity_threshold: float = 0.70,
        moderate_similarity_threshold: float = 0.50,
    ) -> None:
        self.default_radius_meters = default_radius_meters
        self.critical_radius_meters = critical_radius_meters
        self.critical_similarity_threshold = critical_similarity_threshold
        self.moderate_similarity_threshold = moderate_similarity_threshold

        self.vectorizer_: Optional[TfidfVectorizer] = None
        self.tfidf_matrix_: Any = None
        self.ball_tree_: Optional[BallTree] = None
        self.catalog_: Optional[pd.DataFrame] = None
        self.is_fitted_: bool = False

    def fit(self, df: pd.DataFrame) -> "DuplicateDetector":
        """Index historical/existing projects for fast spatial + textual duplicate lookup."""
        if df.empty:
            raise ValueError("Cannot fit DuplicateDetector on an empty DataFrame.")

        work = df.copy().reset_index(drop=True)
        work["latitude"] = pd.to_numeric(work.get("latitude"), errors="coerce")
        work["longitude"] = pd.to_numeric(work.get("longitude"), errors="coerce")
        work = work.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)

        if work.empty:
            raise ValueError("No valid coordinates available to build spatial duplicate index.")

        texts = [
            _compose_text(t, d)
            for t, d in zip(
                work["title"] if "title" in work.columns else [""] * len(work),
                work["description"] if "description" in work.columns else [""] * len(work),
            )
        ]

        try:
            self.vectorizer_ = TfidfVectorizer(
                ngram_range=(1, 3),
                stop_words="english",
                min_df=1,
                sublinear_tf=True,
            )
            self.tfidf_matrix_ = self.vectorizer_.fit_transform(texts)
        except ValueError:
            # Fallback if corpus only contains English stop words
            self.vectorizer_ = TfidfVectorizer(
                ngram_range=(1, 3),
                stop_words=None,
                min_df=1,
                sublinear_tf=True,
            )
            self.tfidf_matrix_ = self.vectorizer_.fit_transform(texts)

        coords_rad = np.deg2rad(work[["latitude", "longitude"]].to_numpy(dtype=float))
        self.ball_tree_ = BallTree(coords_rad, metric="haversine")

        keep_cols = []
        for col in ("id", "project_id", "project_code", "title", "description", "status", "category", "latitude", "longitude"):
            if col in work.columns:
                keep_cols.append(col)
        self.catalog_ = work[keep_cols].copy()
        self.is_fitted_ = True
        return self

    def detect_one(
        self,
        record: Mapping[str, Any],
        radius_meters: Optional[float] = None,
        min_similarity: Optional[float] = None,
    ) -> DuplicateDetectionResult:
        """Check a single proposed/existing project against the indexed corpus."""
        if not self.is_fitted_ or self.ball_tree_ is None or self.vectorizer_ is None or self.catalog_ is None:
            raise RuntimeError("DuplicateDetector must be fitted before calling detect_one.")

        lat = record.get("latitude")
        lon = record.get("longitude")
        if lat is None or lon is None or pd.isna(lat) or pd.isna(lon):
            return DuplicateDetectionResult(
                duplicate_found=False,
                alert_level="NONE",
                highest_similarity=0.0,
                closest_distance_meters=None,
                matches=[],
            )

        try:
            lat_f = float(lat)
            lon_f = float(lon)
        except (TypeError, ValueError):
            return DuplicateDetectionResult(
                duplicate_found=False,
                alert_level="NONE",
                highest_similarity=0.0,
                closest_distance_meters=None,
                matches=[],
            )

        radius = float(radius_meters if radius_meters is not None else self.default_radius_meters)
        if radius <= 0.0:
            return DuplicateDetectionResult(
                duplicate_found=False,
                alert_level="NONE",
                highest_similarity=0.0,
                closest_distance_meters=None,
                matches=[],
            )
        sim_floor = float(min_similarity if min_similarity is not None else self.moderate_similarity_threshold)

        query_rad = np.deg2rad([[lat_f, lon_f]])
        radius_rad = radius / EARTH_RADIUS_METERS
        candidate_indices, distances_rad = self.ball_tree_.query_radius(
            query_rad, r=radius_rad, return_distance=True, sort_results=True
        )
        idxs = candidate_indices[0]
        dists_m = distances_rad[0] * EARTH_RADIUS_METERS

        if len(idxs) == 0:
            return DuplicateDetectionResult(
                duplicate_found=False,
                alert_level="NONE",
                highest_similarity=0.0,
                closest_distance_meters=None,
                matches=[],
            )

        query_text = _compose_text(record.get("title", ""), record.get("description", ""))
        if not query_text:
            return DuplicateDetectionResult(
                duplicate_found=False,
                alert_level="NONE",
                highest_similarity=0.0,
                closest_distance_meters=None,
                matches=[],
            )

        query_vec = self.vectorizer_.transform([query_text])
        candidate_vecs = self.tfidf_matrix_[idxs]
        sims = cosine_similarity(query_vec, candidate_vecs)[0]

        query_code = _clean_str(record.get("project_code")).upper()
        query_id = _clean_str(record.get("id")) or _clean_str(record.get("project_id"))

        matches: List[DuplicateMatch] = []
        alert_level = "NONE"

        for cat_idx, dist_m, sim_score in zip(idxs, dists_m, sims):
            row = self.catalog_.iloc[int(cat_idx)]
            row_code = _clean_str(row.get("project_code")).upper()
            row_id = _clean_str(row.get("id")) or _clean_str(row.get("project_id")) or row_code

            # Exclude self-match when checking an already-indexed record
            if query_code and row_code == query_code:
                continue
            if query_id and row_id == query_id:
                continue

            exact_dist = haversine_distance_meters(
                lat_f, lon_f, float(row["latitude"]), float(row["longitude"])
            )
            sim_f = float(sim_score)

            if exact_dist <= radius and sim_f >= sim_floor:
                matches.append(
                    DuplicateMatch(
                        project_id=row_id if row_id else None,
                        project_code=row_code,
                        title=str(row.get("title") or ""),
                        status=str(row.get("status") or "UNKNOWN"),
                        category=str(row.get("category") or "OTHER"),
                        distance_meters=round(exact_dist, 2),
                        text_similarity_score=round(sim_f, 4),
                    )
                )
                if exact_dist <= self.critical_radius_meters and sim_f >= self.critical_similarity_threshold:
                    alert_level = "CRITICAL_DUPLICATE_WARNING"
                elif alert_level != "CRITICAL_DUPLICATE_WARNING":
                    alert_level = "MODERATE_OVERLAP_ALERT"

        matches.sort(key=lambda m: (-m.text_similarity_score, m.distance_meters))
        highest_sim = matches[0].text_similarity_score if matches else 0.0
        closest_dist = min((m.distance_meters for m in matches), default=None)

        return DuplicateDetectionResult(
            duplicate_found=len(matches) > 0,
            alert_level=alert_level,
            highest_similarity=round(highest_sim, 4),
            closest_distance_meters=round(closest_dist, 2) if closest_dist is not None else None,
            matches=[m.to_dict() for m in matches],
        )

    def predict_df(self, df: pd.DataFrame, radius_meters: Optional[float] = None) -> List[DuplicateDetectionResult]:
        """Batch-check every row in df against the indexed project catalog."""
        return [self.detect_one(row.to_dict(), radius_meters=radius_meters) for _, row in df.iterrows()]
