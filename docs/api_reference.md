# API reference (`/api/v1`)

Interactive docs: `http://127.0.0.1:8000/docs` (FastAPI/OpenAPI, generated from the code - the authoritative list). Errors share one shape: `{ "error", "message", "detail", "issues" }` with 400 / 404 / 413 / 422. All data is synthetic unless you upload your own.

## Pipeline order
`data input -> data quality -> anomaly -> causal discovery -> root cause -> confidence -> what-if -> optimization -> recommendation`

| Stage | Endpoint |
|---|---|
| data input | `POST /datasets/generate`, `POST /datasets/upload`, `GET /datasets`, `GET /datasets/{id}`, `/preview`, `/statistics`, `/ground-truth` |
| anomaly | `POST/GET /datasets/{id}/anomaly-runs`; `GET /anomaly-runs/{run}`, `/anomalies` (filters: severity, min_severity, variable, method, anomaly_type, start, end, sort, limit, offset), `/statistics`, `/evaluation` |
| causal + root cause | `POST/GET /datasets/{id}/causal-runs`; `GET /causal-runs/{run}`, `/graph` (min_confidence, status, variable, only_anomalous, include_contemporaneous, incident_id, max_lag), `/edges`, `/edges/{source}/{target}`, `/root-causes` (incident_id, kind, min_confidence, limit, offset), `/variables/{v}`, `/evaluation` |
| data quality (Phase 6) | `GET /causal-runs/{run}/sensor-diagnostics` |
| confidence (Phase 6) | `GET /causal-runs/{run}/reliability?incident_id=`; `POST /causal-runs/{run}/reliability/recommendation` |
| what-if | `POST/GET /causal-runs/{run}/scenarios`, `GET /scenarios/{id}`, `POST /scenarios/{id}/simulations`, `POST /causal-runs/{run}/comparisons` |
| optimization | `POST /causal-runs/{run}/optimizations`; history `GET /causal-runs/{run}/simulations`, `/simulations/{id}`, `/simulations/{id}/explanation` |
| dashboard (Phase 9) | `GET /causal-runs/{run}/dashboard?incident_id=&include_optimization=&top_anomalies=` |

## New in Phase 6-9
### `GET /causal-runs/{run}/sensor-diagnostics`
Returns `variables[]` (missing fraction, frozen steps, spikes seen, `spikes_corrected` by ingestion, reliability), `flags[]` (`frozen_or_filled | spike | level_shift | drift | missing`, window, magnitude, evidence), `propagation[]` (verdict per shift), `warnings[]`, `limitations[]`. See `docs/data_quality.md` for what cannot be distinguished.

### `GET /causal-runs/{run}/reliability`
`{ incident_id, overall, limiting_component, components{data_quality, anomaly_detection, causal_structure, root_cause}, warnings[], causal_statement, method_note }`. Each component: `level`, `score`, `signals[{name, value, score, basis}]`, `caps[]`, `warnings[]`, `insufficient_evidence`. Unknown incident -> 400, unknown run -> 404. Levels are evidence indices, not probabilities (`docs/confidence_engine.md`).

### `POST /causal-runs/{run}/reliability/recommendation`
Body: `{ incident_id?, config?, scenario?, stability_seeds? (<= 5), reliability? }`. Without `scenario` it assesses the optimizer's recommendation. Returns `overall`, `limiting_component`, the run reliability, `intervention_prediction`, `optimization`, an in-sample `backtest`, `warnings[]`.

### `GET /causal-runs/{run}/dashboard`
One response for a dashboard; it only composes other endpoints' results.
| Key | Dashboard section | Content |
|---|---|---|
| `overview` | A overview | run/dataset ids, incident cards (kind, window, severity, top root candidate), overall reliability |
| `causal_graph` | B causal graph | nodes, edges (lag, sign, confidence, status), incident overlay (same as `/graph`) |
| `anomaly_monitoring` | C anomaly monitoring | statistics + top-N anomalies by severity |
| `what_if` | D what-if | controllable variables with current value and allowed range, targets, how to run scenarios |
| `optimization` | E optimization | only when `include_optimization=true`: status, selected interventions, cost, target probability, infeasibility reasons, recommendation reliability |
| `explanation` | F explanation | root-cause hypotheses, run reliability, sensor warnings, optimization explanation, causal statement, limitations |
| `pipeline` | (all) | nine stages with `done / available / not_computed / unavailable` and the endpoint for each |

A real response (seed 11, incident_1, optimization included) is in `docs/examples/dashboard_response_seed11_incident1.json`. Optimization on first call costs about 2-3 s (10,000 rows) and is memoised afterwards.

## Integration boundary for a frontend
There is **no frontend in this repository** and none was added (no new stack). A dashboard needs only HTTP+JSON: call the endpoints above; send a run id and optional incident id; never recompute statistics client-side. CORS origins are configured in `backend/.env` (`CORS_ORIGINS`). Nothing here was tested against a browser client.
