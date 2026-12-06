# Development Roadmap

> Status: **PROPOSED**. Phases 2–9 start only after you approve Phase 1. Effort uses S (≈½ day), M (≈1 day), L (≈2 days) for a small team; adjust once the deadline is known.

## Target folder structure

```
backend/
  app/
    core/            config.py, logging_config.py            (exists)
    api/routes/      health.py (exists), datasets.py, analysis.py, causal.py, interventions.py, recommendations.py
    schemas/         common.py (exists), dataset.py, analysis.py, causal.py, intervention.py, recommendation.py
    services/        dataset_service.py, analysis_service.py
    engines/
      ingestion/  preprocessing/  anomaly/  causal/  rootcause/  intervention/  recommendation/  explain/
    datagen/         cloud_service.py (SCM simulator + ground truth)
    models/          domain.py (typed engine objects), orm.py (SQLAlchemy tables)
    database/        session.py
  tests/             mirrors app/ (tests/engines/..., tests/api/...)
frontend/
  src/ components/ pages/ services/ hooks/ types/
evaluation/          run_benchmark.py, results/
datasets/            generated data (git-ignored)
docs/
```

## Roadmap

```mermaid
flowchart LR
  P1[1 Plan] --> P2[2 Data] --> P3[3 Anomaly] --> P4[4 Causal] --> P5[5 What-if]
  P5 --> P6[6 Backend integration] --> P7[7 Frontend] --> P8[8 Explainability] --> P9[9 Test and demo]
```

### Phase 2 — Data Engineering (M–L)
- **Objective:** reliable data in, reproducible synthetic ground truth.
- **Deliverables:** ingestion + preprocessing engines, `datagen/cloud_service.py`, truth JSON, SQLAlchemy models, dataset endpoints (upload, demo, list, detail).
- **Tech:** pandas, numpy, SQLAlchemy, python-multipart.
- **Depends on:** Phase 1 approval.
- **Done when:** same seed gives identical CSV; uploads validated; unit tests pass; demo dataset visible via API.

### Phase 3 — Anomaly Detection (S–M)
- **Objective:** find when and where behaviour deviates.
- **Deliverables:** robust-z, own CUSUM onset, IsolationForest KPI window; `AnomalyReport`.
- **Tech:** numpy, scikit-learn.
- **Depends on:** Phase 2.
- **Done when:** injected fault windows detected with onset within a few steps on all 3 scenarios; low false-alarm rate on the baseline.

### Phase 4 — Causal Inference (L, highest risk)
- **Objective:** lag-aware graph with confidence.
- **Deliverables:** PCMCI-lite discovery, block bootstrap, correlation and Granger baselines, graph scoring vs truth, `evaluation/run_benchmark.py`.
- **Tech:** numpy, scipy, statsmodels, networkx.
- **Depends on:** Phase 2 (3 for windows).
- **Done when:** edge F1 beats correlation baseline on the demo data; the confounder trap edge is absent; results stable across seeds.

### Phase 5 — Intervention and What-if (M–L)
- **Objective:** simulate `do()`, counterfactuals, and root-cause ranking.
- **Deliverables:** structural-equation fitting, simulator, bootstrap ensemble, root-cause scoring, minimal-intervention search.
- **Tech:** numpy, scikit-learn (Ridge).
- **Depends on:** Phases 3–4.
- **Done when:** root cause top-1 on ≥2/3 scenarios and top-3 on all; recommended action restores the KPI in the true simulator; held-out intervention prediction error reported.

### Phase 6 — Backend Integration (M)
- **Objective:** one API drives the whole pipeline.
- **Deliverables:** AnalysisService, background execution, analysis/graph/root-cause/simulate/recommendation endpoints, error handling, API tests.
- **Tech:** FastAPI, SQLAlchemy.
- **Depends on:** Phases 2–5.
- **Done when:** `POST /analysis/run` → poll → all result endpoints return valid data in tests.

### Phase 7 — Frontend Development (L)
- **Objective:** usable dashboard.
- **Deliverables:** Vite + React + TS + Tailwind app; dataset page; anomaly timeline (Recharts); causal graph (React Flow); root-cause table; what-if panel; recommendation card.
- **Tech:** React, Vite, TypeScript, Tailwind, `@xyflow/react`, Recharts.
- **Depends on:** Phase 6 API contract (can start with mocked responses earlier).
- **Done when:** full demo flow works in the browser without the console.

### Phase 8 — Explainability and Intelligence (M)
- **Objective:** trustworthy language and honesty features.
- **Deliverables:** template explanations, assumptions panel, confidence badges, refutation checks (placebo, random common cause), "recommendation withheld" logic.
- **Tech:** Python templates; optional LLM paraphrase (off by default).
- **Depends on:** Phases 4–7.
- **Done when:** every claim in the UI links to evidence; low-confidence cases produce a caution, not a guess.

### Phase 9 — Testing, Deployment and Demo (M)
- **Objective:** a rehearsed, reliable demo.
- **Deliverables:** test pass, benchmark table (ours vs baselines), one-command run scripts for Windows, demo script, backup recorded run, README rewrite.
- **Tech:** pytest, (Vitest optional), PowerShell scripts; Docker only if a hosted demo is needed.
- **Depends on:** all.
- **Done when:** clean-machine run succeeds; demo takes <5 min; failure fallback ready.

## Fallbacks if time runs short

- Phase 4 slips → ship Granger/VAR + tier constraints as the graph and say so.
- Phase 7 slips → one-page dashboard with graph + chart + recommendation only.
- Phase 8 refutation checks → drop the placebo test, keep assumptions panel.
