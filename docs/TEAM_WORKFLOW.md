# MPLAD-AI: Git Branching Strategy & Team Workflow
**SIH 2026 Problem Statement ID: 26102 | 6-Member Engineering Team**

---

## 1. Git Branching Strategy (Trunk-Based Development)

We adopt a structured feature-branch workflow targeting `main` (or a `develop` integration branch when active) to ensure rapid iteration during hackathons while keeping `main` deployable and demo-ready.

```mermaid
gitGraph
    commit id: "Initial Commit"
    commit id: "M1: Backend & ETL"
    branch feature/m2-data-preprocessing
    checkout feature/m2-data-preprocessing
    commit id: "Subtasks 2.1-2.5"
    checkout main
    merge feature/m2-data-preprocessing id: "PR #2"
    branch feature/m3-detection-models
    checkout feature/m3-detection-models
    commit id: "Subtasks 3.1-3.5"
    checkout main
    merge feature/m3-detection-models
```

### Branch Responsibilities
1. **`main`**:
   - Production / Hackathon Demo ready.
   - Receives Pull Requests from verified `feature/*` branches after tests pass.
   - Always in a working, deployable state.
2. **`feature/<member-id>-<short-description>`**:
   - Dedicated working branches per member matching [TEAM_TASK_ALLOCATION.md](TEAM_TASK_ALLOCATION.md):
     - Member 1: `feature/m1-architecture-ingestion`
     - Member 2: `feature/m2-data-preprocessing`
     - Member 3: `feature/m3-detection-models`
     - Member 4: `feature/m4-risk-engine-xai`
     - Member 5: `feature/m5-dashboard-analytics`
     - Member 6: `feature/m6-gis-project-dossier`
3. **`fix/<issue-description>`**:
   - Fast resolution of bugs discovered during integration or testing.

---

## 2. Commit Message Standard (Conventional Commits)

All team members must write descriptive commit messages following the Conventional Commits format:
`<type>(<scope>): <short description in present tense>`

### Types
- `feat`: A new user-facing feature, ML module, or API endpoint.
  - *Example*: `feat(detection): implement Subtask 3.3 NLP and geospatial duplicate project detector`
- `fix`: A bug fix.
  - *Example*: `fix(ml): handle ISO vs dayfirst mixed-date parsing cleanly`
- `docs`: Documentation updates or additions.
  - *Example*: `docs(tasks): mark Member 3 Subtasks 3.1-3.5 as completed`
- `style`: Formatting, missing semicolons, Tailwind styling tweaks.
  - *Example*: `style(ui): update color tokens for collector dashboard status badges`
- `refactor`: Code restructuring without changing functional behavior.
  - *Example*: `refactor(db): extract database session dependency into deps.py`
- `test`: Adding or updating unit/integration tests.
  - *Example*: `test(backend): add pytest cases for jwt auth and rbac guards`
- `chore`: Dependency updates, tooling, Dockerfile changes.
  - *Example*: `chore(ml): add ml_engine requirements`

---

## 3. Pull Request (PR) Rules & Review Workflow

1. **Pull Before Branching**: Always run `git checkout main && git pull origin main` before creating a new feature branch.
2. **Atomic Commits & PRs**: Commit per subtask with descriptive Conventional Commit messages.
3. **Automated Verification**:
   - Backend PRs must pass `python -m unittest discover -s tests -v` (or `pytest`) inside `backend/`.
   - ML Engine PRs must pass `python -m unittest discover -s ml_engine/tests -v`.
   - Frontend PRs must pass `npm run build` inside `frontend/`.
4. **Mandatory Approval**:
   - Every PR requires review/approval from a peer or Member 1 (Lead).
   - Schema modifications (`backend/app/models/`) require explicit sign-off from Member 1 (System Architect).
5. **Clean Merge**:
   - Merge verified feature branches via PR once tests pass.

---

## 4. Pull Request Description Template

```markdown
## Description
<!-- What does this PR do? Briefly describe the changes. -->

## Member Role & Module
- [ ] Member 1: System Architecture, Ingestion & API Gateway (`backend/`)
- [ ] Member 2: Data Preprocessing & Feature Engineering (`ml_engine/preprocessing/`)
- [ ] Member 3: Detection Modules (`ml_engine/detection/`)
- [ ] Member 4: Risk Scoring Engine & Explainable AI (`ml_engine/risk_engine/`)
- [ ] Member 5: Frontend Lead — Dashboard, Analytics & Exports (`frontend/`)
- [ ] Member 6: Frontend & GIS Specialist — India Map & Project Dossier (`frontend/`)

## Testing Done
<!-- How was this tested? (e.g. unittest, pytest, npm run build, manual verification) -->

## Checklist
- [ ] Code follows project formatting standards.
- [ ] No hardcoded secrets or API keys introduced.
- [ ] Documentation updated if relevant.
```

---

## 5. Team Communication & Handoff Milestones

- **Daily Standup (15 Minutes)**:
  1. What did I complete yesterday?
  2. What am I building today?
  3. Are there any blocking dependencies (e.g., waiting for an API contract or schema update)?
- **Handoff Milestones**:
  - **Backend & Schema Freeze (Completed)**: Member 1 provides SQLAlchemy 2.0 ORM models, ingestion service, and core REST gateway.
  - **Processed Dataset Freeze (Completed)**: Member 2 exports `processed_mplads_data.parquet` and `edge_cases_benchmark.parquet`.
  - **Detection Models Freeze (Completed)**: Member 3 exports `.joblib` weights via `ml_engine/detection/train.py` and exposes `ml_engine/detection/inference.py`.
  - **Risk Engine & XAI Freeze (Completed)**: Member 4 implements `ml_engine/risk_engine/` (`RiskEngineService`, `assess_project_risk`, `build_orm_assessment_payload`, `submit_reviewer_feedback`).
  - **Backend AI API Wiring (Next)**: Member 1 connects `ml_engine.detection.inference` and `ml_engine.risk_engine` to `/api/v1/ai/*` endpoints.
  - **Final Code Freeze**: 24 hours before demo presentation.
