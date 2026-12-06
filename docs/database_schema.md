# Database Schema

> Status: **PROPOSED**. No database exists yet. Target: SQLite via SQLAlchemy 2.

## Storage decision (needs approval)

- **Metadata and results** live in SQLite tables.
- **Observations (the time series) live in files**, one per dataset (`data/datasets/{dataset_id}.parquet`, or CSV if pyarrow is not installed). Loading a wide DataFrame from a file is fast and simple; a row-per-value table is slow for pandas workloads.
- `Observation` is therefore a **logical** model: a long-format view `(timestamp, variable, value)` backed by that file, exposed through a Pydantic schema, not an SQL table.

## Entity relationships

```mermaid
erDiagram
  DATASET ||--o{ SYSTEM_VARIABLE : has
  DATASET ||--o{ OBSERVATION : "stored as file"
  DATASET ||--o{ ANALYSIS_RUN : analysed_by
  ANALYSIS_RUN ||--o{ ANOMALY : detects
  ANALYSIS_RUN ||--|| CAUSAL_GRAPH : produces
  CAUSAL_GRAPH ||--o{ CAUSAL_EDGE : contains
  ANALYSIS_RUN ||--o{ ROOT_CAUSE : ranks
  ANALYSIS_RUN ||--o{ INTERVENTION : simulates
  ANALYSIS_RUN ||--o{ RECOMMENDATION : yields
  SYSTEM_VARIABLE ||--o{ ANOMALY : "flagged in"
  SYSTEM_VARIABLE ||--o{ CAUSAL_EDGE : "source/target"
  SYSTEM_VARIABLE ||--o{ ROOT_CAUSE : candidate
  INTERVENTION ||--o{ RECOMMENDATION : "basis of"
```

## Tables

All ids are UUID strings. All tables have `created_at` (UTC).

**Dataset** — `id`, `name`, `source` (`upload|synthetic`), `storage_path`, `events_path?`, `n_rows`, `start_ts`, `end_ts`, `step_seconds`, `has_ground_truth` (bool), `ground_truth_json?`, `seed?`.

**SystemVariable** — `id`, `dataset_id` (FK), `name`, `role` (`kpi|controllable|exogenous|internal`), `unit?`, `min_value?`, `max_value?`, `action_cost?`. Unique (`dataset_id`, `name`).

**Observation** *(logical, file-backed)* — `timestamp`, `variable`, `value`; event rows: `timestamp`, `event_type`, `target?`, `value?`.

**AnalysisRun** — `id`, `dataset_id` (FK), `kpi_variable_id` (FK), `status`, `progress_stage`, `config_json` (windows, max_lag, n_bootstrap, seed, engine versions), `error_message?`, `started_at`, `finished_at?`.

**Anomaly** — `id`, `analysis_id` (FK), `variable_id` (FK), `start_ts`, `end_ts`, `onset_ts`, `severity` (float), `method` (`robust_z|cusum|iforest`).

**CausalGraph** — `id`, `analysis_id` (FK, unique), `method`, `max_lag`, `n_bootstrap`, `assumptions_json`.

**CausalEdge** — `id`, `graph_id` (FK), `source_variable_id` (FK), `target_variable_id` (FK), `lag`, `strength`, `sign` (`+|-`), `confidence`, `oriented` (bool).

**RootCause** — `id`, `analysis_id` (FK), `variable_id` (FK), `rank`, `score`, `mechanism_shift`, `onset_precedence`, `counterfactual_recovery`, `confidence`, `evidence_json`.

**Intervention** — `id`, `analysis_id` (FK), `variable_id` (FK), `value`, `start_ts`, `duration_steps`, `result_json` (factual/counterfactual/bands, recovery fraction), `origin` (`user|recommender`).

**Recommendation** — `id`, `analysis_id` (FK), `rank`, `actions_json` (list of variable/from/to), `cost`, `predicted_recovery`, `support`, `explanation_text`, `withheld_reason?`.

## Notes

- Results (`result_json`, `evidence_json`) are JSON columns: they are read whole and never queried field-by-field.
- Deleting a Dataset cascades to its AnalysisRuns and their children and removes the data file.
- Migrations: skip Alembic for the MVP; create tables at startup; add Alembic only if the schema stabilises and persistence matters.
