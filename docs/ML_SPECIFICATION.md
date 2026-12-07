# MPLAD-AI: Machine Learning & Predictive Analytics Specification
**Pandas & Scikit-learn Pipeline Design | SIH 2026 Problem Statement ID: 26102**

---

## 1. Overview of AI/ML Modules

MPLAD-AI integrates preprocessing and detection pipelines in `ml_engine/` to solve core accountability bottlenecks in the MPLADS scheme:

```mermaid
flowchart TD
    subgraph DataPrep["Data Preparation & Feature Engineering (Member 2: ml_engine/preprocessing/)"]
        RawData["Raw Project Data & Historical SOR"] --> Cleaning["cleaning.py: Currency, Dates & Coordinates"]
        Cleaning --> Reconciliation["reconciliation.py: Multi-Source Join & Discrepancy Flags"]
        Reconciliation --> Features["features.py: Expenditure Ratios, Velocity & Delays"]
        Features --> Normalization["normalization.py: Geo Bounds, SC/ST Quotas & Monsoon Flags"]
    end

    subgraph Models["Detection Modules (Member 3: ml_engine/detection/)"]
        Normalization --> M1["1. Cost Anomaly Detector (cost_anomaly.py: SOR + Isolation Forest)"]
        Normalization --> M2["2. Delay Risk Predictor (delay_predictor.py: RF / HGBR + Stagnant Rule)"]
        Normalization --> M3["3. Duplicate Detector (duplicate_detector.py: TF-IDF + Haversine BallTree)"]
        Reconciliation --> M4["4. Payment Pattern Detector (payment_anomaly.py: March-Rush & Milestone Skip)"]
    end

    subgraph Outputs["Serialized Inference Service (inference.py)"]
        M1 --> Out1["Cost Variance Flag, SOR Deviation % & Z-Score"]
        M2 --> Out2["Predicted Delay (Days), Probability & Stagnant Flag"]
        M3 --> Out3["CRITICAL / MODERATE Overlap Alert & Similarity Score"]
        M4 --> Out4["March-Rush, Milestone-Skip & Unverified Vendor Flags"]
    end
```

---

## 2. Pipeline 1: Project Delay Prediction Regressor (`delay_predictor.py`)

### 2.1 Problem Formulation
Predict delay days beyond the target completion date and flag stagnant active works:
$$\text{Delay Days} = \text{Actual Completion Date} - \text{Target Completion Date}$$

### 2.2 Feature Engineering (`DELAY_FEATURE_COLUMNS`)
- `category_encoded`: Deterministic integer encoding of project sector (`DRINKING_WATER`, `ROADS_BRIDGES`, etc.).
- `estimated_cost_log`: Log-transformed estimated cost $\log_{10}(\text{estimated\_cost})$.
- `target_duration_days`: Planned execution days ($\text{target\_completion\_date} - \text{sanction\_date}$).
- `avg_historical_delay_days`: Historical delay average of the assigned implementing agency.
- `efficiency_rating`: Agency efficiency rating (`1.0` to `5.0`).
- `monsoon_overlap_months` & `starts_in_monsoon`: Execution overlap with June–September monsoon season.
- `is_priority_quota`: Binary flag for SC/ST statutory quota mandates.
- `sanction_latency_days`: Latency between MP recommendation and administrative sanction.
- `contractor_concentration_index`: Proportion of district works assigned to a single agency.

### 2.3 Model Architecture, Stagnation Rule & Metrics
- **Regression Candidates**: Evaluates `HistGradientBoostingRegressor`, `RandomForestRegressor`, and optional `XGBRegressor` on an 80/20 validation split of `COMPLETED` records and selects the lowest-MAE model.
- **Delay Probability Classifier**: `HistGradientBoostingClassifier` predicting `P(delay_days > 14)`.
- **Stagnant Work Rule**: Active projects (`status` not in `PROPOSED`, `COMPLETED`, `REJECTED`) with `time_elapsed_ratio > 0.70` and `physical_progress_pct < 20.0` are flagged `is_stagnant = True`.
- **Achieved Validation Metrics** (on `processed_mplads_data.parquet`, 636 completed rows):
  - Best Regressor: `RandomForestRegressor`
  - **MAE**: `11.924 days` (Target $\le 18\text{ days}$)
  - **RMSE**: `15.056 days` | **$R^2$**: `0.415`
- **Serialization**: `ml_engine/saved_models/delay_model.joblib`.

---

## 3. Pipeline 2: Duplicate Work & Spatial Overlap Detector (`duplicate_detector.py`)

### 3.1 Problem Formulation
Prevent duplicate fund allocation where a proposed project matches an existing or recently sanctioned work in both textual description and physical location.

### 3.2 Dual-Stage Detection Pipeline
1. **Spatial Proximity Filter (BallTree + Haversine Distance)**:
   - Indexes project coordinates in radians using `sklearn.neighbors.BallTree(metric='haversine')` and verifies exact geodesic distance via `haversine_distance_meters`.
   - Default search radius: `500 meters` (`critical_radius_meters = 300m`).
2. **Text Semantic Similarity (Scikit-learn TF-IDF + Cosine Similarity)**:
   - Applies `TfidfVectorizer(ngram_range=(1, 3), stop_words='english', sublinear_tf=True)` on `title + " " + description` (with stop-word fallback for tiny corpora).
3. **Tiered Threshold Logic** (excluding self-matches by `project_code` / `id`):
   - $\text{Distance} \le 300\text{m}$ AND $\text{Similarity} \ge 0.70 \implies \text{CRITICAL\_DUPLICATE\_WARNING}$.
   - $\text{Distance} \le 500\text{m}$ AND $\text{Similarity} \ge 0.50 \implies \text{MODERATE\_OVERLAP\_ALERT}$.
- **Serialization**: `ml_engine/saved_models/duplicate_index.joblib`.

---

## 4. Pipeline 3: Cost Outlier & Schedule of Rates (SOR) Validator (`cost_anomaly.py`)

### 4.1 Problem Formulation
Detect anomalous budget estimates deviating significantly from regional Schedule of Rates (SOR) benchmarks or exhibiting severe expenditure-to-progress divergence.

### 4.2 Hybrid Detection Logic
- **SOR Norm & Z-Score**: Computes category median/mean/std and district cost adjustment factor (`[0.85, 1.25]`), flagging `sor_deviation_pct > 35.0%`.
- **Expenditure-vs-Progress Divergence**: Flags projects with `expenditure_pct >= 50%` and `physical_progress_pct < 25%` (or `expenditure_to_progress_ratio >= 2.5` with `expenditure_pct >= 25%`).
- **Isolation Forest Pipeline**: `StandardScaler` + `IsolationForest(contamination=0.05, n_estimators=150, random_state=42)` on `estimated_cost_log`, `cost_to_duration_ratio`, `sor_deviation_ratio`, `expenditure_to_progress_ratio`, and `category_encoded`, flagging `decision_function < -0.15`.
- **Serialization**: `ml_engine/saved_models/cost_model.joblib`.

---

## 5. Pipeline 4: Payment Anomaly & Tranche Pattern Detector (`payment_anomaly.py`)

### 5.1 Irregular Disbursement Rules
Supports both project summary payloads and granular payment tranche logs (supporting ISO `YYYY-MM-DD` and Indian `DD/MM/YYYY` dates):
1. **March-Rush Spending (`MARCH_RUSH_SPENDING`)**: Flags when $\ge 40\%$ of disbursed funds are released in March (right before March 31 fiscal year-end) and represent $\ge 25\%$ of sanctioned cost.
2. **Milestone-Skipping Payments (`MILESTONE_SKIPPING_PAYMENT`)**: Flags when $\ge 90\%$ of sanctioned funds are disbursed while `physical_progress_pct < 50%`.
3. **Unverified Vendor Burst (`UNVERIFIED_VENDOR_BURST`)**: Flags $\ge 4$ tranches within a 30-day window (or summary `tranche_count >= 4`) to an unverified or low-rated (`efficiency_rating < 3.0`) agency.
4. **Over-Disbursement (`OVER_DISBURSEMENT`)**: Integrates Member 2's `is_over_disbursed` / `has_unmatched_expenditure` reconciliation flags.

---

## 6. Hybrid Risk Engine, XAI & Continuous Feedback Loop (`ml_engine/risk_engine/`)

### 6.1 Composite Scoring & Four-Tier Stratification (`scoring.py`)
- **Weighted ML Base Score**: Aggregates normalized `[0, 1]` signals across Cost (`0.30`), Delay (`0.25`), Duplicate (`0.25`), and Payment (`0.20`), plus bounded deterministic governance rules (`UNSANCTIONED_EXPENDITURE`, `MISSING_AGENCY_IN_EXECUTION`, `GEO_BOUNDARY_OUTLIER`, `STALLED_WORK_STATUS`, `LOW_EFFICIENCY_AGENCY`).
- **Non-Dilution Escalation Floors**: Prevents severe single-domain triggers (such as `CRITICAL_DUPLICATE_WARNING`, stagnant progress + expenditure divergence, `>=100%` SOR inflation, or `MILESTONE_SKIPPING_PAYMENT`) from being diluted by zeros in unrelated modules. Proportional scaling preserves factor ordering when uncapped sums exceed `100.0`.
- **Official Risk Tiers**:
  - `0.00 – 30.00` $\rightarrow$ `LOW` (Green, Routine monitoring)
  - `30.01 – 60.00` $\rightarrow$ `MEDIUM` (Yellow, Periodic review)
  - `60.01 – 80.00` $\rightarrow$ `HIGH` (Orange, Nodal officer inspection recommended)
  - `80.01 – 100.00` $\rightarrow$ `CRITICAL` (Red, Immediate audit flag)

### 6.2 Explainable AI, Remedial Generator & Feedback Loop
- **Design Principle 7 (`explainer.py`)**: Uses neutral audit-review terminology enforced by `FORBIDDEN_ACCUSATORY_PATTERN` / `sanitize_advisory_text()`, outputting `anomaly_summary`, `xai_explanation`, metric-backed `evidence_items`, and `factor_breakdown` JSONB (relative weights summing to `100.0%`).
- **Remedial Action Checklist (`remedial.py`)**: Maps active detection & governance triggers to role-assigned priority steps (`IMMEDIATE`, `HIGH`, `MEDIUM`, `ROUTINE`) across field geotag inspections, convergent scheme checks (PMGSY, JJM, SBM, etc.), BoQ/SOR audits, and tranche holds.
- **Continuous Feedback Loop (`feedback.py`)**: Logs `CONFIRMED_ANOMALY`, `FALSE_POSITIVE`, and `RESOLVED` verdicts in an append-only JSONL ledger, computes domain precision/FP rates, applies idempotent watermarked calibration (`last_calibrated_feedback_count`) within safe guardrails, and invokes `train_and_save_models()` + service cache refresh on retraining.

---

## 7. Actual Directory Layout (`ml_engine/`)

```text
ml_engine/
├── requirements.txt                      # pandas, numpy, scikit-learn, scipy, joblib, fastparquet
├── data/
│   ├── raw/                              # Baseline raw datasets (gitignored)
│   └── processed/
│       ├── processed_mplads_data.parquet # 2,004 rows, 48 engineered features (Member 2)
│       ├── processed_mplads_data.csv
│       ├── edge_cases_benchmark.parquet  # 4 curated anomaly edge cases (Member 2)
│       └── edge_cases_benchmark.csv
├── preprocessing/                        # Member 2: Cleaning, merging, features & normalization
│   ├── __init__.py
│   ├── cleaning.py
│   ├── reconciliation.py
│   ├── features.py
│   ├── normalization.py
│   └── benchmark_generator.py
├── detection/                            # Member 3: Anomaly & prediction modules
│   ├── __init__.py
│   ├── cost_anomaly.py                   # Subtask 3.1: SOR + divergence + Isolation Forest
│   ├── delay_predictor.py                # Subtask 3.2: Delay regressor/classifier + stagnant rule
│   ├── duplicate_detector.py             # Subtask 3.3: BallTree Haversine + TF-IDF Cosine
│   ├── payment_anomaly.py                # Subtask 3.4: March-rush, milestone-skip & burst rules
│   ├── train.py                          # Subtask 3.5: CLI training & joblib serialization
│   └── inference.py                      # Subtask 3.5: DetectionService & API helper functions
├── risk_engine/                          # Member 4: Hybrid 0-100 risk engine, XAI & feedback loop
│   ├── __init__.py
│   ├── scoring.py                        # Subtasks 4.1-4.2: Hybrid scorer & 4-tier classification
│   ├── explainer.py                      # Subtask 4.3: Design Principle 7 XAI & factor weights
│   ├── remedial.py                       # Subtask 4.4: Context-aware remedial action generator
│   ├── feedback.py                       # Subtask 4.5: Reviewer feedback ledger & calibration loop
│   └── service.py                        # Unified RiskEngineService & AIRiskAssessment ORM mapper
├── saved_models/                         # Serialized models (generated by train.py; *.joblib gitignored)
│   ├── .gitkeep
│   ├── training_metrics.json             # Latest training & edge-case verification summary
│   ├── cost_model.joblib
│   ├── delay_model.joblib
│   └── duplicate_index.joblib
└── tests/                                # 54 unit & integration tests across M2, M3 & M4
    ├── test_cleaning.py
    ├── test_reconciliation.py
    ├── test_features.py
    ├── test_normalization.py
    ├── test_benchmark_pipeline.py
    ├── test_cost_anomaly.py
    ├── test_delay_predictor.py
    ├── test_duplicate_detector.py
    ├── test_payment_anomaly.py
    ├── test_inference_service.py
    ├── test_risk_scoring.py
    ├── test_xai_explainer.py
    ├── test_remedial_actions.py
    ├── test_feedback_loop.py
    └── test_risk_engine_integration.py
```

---

## 8. Modular Inference & Risk Engine Interfaces

FastAPI routers (Member 1) and the Risk Engine (Member 4) can call either `DetectionService` or module-level helpers (auto-training if `.joblib` artifacts are absent):

- `detect_cost_anomaly(project)` $\rightarrow$ `CostAnomalyResult` dict
- `predict_delay(project)` $\rightarrow$ `DelayPredictionResult` dict (aligned with `POST /api/v1/ai/predict-delay`)
- `detect_duplicates(project, radius_meters=500.0, min_similarity=0.50)` $\rightarrow$ `DuplicateDetectionResult` dict (aligned with `POST /api/v1/ai/detect-duplicates`)
- `detect_payment_anomaly(project, payments=None)` $\rightarrow$ `PaymentAnomalyResult` dict
- `analyze_project(project, payments=None)` $\rightarrow$ Unified bundle containing all 4 detection dicts, `summary_flags` (mapped to `AIRiskAssessment` columns), and `ai_precheck` (for `POST /api/v1/projects`).

### 8.1 Hybrid Risk Engine & XAI Service (`ml_engine/risk_engine/service.py`)
Member 1's FastAPI gateway can invoke `RiskEngineService` or module-level helpers:
- `assess_project_risk(project, payments=None)` $\rightarrow$ Full 0–100 score, `LOW`/`MEDIUM`/`HIGH`/`CRITICAL` tier metadata, Design Principle 7 XAI narrative & `factor_breakdown`, prioritized `remedial_actions`, and `ai_risk_assessment_record` mapped 1:1 to `AIRiskAssessment` columns.
- `assess_projects_batch(df, payments_df=None)` $\rightarrow$ Vectorized batch risk assessment across project DataFrames.
- `submit_reviewer_feedback(...)`, `get_feedback_summary()`, and `recalibrate_risk_engine(...)` $\rightarrow$ Flowchart Box 8 feedback intake (`CONFIRMED_ANOMALY`, `FALSE_POSITIVE`, `RESOLVED`), precision telemetry, and bounded weight/threshold calibration & retraining.
