# CausalTwin / NeuroRoute architecture (as implemented)

> Earlier versions of this file described the Phase 0 "adaptive inference router". The project is now CausalTwin (problem SNH-AI-01: find *why* an industrial line is failing, and what to do). The Phase 1 design docs (`system_architecture.md`, `causal_ai_strategy.md`) remain the design source; this page is what exists in code.

## Pipeline
```
data input ─> data quality ─> anomaly ─> causal discovery ─> root cause ─> confidence ─> what-if ─> optimization ─> recommendation
 (Ph 2)        (Ph 2, 6)      (Ph 3)       (Ph 4)             (Ph 4)       (Ph 6)       (Ph 5)      (Ph 5, 7)       (Ph 5, 6)
```

| Layer | Package | Responsibility |
|---|---|---|
| API | `app/api/routes`, `app/schemas`, `app/services` | thin FastAPI routes, request/response models, services holding state and caches; one `dashboard` route composes the others |
| Data | `app/data/{generators,validation,preprocessing,ingestion,storage}` | synthetic plant with known structural equations and ground truth, validation, cleaning (spike replacement, gap filling), features, storage (SQLite + files) |
| Anomaly | `app/anomaly` | operating-context model (expected value given load/ambient), residual z, robust-z / CUSUM / Mahalanobis, severity, evaluation |
| Causal | `app/causal` | lagged partial-correlation discovery (PCMCI-lite) with block bootstrap, root-cause ranking per incident, evaluation vs ground truth and baselines |
| Intervention | `app/intervention` | per-variable ridge structural model from the graph, do()-operator, bootstrap ensemble, safety/cost model, deterministic grid-search optimizer, explanation, oracle evaluation |
| Reliability | `app/reliability` | sensor diagnostics, evidence-index confidence per component, recommendation confidence |
| Evaluation | `app/evaluation` | conditions (noise, missing, sensor faults, ambient shift), baselines, runner and report builder (Phase 9) |
| Performance | `app/perf` | stage timing, memory, API latency benchmark (Phase 8) |

## Rules the design follows
* **Leakage-free**: labels and the true equations are used only in `evaluation.py`/`run.py`/`app/evaluation`; the engines never see them.
* **Deterministic**: every random stage is seeded; same input and seed give the same output (verified by bit-identical results around the Phase 8 speedups).
* **Honest outputs**: causal edges are hypotheses; confidences are evidence indices; simulated values are labelled observed / model-estimated / simulated counterfactual; costs and limits are illustrative placeholders.
* **Weakest-link confidence**: components are never averaged into one flattering number.

## Where state lives
SQLite (`backend/datasets/...`, git-ignored) holds dataset, run and simulation records; each run's full result is a JSON file. Per-process caches (`InterventionService._engines`, `ReliabilityService._diag`, `InterventionEngine._optimization`) hold only deterministic functions of immutable runs, so reuse cannot change an answer.

## Not in the repository
No frontend, no authentication, no background job queue, no concurrency testing. See `docs/limitations.md`.
