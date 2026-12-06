# Project audit (start of the Phase 6-9 work)

Audit date: 2026-12-06. Environment: Linux sandbox, Python 3.13 (the target machine is Windows 11 / Python 3.14 - **nothing has been run there**).

## 1. Baseline test run (before any change)

`python -m pytest -q` from `backend/`: **346 passed, 0 failed, 0 skipped**, 2 warnings, 130 s.

| Warning | Where | Note |
|---|---|---|
| `Could not infer format ... falling back to dateutil` (x2) | `app/data/validation/validator.py:94` | pandas date parsing without an explicit format; harmless, noisy |
| `Using httpx with starlette.testclient is deprecated` | test client import | cosmetic, appears from the FastAPI test client |

Environment issues known from earlier sessions: on the user's Windows machine Code Integrity blocks the pandas `.pyd`. That is a machine policy; it was not touched and could not be tested here.

## 2. Existing architecture

```
data (generate/upload) -> validation -> cleaning -> features -> SQLite + CSV/JSON files
        |
        v
Phase 3 anomaly engine   context model (expected value given load/ambient) -> residual z -> robust-z / CUSUM / Mahalanobis -> anomalies
        |
        v
Phase 4 causal discovery  lagged partial correlations (PCMCI-lite) + block bootstrap -> directed lagged graph -> root-cause ranking per incident
        |
        v
Phase 5 intervention      structural model (ridge) per variable from the graph -> do() -> bootstrap ensemble -> optimizer -> explanation
```

Layers: `app/api/routes` (FastAPI routers) -> `app/services` (orchestration, caches, persistence) -> domain packages (`app/anomaly`, `app/causal`, `app/intervention`) -> storage (`app/data/storage`, SQLAlchemy ORM). Pydantic schemas are shared between the domain, the API and the stored JSON payloads.

## 3. Completed functionality (Phases 0-5)

Foundation, architecture docs, synthetic data with ground truth, ingestion/quality report, anomaly detection, causal graph + root-cause hypotheses, structural-model simulation with do(), bootstrap uncertainty, deterministic grid-search optimizer, scenario comparison, explanations, persistence, oracle-based evaluation.

## 4. API inventory (`/api/v1`, before this work)

| Group | Endpoints |
|---|---|
| health | `GET /health` |
| datasets | `POST /datasets/generate`, `POST /datasets/upload`, `GET /datasets`, `GET /datasets/{id}`, `/preview`, `/statistics`, `/ground-truth` |
| anomalies | `POST/GET /datasets/{id}/anomaly-runs`, `GET /anomaly-runs/{id}`, `/anomalies`, `/statistics`, `/evaluation` |
| causal | `POST/GET /datasets/{id}/causal-runs`, `GET /causal-runs/{id}`, `/graph`, `/edges`, `/edges/{s}/{t}`, `/root-causes`, `/variables/{v}`, `/evaluation` |
| interventions | `POST/GET /causal-runs/{id}/scenarios`, `GET /scenarios/{id}`, `POST /scenarios/{id}/simulations`, `POST /causal-runs/{id}/comparisons`, `POST /causal-runs/{id}/optimizations`, `GET /causal-runs/{id}/simulations`, `GET /simulations/{id}`, `/explanation` |

## 5. Test inventory (before)

health 3, data 89, anomaly 90, causal 72, api 15, intervention 77 = 346 (Phase 5 added 77).

## 6. Known limitations at the start (from the Phase 5 report)

1. Partial recommendations met their reachable targets in only ~40 % of oracle-checked cases.
2. A sensor fault on a leaf variable looks like a physical shift.
3. The baseline forecast is about equal to persistence.
4. Bootstrap bands cover parameter uncertainty only; hidden offsets were treated as constants.
5. Costs and limits are illustrative; all data is synthetic.
6. Confidence in Phase 5 (`ConfidenceOut`) was a hand-weighted score (0.5 / 0.3 / 0.2), not separated by what it is confident about.

## 7. Technical debt noticed

- Service-level caches (`_base`, `_engines`) live in process memory (per worker; not shared; bounded LRU).
- SQLite `create_all` without migrations; no authentication or rate limiting (acceptable for a hackathon demo, not for production).
- `frontend/` contains only `.gitkeep`: **there is no frontend** to integrate with; the dashboard needs an API contract (done in Phase "dashboard" below) rather than a replaced stack.
- Python 3.14 compatibility is untested here (sandbox has 3.13).
- Only `evaluation.py` / `run.py` may touch true equations and labels (enforced by a source-scan test); the new reliability package is covered by the same kind of test.

## 8. Recommended order (followed)

1. Data-quality / sensor layer -> 2. Confidence engine (Phase 6) -> 3. Investigate the partial-recommendation weakness, then change the optimizer/model (Phase 7) -> 4. Profile and speed up without changing results (Phase 8) -> 5. Evaluation / robustness / comparison against baselines (Phase 9) -> 6. Dashboard API contract, documentation, final regression.
