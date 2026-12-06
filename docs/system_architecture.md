# System Architecture

> Status: **PROPOSED**. Implemented today: FastAPI foundation only (`app/main.py`, config, logging, health route, schemas). Everything below is planned.

## Architecture diagram

```mermaid
flowchart TB
  subgraph FE[Frontend dashboard - React/Vite/TS]
    UI[Pages and components]
  end
  subgraph BE[FastAPI backend]
    API[API routes - thin]
    SVC[Services - orchestration]
    subgraph ENG[Engines - pure Python, no web imports]
      ING[1 Ingestion]
      PRE[2 Preprocessing]
      ANO[3 Anomaly detection]
      CD[4 Causal discovery]
      RCA[5 Root cause analysis]
      SIM[6 Intervention simulation]
      REC[7 Recommendation]
      EXP[8 Explainability]
    end
    GEN[Synthetic data generator]
    DB[(SQLite + data files)]
  end
  UI -- REST/JSON --> API --> SVC
  SVC --> ING --> PRE --> ANO --> CD --> RCA --> SIM --> REC --> EXP
  GEN --> ING
  SVC <--> DB
```

## Analysis sequence

```mermaid
sequenceDiagram
  participant U as Dashboard
  participant A as API
  participant S as AnalysisService
  participant E as Engines
  participant D as Storage
  U->>A: POST /analysis/run (dataset_id, kpi, config)
  A->>S: create AnalysisRun (status=running)
  A-->>U: 202 analysis_id
  S->>E: preprocess, detect anomalies
  S->>E: discover graph, rank root causes
  S->>E: simulate and recommend, explain
  E-->>S: typed result objects
  S->>D: persist results, status=completed
  U->>A: GET /analysis/{id} (poll), then results endpoints
```

## Components

| # | Component | Responsibility | Input → Output | Depends on |
|---|---|---|---|---|
| 1 | Data Ingestion Engine | Parse and validate CSV metrics, events, metadata | files → `RawDataset` | pandas |
| 2 | Preprocessing Engine | Align, resample, impute, scale on baseline | `RawDataset` → `CleanDataset` | 1 |
| 3 | Anomaly Detection Engine | Per-variable anomaly flags, onset times, KPI anomaly window | `CleanDataset` → `AnomalyReport` | 2, scikit-learn |
| 4 | Causal Discovery Engine | Lagged CI-test discovery, constraints, bootstrap confidence | `CleanDataset` (+ metadata) → `CausalGraph` | 2, scipy, networkx |
| 5 | Root Cause Analysis Engine | Mechanism-shift scoring, onset precedence, counterfactual check | graph + anomalies → `RootCauseRanking` | 3, 4, 6 (fitted equations) |
| 6 | Intervention Simulation Engine | Fit structural equations; simulate `do()` and counterfactuals | graph + data + intervention → `SimulationResult` | 4 |
| 7 | Recommendation Engine | Search minimal-cost action meeting recovery goal | simulations + costs → `Recommendation[]` | 6 |
| 8 | Explainability Layer | Template NL explanation, assumptions, confidence summary | all results → `Explanation` | 3–7 |
| 9 | FastAPI Backend | HTTP, validation, orchestration, persistence, error envelope | requests → responses | all engines via services |
| 10 | Frontend Dashboard | Visualise and drive the workflow | REST → UI | 9 |
| – | Synthetic Data Generator | Seeded SCM simulation with ground truth and fault injection | scenario config → dataset + truth | numpy |

## Data flow and typed contracts

Engines exchange **plain typed objects** (dataclasses/Pydantic models in `app/models/domain.py`), never HTTP objects or ORM rows. Services convert domain objects to API schemas and DB rows.

## API communication

JSON over REST under `/api/v1`. Long analysis runs execute in a FastAPI background task; the client polls `GET /analysis/{id}` for `status`. Errors use the Phase 0 `ErrorResponse` envelope.

## Independent testability

- Engines take a DataFrame + config and return a result object: unit-testable with the generator and a fixed seed, no server or DB.
- Services tested with an in-memory SQLite.
- API tested with `TestClient` and stub services.
- Evaluation harness (`evaluation/`) runs the whole pipeline against ground truth, independent of the UI.

## Cross-cutting rules

- One seed per analysis; config snapshot stored with the run.
- Engines never import FastAPI or SQLAlchemy.
- Every causal output carries `confidence` and the list of assumptions it relies on.
