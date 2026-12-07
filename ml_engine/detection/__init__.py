"""Member 3: Analysis & Detection Modules Package for MPLAD-AI."""

from ml_engine.detection.cost_anomaly import CostAnomalyDetector, CostAnomalyResult
from ml_engine.detection.delay_predictor import DelayPredictionResult, DelayPredictor
from ml_engine.detection.duplicate_detector import (
    DuplicateDetectionResult,
    DuplicateDetector,
    haversine_distance_meters,
)
from ml_engine.detection.inference import (
    DetectionService,
    analyze_project,
    detect_cost_anomaly,
    detect_duplicates,
    detect_payment_anomaly,
    get_detection_service,
    predict_delay,
)
from ml_engine.detection.payment_anomaly import PaymentAnomalyDetector, PaymentAnomalyResult

__all__ = [
    "CostAnomalyDetector",
    "CostAnomalyResult",
    "DelayPredictionResult",
    "DelayPredictor",
    "DetectionService",
    "DuplicateDetectionResult",
    "DuplicateDetector",
    "PaymentAnomalyDetector",
    "PaymentAnomalyResult",
    "analyze_project",
    "detect_cost_anomaly",
    "detect_duplicates",
    "detect_payment_anomaly",
    "get_detection_service",
    "haversine_distance_meters",
    "predict_delay",
]
