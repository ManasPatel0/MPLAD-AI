# MPLAD-AI: Phased Implementation Roadmap
**SIH 2026 Problem Statement ID: 26102 | 6-Member Engineering Team**

---

## 1. Team Allocation Matrix (Aligned with Flowchart PS 26102)

Each member owns **1 Flowchart Domain and 5 dedicated Subtasks** (Detailed in [TEAM_TASK_ALLOCATION.md](TEAM_TASK_ALLOCATION.md)):

| Member | Title / Role | Flowchart Domain | Primary Deliverables | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Member 1 (Lead)** | System Architect & Backend Lead | 1. Data Sources, 2. Ingestion & Storage, API Gateway | FastAPI Gateway, Docker Compose, Neon/Postgres DB, RBAC, CI/CD | **Completed (1.1–1.5)** |
| **Member 2** | Data Preprocessing Specialist | 3. Data Preprocessing & Feature Engineering | Cleaning Pipelines, Source Integration, Standardized Parquet Dataset | **Completed (2.1–2.5)** |
| **Member 3** | ML Engineer 1 (Detection Specialist)| 4. Analysis & Detection Modules | Cost Anomaly, Delay Regressor, Duplicate (NLP+Geo), Payment Anomaly, Inference Service | **Completed (3.1–3.5)** |
| **Member 4** | ML Engineer 2 (Risk & Explainable AI)| 5. Risk Scoring & 8. Continuous Feedback Loop | 0-100 Hybrid Risk Engine, XAI Reasoning, Remedial Recommendations | **Completed (4.1–4.5)** |
| **Member 5** | Frontend Lead (Dashboards & Reports) | 6. Web Application (KPIs, Explorer, Analytics, Exports) | React 18 + Vite Shell, Executive KPIs, Multi-Filter Explorer, PDF/Excel/CSV Export | **Completed (5.1–5.5)** |
| **Member 6** | Frontend & GIS Specialist (Maps & Dossier)| 6. India GIS Map, Detailed Project Dossier & XAI Views | Interactive Leaflet Map, Flagged Heatmap, Deep-dive Project Dossier | Pending |

---

## 2. Sprint Roadmap (Hackathon Timeline)

```mermaid
gantt
    title MPLAD-AI 6-Member Sprint Plan
    dateFormat  YYYY-MM-DD
    section Phase 1: Foundations
    Scaffold & Environment Setup (M1)       :done,    p1_1, 2026-10-23, 2d
    PostgreSQL Schema & Migrations (M1)     :done,    p1_2, 2026-10-24, 2d
    Data Ingestion & ETL Pipeline (M1)      :done,    p1_2b, 2026-10-25, 2d
    REST API Gateway & RBAC Security (M1)   :done,    p1_2c, 2026-10-26, 2d
    E2E Integration & Demo Suite (M1)       :done,    p1_2d, 2026-10-27, 2d
    Vite + Tailwind Base & Layout (M5, M6)  :active,  p1_3, 2026-10-24, 2d
    section Phase 2: Data & Detection ML
    Cleaning, Merging & Feature Eng (M2)    :done,    p2_1, 2026-10-24, 2d
    Benchmark & Edge Case Parquet (M2)      :done,    p2_2, 2026-10-26, 1d
    Cost, Delay, Duplicate & Payment ML (M3):done,    p2_3, 2026-10-27, 2d
    Model Serialization & Inference API (M3):done,    p2_4, 2026-10-29, 1d
    section Phase 3: Risk Engine & API Wiring
    Hybrid 0-100 Risk Engine & XAI (M4)     :done,    p3_1, 2026-10-30, 2d
    Connect ML & Risk Routes in FastAPI (M1):active,  p3_2, 2026-10-31, 2d
    section Phase 4: Dashboards, GIS & Hardening
    Executive KPIs, Explorer & Exports (M5) :done,    p4_1, 2026-11-01, 2d
    India GIS Map & Project Dossier (M6)    :         p4_2, 2026-11-01, 2d
    Docker Orchestration & Load Test (M1)   :         p4_3, 2026-11-03, 1d
    section Phase 5: Demo & Pitch
    Demo Scenarios & Presentation (All)     :         p5_1, 2026-11-04, 2d
```

---

## 3. Phase-by-Phase Task Breakdown & Acceptance Criteria

### Phase 1: Architecture, Setup, Ingestion & Core API (Completed — Member 1)
- **Objective**: Establish consistent, unblocked development environments across frontend, backend, and ML pipelines.
- **Member 1 (Lead)**:
  - Configured root directory structure, environment templates (`.env.example`), CI pipeline (`.github/workflows/ci.yml`), and multi-container `docker-compose.yml`.
  - Implemented 11 normalized SQLAlchemy 2.0 ORM models, Neon Cloud PostgreSQL connection pooling (`pool_pre_ping=True`, `pool_recycle=300`), and ETL ingestion endpoints (`/api/v1/ingest/*`).
  - Implemented JWT authentication, RBAC guards, and core REST routers (`/api/v1/auth`, `/api/v1/projects`, `/api/v1/analytics`, `/api/v1/health`).
- **Milestone 1 Acceptance**:
  - `docker compose up` starts PostgreSQL, FastAPI, and Vite React with working `/api/v1/health`.
  - Frontend shell renders at `http://localhost:5173`.

---

### Phase 2: Data Preprocessing & Detection ML Pipelines (Completed — Members 2 & 3)
- **Objective**: Produce clean, feature-engineered datasets and trained anomaly detection pipelines ready for Risk Scoring and FastAPI integration.
- **Member 2 (Data Preprocessing Specialist — Completed)**:
  - Implemented `ml_engine/preprocessing/` (`cleaning.py`, `reconciliation.py`, `features.py`, `normalization.py`, `benchmark_generator.py`).
  - Exported `processed_mplads_data.parquet` (2,004 rows, 48 engineered features) and `edge_cases_benchmark.parquet` (4 curated edge cases).
- **Member 3 (ML Engineer 1 — Detection Specialist — Completed)**:
  - Implemented `CostAnomalyDetector` (category/district SOR >35% norm, fund-vs-progress divergence, Isolation Forest) in `ml_engine/detection/cost_anomaly.py`.
  - Implemented `DelayPredictor` (`RandomForestRegressor` / `HistGradientBoostingRegressor` achieving validation MAE 11.924 days <= 18-day target, plus stagnant work detection) in `ml_engine/detection/delay_predictor.py`.
  - Implemented `DuplicateDetector` (`BallTree` Haversine 500m/300m spatial filter + 1–3 n-gram TF-IDF cosine similarity) in `ml_engine/detection/duplicate_detector.py`.
  - Implemented `PaymentAnomalyDetector` (March-rush spending, milestone-skipping payments, unverified vendor burst, over-disbursement) in `ml_engine/detection/payment_anomaly.py`.
  - Serialized trained pipelines (`cost_model.joblib`, `delay_model.joblib`, `duplicate_index.joblib`) via `ml_engine/detection/train.py` and exposed `DetectionService` & modular functions in `ml_engine/detection/inference.py`.
- **Milestone 2 Acceptance**:
  - `python -m unittest discover -s ml_engine/tests -v` passes all 25 preprocessing, detection, and inference tests.
  - All 4 curated edge cases (`DUPLICATE_PROPOSAL`, `COST_INFLATION`, `STAGNANT_PROGRESS`) are detected deterministically.

---

### Phase 3: Hybrid Risk Engine, XAI & Backend AI Gateway (In Progress — Members 4 & 1)
- **Objective**: Aggregate Member 3's detection outputs into transparent 0–100 risk scores, human-readable XAI diagnostics, and live FastAPI `/api/v1/ai/*` endpoints.
- **Member 4 (ML Engineer 2 — Risk & XAI — Completed)**:
  - Implemented `ml_engine/risk_engine/` (`scoring.py`, `explainer.py`, `remedial.py`, `feedback.py`, `service.py`) combining Member 3 signals and deterministic governance rules into a 0–100 score and 4 risk tiers (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`).
  - Implemented Design Principle 7 neutral XAI explanations (`factor_breakdown` JSONB + evidence items), context-aware remedial checklists, reviewer feedback loop (`CONFIRMED_ANOMALY`, `FALSE_POSITIVE`, `RESOLVED`) with bounded calibration/retraining hooks, and `build_orm_assessment_payload()` for `AIRiskAssessment`.
- **Member 1 (Lead — Next)**:
  - Wire `ml_engine.detection.inference` and `ml_engine.risk_engine` into `/api/v1/ai/predict-delay`, `/api/v1/ai/detect-duplicates`, `/api/v1/ai/fund-forecast`, and `POST /api/v1/projects` `ai_precheck`.
  - Persist predictions into `ai_risk_assessments`.
- **Milestone 3 Acceptance**:
  - Submitting a duplicate or cost-inflated proposal triggers real-time AI pre-check flags and persists an `AIRiskAssessment` record with XAI reasoning.

---

### Phase 4: Dashboards, India GIS Map, Citizen Portal & Hardening (Members 5, 6 & 1)
- **Objective**: Connect executive dashboards, multi-parametric project explorer, interactive India GIS map, deep-dive dossier, and PDF/Excel export tools to live APIs.
- **Member 5 (Frontend Lead — Completed)**:
  - Implemented JWT `AuthContext`, `/login` portal, `ProtectedRoute`, and responsive desktop/mobile shell (`Header`, `Sidebar`).
  - Built executive summary KPIs, 15% SC / 7.5% ST statutory quota compliance meters (`QuotaComplianceCard`), `/funds` tracker (`FundsQuotaPage`), Recharts pacing/sector/agency/risk-histogram visualizations (`ExpenditureChart`, `AnalyticsCharts`, `/analytics`), multi-filter project explorer (`/projects`, `ProjectTable`), and PDF/Excel/CSV export suite (`exportReports.ts`).
- **Member 6 (Frontend & GIS Specialist)**:
  - Build interactive Leaflet India GIS map with 4-tier color-coded risk pins (`Green`, `Yellow`, `Orange`, `Red`), project dossier view, XAI evidence panel, and role-specific mobile-responsive views.
- **Member 1 (Lead)**:
  - End-to-end Docker Compose verification and load testing.

---

### Phase 5: Demo Rehearsal, Edge Case Curation & Pitch (All Team Members)
- **Objective**: Rehearse live 5-minute demonstration flow covering Duplicate Prevention, Cost/Delay Risk Triage, XAI Remedial Actions, and Statutory SC/ST Equity Compliance.
