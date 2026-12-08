# MPLAD-AI: Execution Order & Branch Synchronization Timeline
**Preventing Team Mismatches, Merge Conflicts & Broken Dependencies**  
**Smart India Hackathon 2026 | Problem Statement ID: 26102**

---

## 1. Master Chronological Execution Flowchart

To prevent data mismatches and broken APIs, team members execute and push their tasks in **4 Sequential Waves**. Nobody should jump to a dependent task before the foundation is verified and merged into `main`.

```mermaid
flowchart TD
    classDef lead fill:#e1f5fe,stroke:#0288d1,stroke-width:2px;
    classDef data fill:#fff3e0,stroke:#f57c00,stroke-width:2px;
    classDef ml fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px;
    classDef ui fill:#e8f5e9,stroke:#388e3c,stroke-width:2px;
    classDef gate fill:#ffebee,stroke:#d32f2f,stroke-width:3px;

    subgraph W1["Wave 1: Data Contracts & Foundations (COMPLETED)"]
        M1_1["Member 1 (Leader - main) [SUBTASKS 1.1-1.5 COMPLETED]\n• PostgreSQL / Neon Schema (1.2)\n• ETL & Ingestion Service (1.3)\n• REST Gateway & RBAC Security (1.4)\n• E2E Integration & CI Pipeline (1.5)"]:::lead
        M2_1["Member 2 (PR #2 merged to main) [SUBTASKS 2.1-2.5 COMPLETED]\n• Cleaning, Reconciliation & Normalization\n• Feature Engineering & Benchmark Generator\n• Exports processed_mplads_data.parquet"]:::data
        M56_1["Members 5 & 6 (frontend)\n• React 18 + Vite Setup\n• Layout Shell & Initial Dashboard"]:::ui
    end

    G1{{"GATE 1: Verified & Merged M1, M2 into main (DONE)"}}:::gate
    W1 --> G1

    subgraph W2["Wave 2: Core ML Detection Models & Frontend Modules"]
        M3_1["Member 3 (feature/m3-detection-models) [SUBTASKS 3.1-3.5 COMPLETED]\n• Cost, Delay, Duplicate & Payment Detectors\n• Serializes cost_model, delay_model, duplicate_index (.joblib)\n• Exposes DetectionService & modular inference API"]:::ml
        M5_1["Member 5 (feature/m5-dashboard-analytics) [SUBTASKS 5.1-5.5 COMPLETED]\n• Auth Context, Executive KPIs & SC/ST Quota Meters\n• Multi-Filter Project Explorer, Recharts Analytics & PDF/Excel/CSV Exports"]:::ui
        M6_1["Member 6 (feature/m6-gis-project-dossier)\n• Leaflet India GIS Map Setup\n• Boundary & Marker Layers"]:::ui
    end

    G1 --> W2
    M2_1 -->|"Feeds processed_mplads_data.parquet"| M3_1
    W2 --> G2{{"GATE 2: Verify & Merge M3, M5/6 into main"}}:::gate

    subgraph W3["Wave 3: Risk Engine & API Integration"]
        M4_1["Member 4 (feature/m4-risk-engine-xai) [SUBTASKS 4.1-4.5 COMPLETED]\n• 0-100 Hybrid Scoring Engine\n• 4 Tiers: Low/Med/High/Critical\n• Explainable AI (XAI) & Feedback Loop"]:::ml
        M1_2["Member 1 (Leader)\n• Connects ML & Risk Models to FastAPI\n• /api/v1/ai/* & project precheck routes"]:::lead
    end

    G2 --> W3
    M3_1 -.->|"Feeds detection outputs"| M4_1
    M4_1 -.->|"Feeds risk formulas"| M1_2
    W3 --> G3{{"GATE 3: Verify & Merge M4 & M1 into main"}}:::gate

    subgraph W4["Wave 4: Full UI Connect & Final Polish"]
        M5_2["Member 5 (feature/m5-dashboard-analytics)\n• Connects Live KPIs & Explorer Table\n• PDF / Excel Export Suite"]:::ui
        M6_2["Member 6 (feature/m6-gis-project-dossier)\n• Connects 4-Color Map Pins (Green/Yellow/Orange/Red)\n• Builds Detailed Dossier & XAI Evidence Card"]:::ui
    end

    G3 --> W4
    M1_2 -.->|"Live REST API Endpoints"| M5_2
    M1_2 -.->|"Live Geo & Risk Endpoints"| M6_2
    W4 --> G4{{"GATE 4: Final End-to-End Test & Hackathon Pitch Ready"}}:::gate
```

---

## 2. Who Waits for Whom? (Strict Dependency Rules)

To prevent breaking code:

1. **Member 3 (ML Detection Models) depended on Member 2 (Feature Engineering) — COMPLETED:**  
   - Member 2 produced `ml_engine/data/processed/processed_mplads_data.parquet` and `edge_cases_benchmark.parquet` (`Subtasks 2.1–2.5`).
   - Member 3 implemented Cost, Delay, Duplicate, and Payment detectors plus serialized `.joblib` models and `ml_engine/detection/inference.py` (`Subtasks 3.1–3.5`).
2. **Member 4 (Risk Engine) depends on Member 3 (Detection Models):**  
   - Member 4 consumes `ml_engine.detection.inference.analyze_project(...)` outputs (`cost_anomaly_score`, `predicted_delay_days`, `delay_probability`, `duplicate_similarity_score`, `payment_anomaly_score`) to compute the 0–100 composite risk score and XAI reasoning.
3. **Member 1 (Backend AI Routes) depends on Member 3 & Member 4:**  
   - Member 1 exposes `/api/v1/ai/predict-delay`, `/api/v1/ai/detect-duplicates`, and `/api/v1/ai/risk-assessment` once Risk Engine integration is ready.
4. **Members 5 & 6 (Frontend) can build UI in parallel with Mock Data:**  
   - Frontend developers design components, tables, and maps using mock JSON during Waves 1–2 and switch to live APIs in Wave 4.

---

## 3. Step-by-Step Push & Pull Instructions for Teammates

### Rule: Always Pull Latest `main` Before Pushing!
Whenever a Gate is merged, all teammates must run:
```bash
git checkout <your-branch>
git pull origin main
```

### Example Workflow for Feature Branches:
```bash
git checkout -b feature/m3-detection-models
git add ml_engine/detection/ ml_engine/tests/
git commit -m "feat(detection): implement delay predictor and duplicate detection"
git push -u origin feature/m3-detection-models
```

Then notify the Team Leader:
> *"I have pushed my subtask to `feature/m3-detection-models`. Ready for verification."*
