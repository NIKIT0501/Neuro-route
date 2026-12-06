# API Design

> Status: **PROPOSED**. Only `GET /` and `GET /api/v1/health` exist today (Phase 0).

## Conventions

- Base path `/api/v1`. JSON, UTF-8, ISO-8601 UTC timestamps, UUID string ids.
- **Refinement of your list:** health stays at `GET /api/v1/health` (already built and tested), not `/health`.
- Errors use the existing envelope: `{"error": str, "message": str, "detail": str | null}`.
- Long jobs: `POST /analysis/run` returns **202** and the client polls.
- Status values: `pending | running | completed | failed`.

## Endpoints

### 1. `GET /api/v1/health` — implemented
Liveness. Response `HealthResponse {status, service, version}`. Errors: none.

### 2. `POST /api/v1/datasets/upload`
Upload metrics and optional events/metadata (multipart).
- Request: `metrics_file` (CSV, required) · `events_file` (CSV, optional) · `metadata_file` (JSON, optional) · form `name` (str).
- Response 201: `DatasetOut {id, name, n_rows, n_variables, start, end, step_seconds, variables[], created_at}`.
- Errors: 400 missing/invalid timestamp column · 413 file too large · 415 unsupported type · 422 schema/metadata validation failure.

### 3. `POST /api/v1/datasets/demo`
Generate the synthetic scenario (also stores ground truth).
- Request: `{scenario: "cloud_service", seed: int = 42, n_steps: int = 5000, fault: "memory_leak" | "cache_invalidation" | "traffic_surge"}`.
- Response 201: `DatasetOut` (+ `has_ground_truth: true`).
- Errors: 422 unknown scenario/fault.

### 4. `GET /api/v1/datasets`
List datasets. Response: `{items: DatasetOut[]}`. Errors: none.

### 5. `GET /api/v1/datasets/{dataset_id}`
Dataset detail incl. variable metadata and a downsampled preview series.
- Response: `DatasetDetail {…DatasetOut, variables: VariableOut[], preview: {timestamps[], series{name: number[]}}}`.
- Errors: 404 dataset not found.

### 6. `POST /api/v1/analysis/run`
Start the full pipeline.
- Request: `{dataset_id, kpi: str, baseline_window?: [start, end], anomaly_window?: [start, end] | null (auto-detect), max_lag: int = 3, n_bootstrap: int = 50, seed: int = 42}`.
- Response 202: `AnalysisOut {id, dataset_id, status, created_at}`.
- Errors: 404 dataset · 422 kpi not in dataset / bad windows / too few rows for baseline.

### 7. `GET /api/v1/analysis/{analysis_id}`
Status and summary.
- Response: `AnalysisDetail {id, status, progress_stage, config, started_at, finished_at, error_message?, summary?: {n_anomalies, top_root_cause, top_recommendation}}`.
- Errors: 404.

### 8. `GET /api/v1/analysis/{analysis_id}/anomalies`
- Response: `{kpi_windows: [{start, end, severity}], variables: [{name, onset, severity, series_ref}]}`.
- Errors: 404 · 409 analysis not completed.

### 9. `GET /api/v1/causal-graph/{analysis_id}`
- Response: `CausalGraphOut {nodes: [{id, role, anomalous: bool}], edges: [{source, target, lag, strength, sign, confidence, oriented: bool}], assumptions: str[]}`.
- Errors: 404 · 409 not completed.

### 10. `GET /api/v1/root-causes/{analysis_id}` *(added)*
- Response: `{items: [{variable, score, mechanism_shift, onset_precedence, counterfactual_recovery, confidence, evidence: str[]}]}` sorted by score.
- Errors: 404 · 409.

### 11. `POST /api/v1/interventions/simulate`
Run a what-if.
- Request: `{analysis_id, interventions: [{variable, value, start, duration_steps}], horizon_steps: int = 120}`.
- Response: `SimulationOut {kpi: {timestamps[], factual[], counterfactual[], lower[], upper[]}, recovery_fraction, within_normal_band_probability, affected_variables[]}`.
- Errors: 404 analysis · 409 not completed · 422 variable not controllable/unknown or value outside allowed range.

### 12. `GET /api/v1/recommendations/{analysis_id}`
- Response: `{items: [{rank, actions: [{variable, from_value, to_value}], cost, predicted_recovery, support (0–1), explanation_id}], withheld_reason?: str}`.
- Errors: 404 · 409.

### 13. `GET /api/v1/explanations/{analysis_id}` *(added)*
- Response: `{summary: str, sections: [{title, text, evidence_refs[]}], assumptions: str[], confidence_notes: str[]}`.
- Errors: 404 · 409.

### 14. `GET /api/v1/datasets/{dataset_id}/ground-truth` *(added, demo only)*
Used by the evaluation view. Response: `{edges[], faults[], root_causes[], best_intervention}`. Errors: 404 · 409 dataset has no ground truth.

## Schema location

Pydantic models in `backend/app/schemas/` (`dataset.py`, `analysis.py`, `causal.py`, `intervention.py`, `recommendation.py`), reusing `ErrorResponse` and `HealthResponse` from `common.py`.
