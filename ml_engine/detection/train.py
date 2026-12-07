"""Subtask 3.5: Training & Joblib Model Serialization Pipeline for MPLAD-AI.

Smart India Hackathon 2026 | Problem Statement ID: 26102
Ministry of Statistics and Programme Implementation (MoSPI)

Trains and serializes Member 3 detection models to ml_engine/saved_models/:
- cost_model.joblib
- delay_model.joblib
- duplicate_index.joblib
- training_metrics.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

import joblib
import pandas as pd

from ml_engine.detection.cost_anomaly import CostAnomalyDetector
from ml_engine.detection.delay_predictor import DelayPredictor
from ml_engine.detection.duplicate_detector import DuplicateDetector

DEFAULT_DATA_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "processed" / "processed_mplads_data.parquet"
)
DEFAULT_EDGE_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "processed" / "edge_cases_benchmark.parquet"
)
DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[1] / "saved_models"


def _load_dataframe(data_path: Path) -> pd.DataFrame:
    if data_path.suffix == ".parquet":
        return pd.read_parquet(data_path)
    return pd.read_csv(data_path)


def train_and_save_models(
    data_path: Optional[Path] = None,
    models_dir: Optional[Path] = None,
    edge_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Train Cost, Delay, and Duplicate models and serialize with joblib."""
    src_path = Path(data_path) if data_path else DEFAULT_DATA_PATH
    out_dir = Path(models_dir) if models_dir else DEFAULT_MODELS_DIR
    edge_src = Path(edge_path) if edge_path else DEFAULT_EDGE_PATH

    if not src_path.exists():
        csv_fallback = src_path.with_suffix(".csv")
        if csv_fallback.exists():
            src_path = csv_fallback
        else:
            raise FileNotFoundError(f"Processed dataset not found at {src_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    df = _load_dataframe(src_path)

    # Fit CostAnomalyDetector on baseline (non-injected-edge-case) records
    if "edge_case_type" in df.columns:
        normal_df = df[df["edge_case_type"] == "NONE"].copy()
        if normal_df.empty:
            normal_df = df.copy()
    else:
        normal_df = df.copy()

    cost_detector = CostAnomalyDetector().fit(normal_df)
    delay_predictor = DelayPredictor().fit(df)
    duplicate_detector = DuplicateDetector().fit(df)

    cost_model_path = out_dir / "cost_model.joblib"
    delay_model_path = out_dir / "delay_model.joblib"
    duplicate_index_path = out_dir / "duplicate_index.joblib"

    joblib.dump(cost_detector, cost_model_path, compress=3)
    joblib.dump(delay_predictor, delay_model_path, compress=3)
    joblib.dump(duplicate_detector, duplicate_index_path, compress=3)

    edge_checks: Dict[str, Any] = {}
    if edge_src.exists():
        edge_df = _load_dataframe(edge_src)
        for _, row in edge_df.iterrows():
            rec = row.to_dict()
            code = str(rec.get("project_code"))
            edge_checks[code] = {
                "edge_case_type": rec.get("edge_case_type"),
                "cost_anomaly_flag": cost_detector.predict_one(rec).cost_anomaly_flag,
                "delay_is_stagnant": delay_predictor.predict_one(rec).is_stagnant,
                "duplicate_found": duplicate_detector.detect_one(rec).duplicate_found,
            }

    metrics: Dict[str, Any] = {
        "dataset_rows": int(len(df)),
        "delay_predictor": delay_predictor.metrics_,
        "artifacts": {
            "cost_model": str(cost_model_path.name),
            "delay_model": str(delay_model_path.name),
            "duplicate_index": str(duplicate_index_path.name),
        },
        "edge_case_verification": edge_checks,
    }

    metrics_path = out_dir / "training_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    summary = train_and_save_models()
    print(json.dumps(summary, indent=2))
