# MVP Scope

> Status: **PROPOSED**. Phase 0 (FastAPI foundation) is the only implemented code today.

## Target workflow

```mermaid
flowchart LR
  A[Data ingestion] --> B[Preprocessing] --> C[Anomaly detection] --> D[Causal discovery]
  D --> E[Root cause identification] --> F[Intervention simulation]
  F --> G[Action recommendation] --> H[Explainable dashboard]
```

## What the MVP WILL implement

| Stage | MVP scope |
|---|---|
| Ingestion | CSV upload of metrics (+ optional events CSV and variable metadata JSON); built-in synthetic scenario generator |
| Preprocessing | Timestamp alignment, fixed-step resampling, forward-fill of short gaps, z-score scaling using the baseline period |
| Anomaly detection | Robust z-score (median/MAD) per variable, CUSUM change-point onset per variable, IsolationForest on the KPI set for the overall window |
| Causal discovery | Lag-aware (≤3 steps) PC-style conditional-independence discovery with partial correlation, temporal + role constraints, block-bootstrap edge confidence |
| Root cause | Mechanism-shift score (residual shift of a variable given its parents) + onset-time precedence + counterfactual recovery check |
| Intervention simulation | Per-node ridge structural equations, forward simulation under `do()`, bootstrap-ensemble uncertainty |
| Recommendation | Search over 1–2 controllable variables for the lowest-cost action that brings the KPI back into its normal band with ≥90% ensemble support |
| Explainability | Template-based natural-language explanation from structured results, plus assumptions and confidence |
| Dashboard | Dataset page, anomaly timeline, causal graph view, root-cause table, what-if panel, recommendation card |
| Evaluation | Ground-truth scoring: edge precision/recall, root-cause top-1/top-3, recommendation correctness, and comparison against a correlation-only baseline |

## What is explicitly OUT of scope (future versions)

- Non-linear / neural causal models, latent-variable discovery (FCI).
- Streaming / real-time ingestion; multi-tenant auth; PostgreSQL.
- Automatic execution of recommended actions.
- LLM-generated explanations (optional later, grounded on structured output only).
- DoWhy / EconML pipelines (DoWhy does not support Python 3.14 today).
- Docker/Kubernetes deployment, user accounts, alerting integrations.

## MVP demo scenario

Synthetic "cloud service" with ~11 variables and 3 injected failures (bad-deploy memory leak, cache invalidation, traffic surge) plus one confounder trap. Details in `dataset_strategy.md`.

## Success criteria

1. Full pipeline runs end-to-end from the dashboard on the demo dataset.
2. Root cause top-1 correct on ≥2 of 3 scenarios, top-3 on all.
3. Graph edge F1 clearly above a correlation-threshold baseline.
4. Recommended intervention, when simulated, restores the KPI in the ground-truth simulator.
5. Every result shows confidence and assumptions.

## Realism check

~11 variables × a few thousand rows keeps discovery fast and statistically feasible. The risky parts are discovery quality on noisy data and frontend time; both have fallbacks listed in `development_roadmap.md`.
