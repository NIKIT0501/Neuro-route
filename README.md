# NeuroRoute — CausalTwin

**AI that discovers *why* a system is failing** (hackathon problem SNH-AI-01). Given sensor data and event logs from an industrial line, the system will identify root causes, not just detect anomalies.

## Status

| Phase | Scope | State |
|---|---|---|
| 0-2 | FastAPI foundation, problem analysis, data engineering with ground truth | Done |
| 3 | Anomaly detection engine (`docs/anomaly_detection.md`) | Done |
| 4 | Causal discovery & root-cause ranking (`docs/causal_discovery.md`) | Done |
| 5 | Intervention engine & what-if simulation (`docs/intervention_engine.md`) | Done |
| 6 | Confidence / reliability engine + sensor-fault layer (`docs/confidence_engine.md`, `docs/data_quality.md`) | Done - **confidence not calibrated** (see limits) |
| 7 | Optimizer improvement (`docs/optimization_engine.md`) | Done for the diagnosed failure; staged planning and grid refinement **not** implemented |
| 8 | Performance (`evaluation/performance_report.md`) | Done |
| 9 | Evaluation & robustness framework (`evaluation/benchmark_report.md`, `robustness_report.md`, `comparison_report.md`) | Done (synthetic data only) |
| - | Dashboard-ready backend (`docs/api_reference.md`) | Done as an API contract; React frontend in `frontend-app/` |

Read `docs/limitations.md` and `docs/FINAL_PROJECT_REPORT.md` before relying on any number. Everything was developed and tested on Linux; nothing was run on Windows.

> Note: the Phase 0 spec called the project an "adaptive inference router". The project is now CausalTwin; the Phase 1 docs are the source of truth.

## Workflow (data -> failure -> cause -> fix)
1. `POST /datasets/generate` (or `/upload`) — data + quality report.
2. `POST /datasets/{id}/anomaly-runs` — Phase 3: what is abnormal, when, how severe.
3. `POST /datasets/{id}/causal-runs` — Phase 4: lagged causal graph + ranked root-cause hypotheses per incident.
4. `POST /causal-runs/{run}/optimizations` — Phase 5: the smallest effective, safe, low-cost intervention (or *why none exists*), simulated with the do-operator on a structural model fitted from the graph.
5. `POST /causal-runs/{run}/scenarios` -> `POST /scenarios/{id}/simulations` — what-if on your own interventions; `POST /causal-runs/{run}/comparisons` — no action vs A vs B vs combined vs optimized.
6. `GET /simulations/{id}/explanation` — plain-language reasons, edges used, constraints, uncertainty, limitations.
7. `GET /causal-runs/{run}/sensor-diagnostics`, `/reliability`, `POST /causal-runs/{run}/reliability/recommendation` — is the data trustworthy, and how much evidence backs each step (evidence index, weakest link).
8. `GET /causal-runs/{run}/dashboard` — all of the above for one run in one response (sections A-F).

Simulated values are labelled *observed* / *model-estimated* / *simulated counterfactual*; costs, ranges and limits are illustrative, configurable placeholders.

## Phase 2 in one minute
- Reproducible synthetic **industrial line** (11 variables, ≥ 10,000 observations) generated from an explicit causal model.
- 5 failure scenarios (+ preventive maintenance), event log, labels and **ground-truth causal graph** (evaluation only).
- Validation → cleaning (flags outliers, keeps genuine failures) → leakage-free features → quality report.
- Upload your own CSV; everything is registered in SQLite and served over REST.

Details: [docs/data_pipeline.md](docs/data_pipeline.md). Phase 1 docs: [docs/](docs/).

## Setup (Windows 11, PowerShell)
Use `python -m ...` (Application Control may block `.exe` launchers). The venv lives in `backend/.venv`.

```powershell
cd backend
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env     # optional
```

## Run
```powershell
# generate + process the default dataset (seed 42, 10,000 steps) and print the quality report
.venv\Scripts\python.exe -m app.data.generate --seed 42 --n-steps 10000

# API server -> http://127.0.0.1:8000/docs   (web UI -> http://127.0.0.1:8000/app/)
.venv\Scripts\python.exe -m uvicorn app.main:app --reload

.venv\Scripts\python.exe -m app.anomaly.run --seed 42 --out-dir ..\evaluation   # anomaly evaluation report

.venv\Scripts\python.exe -m app.causal.run --seed 8008 --out-dir ..\evaluation   # causal evaluation report

.venv\Scripts\python.exe -m app.intervention.run --seeds 1001 --out-dir ..\evaluation --name intervention_tuned --stability   # intervention evaluation (oracle-scored)

# tests
.venv\Scripts\python.exe -m app.evaluation.run --seeds 75757 76767 --out-dir ..\evaluation\phase9   # Phase 9 benchmark jobs (synthetic)
.venv\Scripts\python.exe -m app.evaluation.report --in-dir ..\evaluation\phase9 --out-dir ..\evaluation   # build the three reports
.venv\Scripts\python.exe -m app.perf.benchmark --seed 42 --out ..\evaluation\performance_report.md   # performance

.venv\Scripts\python.exe -m pytest
```

## API (`/api/v1`)
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| POST | `/datasets/generate` | generate synthetic dataset |
| POST | `/datasets/upload` | upload metrics CSV (+ optional events CSV) |
| GET | `/datasets` | list datasets |
| GET | `/datasets/{id}` | metadata, variables, scenarios |
| GET | `/datasets/{id}/preview` | paged rows (`source=raw\|processed\|events\|labels`) |
| GET | `/datasets/{id}/statistics` | per-variable stats + data-quality report |
| GET | `/datasets/{id}/ground-truth` | causal graph and fault episodes |
| POST/GET | `/datasets/{id}/anomaly-runs` | run / list anomaly detection |
| GET | `/anomaly-runs/{run_id}[/anomalies\|/statistics\|/evaluation]` | results, filters, stats, method comparison |
| POST/GET | `/datasets/{id}/causal-runs` | run / list causal discovery + root-cause ranking |
| GET | `/causal-runs/{run_id}[/graph\|/edges\|/edges/{s}/{t}\|/root-causes\|/variables/{v}\|/evaluation]` | graph JSON, edges, evidence, hypotheses, evaluation |
| POST/GET | `/causal-runs/{run_id}/scenarios`, `/scenarios/{id}` | create (validated) / list / read what-if scenarios |
| POST | `/scenarios/{id}/simulations` | what-if simulation + explanation |
| POST | `/causal-runs/{run_id}/comparisons` | compare none / A / B / combined / optimized |
| POST | `/causal-runs/{run_id}/optimizations` | smallest effective safe intervention (or infeasibility reasons) |
| GET | `/causal-runs/{run_id}/simulations`, `/simulations/{id}[/explanation]` | history, stored result, explanation |
| GET | `/causal-runs/{run_id}/sensor-diagnostics` | frozen / gap / spike / drift findings and propagation verdicts |
| GET/POST | `/causal-runs/{run_id}/reliability`, `/reliability/recommendation` | confidence per component; confidence in a recommendation |
| GET | `/causal-runs/{run_id}/dashboard` | one-response summary for a dashboard |

Errors: `{ "error", "message", "detail", "issues" }` with 400 / 404 / 413 / 422.

## Layout
```
backend/app/{api,core,data,database,models,schemas,services}
backend/app/data/{generators,validation,preprocessing,ingestion,storage}
backend/datasets/{raw,processed,metadata}   # generated, git-ignored
backend/app/{anomaly,causal,intervention,reliability,evaluation,perf}
backend/tests/{data,api,anomaly,causal,intervention,reliability,evaluation}
docs/
```


## Web UI

The UI is a React + TypeScript app in `frontend-app/` (light theme, Inter font, React Flow graph, Framer Motion). A prebuilt copy is in `frontend-app/dist`, so `python run.py serve` and http://127.0.0.1:8000/app/ is all you need. To change it: `cd frontend-app && npm install && npm run dev` (http://localhost:5173/app/, talks to the backend on :8000), then `npm run build`. Sign in (or continue as a guest) on the first screen: profiles are local to the browser, and every analysis is saved under My Projects. The older no-build UI is kept at http://127.0.0.1:8000/classic/.
