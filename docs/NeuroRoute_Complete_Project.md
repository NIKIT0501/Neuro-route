# NeuroRoute / CausalTwin (SNH-AI-01) - Complete Project, All Phases in One File

Generated 2026-12-06. Synthetic data only; developed and tested on Linux, not run on Windows. Read Known limitations before relying on any number.

## Contents

- Part 1 - Overview
  - README
  - Architecture (as implemented)
  - Final project report (Phases 6-9)
  - Implementation progress
  - Known limitations
  - Repository audit
- Part 2 - Phases 0-2: problem, design, data
  - Problem analysis
  - MVP scope
  - Causal AI strategy
  - System architecture (design)
  - Technology stack
  - Dataset strategy
  - Database schema
  - API design
  - Development roadmap
  - Data pipeline
- Part 3 - Phases 3-5: anomaly, causal, intervention
  - Anomaly detection
  - Causal discovery
  - Intervention engine
- Part 4 - Phases 6-9: confidence, optimization, quality, API
  - Confidence engine
  - Data quality and sensor faults
  - Optimization engine
  - API reference
- Part 5 - Evaluation reports
  - Benchmark report
  - Robustness report
  - Comparison report
  - Performance report
  - Phase 7 optimizer comparison (held-out)
  - Phase 9 round 1 confidence finding
  - Anomaly summary (held-out seeds)
  - Causal summary (fresh seeds)
  - Intervention summary (fresh seeds)
- Part 6 - Source code (backend/app)

# Part 1 - Overview




## README

### NeuroRoute — CausalTwin

**AI that discovers *why* a system is failing** (hackathon problem SNH-AI-01). Given sensor data and event logs from an industrial line, the system will identify root causes, not just detect anomalies.

#### Status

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
| - | Dashboard-ready backend (`docs/api_reference.md`) | Done as an API contract; **no frontend exists** |

Read `docs/limitations.md` and `docs/FINAL_PROJECT_REPORT.md` before relying on any number. Everything was developed and tested on Linux; nothing was run on Windows.

> Note: the Phase 0 spec called the project an "adaptive inference router". The project is now CausalTwin; the Phase 1 docs are the source of truth.

#### Workflow (data -> failure -> cause -> fix)
1. `POST /datasets/generate` (or `/upload`) — data + quality report.
2. `POST /datasets/{id}/anomaly-runs` — Phase 3: what is abnormal, when, how severe.
3. `POST /datasets/{id}/causal-runs` — Phase 4: lagged causal graph + ranked root-cause hypotheses per incident.
4. `POST /causal-runs/{run}/optimizations` — Phase 5: the smallest effective, safe, low-cost intervention (or *why none exists*), simulated with the do-operator on a structural model fitted from the graph.
5. `POST /causal-runs/{run}/scenarios` -> `POST /scenarios/{id}/simulations` — what-if on your own interventions; `POST /causal-runs/{run}/comparisons` — no action vs A vs B vs combined vs optimized.
6. `GET /simulations/{id}/explanation` — plain-language reasons, edges used, constraints, uncertainty, limitations.
7. `GET /causal-runs/{run}/sensor-diagnostics`, `/reliability`, `POST /causal-runs/{run}/reliability/recommendation` — is the data trustworthy, and how much evidence backs each step (evidence index, weakest link).
8. `GET /causal-runs/{run}/dashboard` — all of the above for one run in one response (sections A-F).

Simulated values are labelled *observed* / *model-estimated* / *simulated counterfactual*; costs, ranges and limits are illustrative, configurable placeholders.

#### Phase 2 in one minute
- Reproducible synthetic **industrial line** (11 variables, ≥ 10,000 observations) generated from an explicit causal model.
- 5 failure scenarios (+ preventive maintenance), event log, labels and **ground-truth causal graph** (evaluation only).
- Validation → cleaning (flags outliers, keeps genuine failures) → leakage-free features → quality report.
- Upload your own CSV; everything is registered in SQLite and served over REST.

Details: [docs/data_pipeline.md](docs/data_pipeline.md). Phase 1 docs: [docs/](docs/).

#### Setup (Windows 11, PowerShell)
Use `python -m ...` (Application Control may block `.exe` launchers). The venv lives in `backend/.venv`.

```powershell
cd backend
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env     # optional
```

#### Run
```powershell
# generate + process the default dataset (seed 42, 10,000 steps) and print the quality report
.venv\Scripts\python.exe -m app.data.generate --seed 42 --n-steps 10000

# API server -> http://127.0.0.1:8000/docs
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

#### API (`/api/v1`)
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

#### Layout
```
backend/app/{api,core,data,database,models,schemas,services}
backend/app/data/{generators,validation,preprocessing,ingestion,storage}
backend/datasets/{raw,processed,metadata}   # generated, git-ignored
backend/app/{anomaly,causal,intervention,reliability,evaluation,perf}
backend/tests/{data,api,anomaly,causal,intervention,reliability,evaluation}
docs/
```



## Architecture (as implemented)

### CausalTwin / NeuroRoute architecture (as implemented)

> Earlier versions of this file described the Phase 0 "adaptive inference router". The project is now CausalTwin (problem SNH-AI-01: find *why* an industrial line is failing, and what to do). The Phase 1 design docs (`system_architecture.md`, `causal_ai_strategy.md`) remain the design source; this page is what exists in code.

#### Pipeline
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

#### Rules the design follows
* **Leakage-free**: labels and the true equations are used only in `evaluation.py`/`run.py`/`app/evaluation`; the engines never see them.
* **Deterministic**: every random stage is seeded; same input and seed give the same output (verified by bit-identical results around the Phase 8 speedups).
* **Honest outputs**: causal edges are hypotheses; confidences are evidence indices; simulated values are labelled observed / model-estimated / simulated counterfactual; costs and limits are illustrative placeholders.
* **Weakest-link confidence**: components are never averaged into one flattering number.

#### Where state lives
SQLite (`backend/datasets/...`, git-ignored) holds dataset, run and simulation records; each run's full result is a JSON file. Per-process caches (`InterventionService._engines`, `ReliabilityService._diag`, `InterventionEngine._optimization`) hold only deterministic functions of immutable runs, so reuse cannot change an answer.

#### Not in the repository
No frontend, no authentication, no background job queue, no concurrency testing. See `docs/limitations.md`.



## Final project report (Phases 6-9)

### Final project report: CausalTwin / NeuroRoute (SNH-AI-01), Phases 6-9

Date: 2026-12-06. Environment of every run below: Linux sandbox, Python 3.13, 2 vCPU. **Nothing was run on the target Windows 11 / Python 3.14 machine.** All data is synthetic; all "ground truth" comes from the simulator that generated the data. Numbers are copied from `evaluation/*_report.md` (round 2: seeds 75757, 76767, 77777, 78787 x 5 conditions = 20 runs of 10,000 rows) and the Phase 7/8 reports.

#### COMPLETED
* **Audit** (`PROJECT_AUDIT.md`): baseline 346 tests green before changes.
* **Phase 6 confidence + sensor layer**: component-wise evidence indices with weakest-link overall; sensor diagnostics with explicit ambiguity verdicts; three endpoints.
* **Phase 7 optimizer**: diagnosed the ~40 % partial-case weakness (the anchor offset window, not slope bias), fixed with an adaptive offset window and offset uncertainty in the ensemble; old behaviour kept (`offset_mode=fixed`). Fresh-seed result: partial reachable targets met 39/41 (95 %) vs 33/42 (78 %).
* **Phase 8 performance**: optimization 10.7-11.2 s -> 2.2 s per incident (identical outputs), safe caches only; `evaluation/performance_report.md`.
* **Phase 9 evaluation/robustness framework**: 5 conditions (base, 2x noise, 10 % missing, injected sensor faults, +6 C ambient shift), fresh seeds, all required metric families, baselines (persistence, 3-sigma threshold, correlation hub, most-anomalous sensor, earliest onset, restore-all-to-nominal, Phase 5 optimizer); three reports generated from the raw job files.
* **Dashboard-ready backend**: `GET /causal-runs/{id}/dashboard` (sections A-F + pipeline), API reference, real example response.
* **Docs**: README, architecture, confidence_engine, optimization_engine, data_quality, api_reference, limitations, IMPLEMENTATION_PROGRESS, this report.

#### PARTIALLY COMPLETED
* **Confidence calibration**: built and evaluated, but it does not separate outcomes (see limits). Round 1 exposed a design flaw (margin signals near zero by construction), which was fixed; round 2 on new seeds still shows 1 `high`, 72 `low`, 35 `insufficient` of 108, while 66 of the 68 recommendations made at `low` met their targets.
* **Sensor-fault handling**: catches frozen (8/8) and disconnected (7/7) sensors, 5/7 drifts, 7/8 biases; cannot separate a leaf-sensor bias from a real change; misses spikes after ingestion (they are corrected before analysis).
* **Dashboard**: API contract only; **no frontend** was built or tested in a browser.

#### NOT COMPLETED
* Multi-step (staged) intervention planning; adaptive grid refinement in the optimizer.
* Calibrated confidence probabilities.
* Concurrent-load, multi-user, authentication and deployment testing.
* Any run on real plant data, or on the user's Windows machine.

#### TESTED (automated or measured here)
* Full suite after the last code change: **399 passed, 0 failed, 2 warnings** (77 s; baseline was 346).
* 53 new tests: 36 reliability (incl. 4 dashboard, 2 gap/spike-correction), 6 evaluation-framework, 6 offset, 5 performance-equivalence.
* Evaluations (round 2, synthetic): anomaly ensemble F1 0.94 [0.90-0.98], FPR 0.26 %, detection delay ~26 steps (base); 3-sigma threshold baseline F1 0.54, FPR 74 %. Causal graph skeleton F1 0.90, SHD 2.5, direction accuracy 100 % (Granger 0.47 / SHD 30; correlation 0.48 / SHD 32). Root cause top-1 92 %, top-3 100 % pooled (most-anomalous-sensor baseline 92 %, earliest onset 85 %, correlation hub 36 %). Optimizer: optimal recommendations met targets 49/49; partial 39/41; zero false assurance (fixed: 1/50); 1 of 90 recommendations let a true state leave an illustrative limit; infeasible claims on real problems confirmed 2/3.
* Robustness (headline F1 / FPR): noise 0.94 / 0.26 %; 10 % missing 0.94 / 0.23 %; ambient shift 0.85 / 0.12 % (recall 0.75); injected sensor faults 0.90 / 3.77 % with 10 false incidents.
* System: per-incident optimization 2.4 s mean / 2.7 s P95 (first call), repeats ~6 ms; dashboard GET (memoised) 41.6 ms mean / 52.3 ms P95; 0 failures in 30 repeated GETs; worker memory ~125 MB mean, 129 MB max (Linux).

#### NOT TESTED
* Windows 11 / Python 3.14; the pandas native-module block on that machine is unchanged and untested around.
* Real data; concurrent requests; browser clients (CORS is configured, never exercised); long-running stability; upload of arbitrary user CSVs under the new diagnostics.

#### KNOWN LIMITATIONS (full list: `limitations.md`)
1. Synthetic, near-linear simulator: results flatter the linear structural model.
2. Confidence levels are evidence indices and uninformative at recommendation level.
3. Root-cause ranking equals, not beats, the most-anomalous-sensor baseline overall; it wins only on multi-fault episodes.
4. Anomaly engine does not alarm on frozen/disconnected sensors; ambient distribution shift cuts recall to 0.75.
5. Sensor faults create false incidents (10 per 20 runs, all in the sensor-fault condition).
6. Optimizer is single-step, and wrong "infeasible" verdicts occur.

#### Process notes
* Seed hygiene: Phase 7 diagnosis used seeds 7007/8008; Phase 7 held-out seeds 21212-61616; Phase 9 round 1 seeds 71717-74747 (used to find the confidence design flaw, so no longer clean); Phase 9 round 2 seeds 75757-78787 (no code change after launch) are the reported evaluation.
* Round 1 outputs are kept in `evaluation/phase9/round1_raw/` with the finding in `round1_confidence_finding.md`.



## Implementation progress

### Implementation progress

Status at the end of the Phase 6-9 work (master execution prompt). "Tested" means an automated test or a measured evaluation run in the Linux sandbox; nothing ran on Windows.

| Item | State | Evidence |
|---|---|---|
| Repository audit (`PROJECT_AUDIT.md`) | Done | baseline 346 tests passed before changes |
| Phase 6 confidence + reliability engine | Done, with a documented calibration limitation | `confidence_engine.md`; 30+ tests; evaluation in `comparison_report.md` |
| Data-quality / sensor-fault layer | Done (ambiguity stated explicitly) | `data_quality.md`; gap and spike-correction reporting added in Phase 9 |
| Phase 7 optimizer improvement | Done for the diagnosed failure (adaptive offset); two ideas not implemented | `optimization_engine.md`; old optimizer kept (`offset_mode=fixed`) |
| Phase 8 performance | Done | `evaluation/performance_report.md`; bit-identical result checks (5 tests) |
| Phase 9 evaluation framework | Done; two full rounds run | `evaluation/{benchmark,robustness,comparison}_report.md`, `evaluation/phase9/` |
| Dashboard-ready backend | Done (one aggregate endpoint + contract); no frontend built | `api_reference.md`, 4 tests, example response |
| Docs set | Done | `README.md`, `architecture.md`, `confidence_engine.md`, `optimization_engine.md`, `data_quality.md`, `api_reference.md`, `limitations.md`, `FINAL_PROJECT_REPORT.md` |

#### Not done
Multi-step (staged) planning; adaptive grid refinement; confidence calibration; frontend; concurrency/load testing; any run on real plant data or on the Windows target.



## Known limitations

### Known limitations

Grouped by how much they matter. Numbers refer to `evaluation/*_report.md` (round 2: seeds 75757, 76767, 77777, 78787, 20 runs, 10,000 rows each).

#### Applies to everything
* **Synthetic data only.** Every result - including all "oracle-verified" ones - is on a simulator whose equations are linear AR(1)-type with additive Gaussian noise, which is also close to the form of the structural model that is being fitted. Real plants will be harder. No real-plant data was used.
* **Nothing was run on the target machine** (Windows 11, Python 3.14). All development, tests and evaluations ran on a Linux sandbox (Python 3.13, 2 vCPU). A Windows Application Control policy blocking the pandas native module on that machine was not changed and was not tested around.
* **Causal claims are hypotheses.** Hidden confounders, feedback loops and non-linear or regime-dependent effects are not modelled; the structural model is linear per variable.
* **Illustrative constraints.** Operating ranges, safety limits, incompatibility rules and costs are placeholders, labelled as such in every response.

#### Confidence engine
* Evidence indices, not probabilities; **no calibration was achieved**. At recommendation level the index is almost always `low` (72/108) or `insufficient` (35/108); only 1 was `high`. Of the 68 `low` recommendations made, 66 met their targets, so the level under-states reliability. Cause identified (stale "compensating option" cap, partial score) and not re-tuned after the final evaluation.
* Run-level confidence is not monotonic with root-cause correctness (31/31 high, 8/12 medium, 28/29 low).
* Backtest skill is in-sample.

#### Root cause
* The engine (top-1 92 %, top-3 100 %) is **no better than the "most anomalous sensor" baseline overall (92 %)** on this simulator; it is better only on multi-fault episodes (19/20 vs 16/20), equal on cooling and hydraulics (16/20, 20/20), and slightly worse on bearing (18/20 vs 20/20) and sensor malfunction (19/20 vs 20/20); cooling is the weakest scenario for both (16/20). Ties between sibling hypotheses (e.g. coolant flow vs a downstream temperature) are possible.
* 10 false incidents over 20 runs, all in the `sensor_faults` condition (injected sensor faults look like failures).

#### Anomaly detection
* Mean detection delay about 26 steps; recall ~0.90. Frozen and disconnected sensors are **not** alarmed by the anomaly engine (1/8 and 0/7); the diagnostics layer catches them instead.
* A sudden +6 C ambient shift lowered F1 to 0.85 (from 0.94) and cut recall; the context model adapts only through its operating-context inputs.
* Injected sensor faults raise the false-positive rate from 0.3 % to 3.8 %.

#### Data-quality layer
* Cannot tell a biased or drifting **leaf** sensor from a real change (`ambiguous_leaf`); one injected bias was called `corroborated_physical`. Spikes are replaced by ingestion before diagnosis (7/7 corrected, 0/7 flagged afterwards). Gaps shorter than 8 steps are interpolated and invisible. See `data_quality.md`.

#### Optimization
* One-step set-point moves only; **no multi-step (staged) planning**; **no adaptive grid refinement** (considered, rejected as risky for the partial/infeasible logic).
* Wrong `infeasible` verdicts happen (real problems: 2 of 3 confirmed by the oracle). A `partial` recommendation can let a true state leave an illustrative limit (1 of 90 recommendations, noise condition).
* Effect sign accuracy 89 %, mean effect error 2.6 % of nominal.
* The adaptive offset window was designed after studying seeds 7007 and 8008; its fresh-seed evidence is Phase 7's held-out seeds and the Phase 9 seeds, not those two.

#### System
* Optimization is 2.4 s mean per incident on first call (10,000 rows, 2 vCPU); repeats ~6 ms. The API benchmark is a single in-process client: **no concurrent-load or multi-user test**, no authentication, SQLite storage.
* No frontend exists; the dashboard contract was verified only through the API tests, not in a browser.



## Repository audit

### Project audit (start of the Phase 6-9 work)

Audit date: 2026-12-06. Environment: Linux sandbox, Python 3.13 (the target machine is Windows 11 / Python 3.14 - **nothing has been run there**).

#### 1. Baseline test run (before any change)

`python -m pytest -q` from `backend/`: **346 passed, 0 failed, 0 skipped**, 2 warnings, 130 s.

| Warning | Where | Note |
|---|---|---|
| `Could not infer format ... falling back to dateutil` (x2) | `app/data/validation/validator.py:94` | pandas date parsing without an explicit format; harmless, noisy |
| `Using httpx with starlette.testclient is deprecated` | test client import | cosmetic, appears from the FastAPI test client |

Environment issues known from earlier sessions: on the user's Windows machine Code Integrity blocks the pandas `.pyd`. That is a machine policy; it was not touched and could not be tested here.

#### 2. Existing architecture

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

#### 3. Completed functionality (Phases 0-5)

Foundation, architecture docs, synthetic data with ground truth, ingestion/quality report, anomaly detection, causal graph + root-cause hypotheses, structural-model simulation with do(), bootstrap uncertainty, deterministic grid-search optimizer, scenario comparison, explanations, persistence, oracle-based evaluation.

#### 4. API inventory (`/api/v1`, before this work)

| Group | Endpoints |
|---|---|
| health | `GET /health` |
| datasets | `POST /datasets/generate`, `POST /datasets/upload`, `GET /datasets`, `GET /datasets/{id}`, `/preview`, `/statistics`, `/ground-truth` |
| anomalies | `POST/GET /datasets/{id}/anomaly-runs`, `GET /anomaly-runs/{id}`, `/anomalies`, `/statistics`, `/evaluation` |
| causal | `POST/GET /datasets/{id}/causal-runs`, `GET /causal-runs/{id}`, `/graph`, `/edges`, `/edges/{s}/{t}`, `/root-causes`, `/variables/{v}`, `/evaluation` |
| interventions | `POST/GET /causal-runs/{id}/scenarios`, `GET /scenarios/{id}`, `POST /scenarios/{id}/simulations`, `POST /causal-runs/{id}/comparisons`, `POST /causal-runs/{id}/optimizations`, `GET /causal-runs/{id}/simulations`, `GET /simulations/{id}`, `/explanation` |

#### 5. Test inventory (before)

health 3, data 89, anomaly 90, causal 72, api 15, intervention 77 = 346 (Phase 5 added 77).

#### 6. Known limitations at the start (from the Phase 5 report)

1. Partial recommendations met their reachable targets in only ~40 % of oracle-checked cases.
2. A sensor fault on a leaf variable looks like a physical shift.
3. The baseline forecast is about equal to persistence.
4. Bootstrap bands cover parameter uncertainty only; hidden offsets were treated as constants.
5. Costs and limits are illustrative; all data is synthetic.
6. Confidence in Phase 5 (`ConfidenceOut`) was a hand-weighted score (0.5 / 0.3 / 0.2), not separated by what it is confident about.

#### 7. Technical debt noticed

- Service-level caches (`_base`, `_engines`) live in process memory (per worker; not shared; bounded LRU).
- SQLite `create_all` without migrations; no authentication or rate limiting (acceptable for a hackathon demo, not for production).
- `frontend/` contains only `.gitkeep`: **there is no frontend** to integrate with; the dashboard needs an API contract (done in Phase "dashboard" below) rather than a replaced stack.
- Python 3.14 compatibility is untested here (sandbox has 3.13).
- Only `evaluation.py` / `run.py` may touch true equations and labels (enforced by a source-scan test); the new reliability package is covered by the same kind of test.

#### 8. Recommended order (followed)

1. Data-quality / sensor layer -> 2. Confidence engine (Phase 6) -> 3. Investigate the partial-recommendation weakness, then change the optimizer/model (Phase 7) -> 4. Profile and speed up without changing results (Phase 8) -> 5. Evaluation / robustness / comparison against baselines (Phase 9) -> 6. Dashboard API contract, documentation, final regression.



# Part 2 - Phases 0-2: problem, design, data




## Problem analysis

### Problem Analysis — SNH-AI-01 CausalTwin

> Status: **PROPOSED** (Phase 1 planning). Nothing here is implemented yet.

#### 1. Core problem

Operators of complex systems get alerts (what is abnormal) but not explanations (why it is abnormal) or actions (what to change). Correlated metrics all light up at once; the loudest one is rarely the cause. NeuroRoute must find the **root cause**, simulate **what-if interventions**, and recommend the **smallest effective fix**, with an explanation a human can check.

#### 2. Technical challenges

| Challenge | Why it is hard |
|---|---|
| Correlation ≠ causation | Shared drivers (e.g. traffic) make unrelated metrics move together |
| Time and lags | Causes precede effects by unknown delays; instant effects are ambiguous in direction |
| Heterogeneous data | Continuous metrics, binary/categorical events, different sampling rates |
| Non-stationarity | Failures change the system's behaviour, so "normal" statistics shift |
| Hidden variables | Unobserved confounders can fake edges |
| Little interventional data | Real systems rarely give clean experiments |
| Uncertainty | Discovered graphs on short noisy data are unstable |
| Trust | Output must say what is assumed and how sure it is |

#### 3. Expected inputs

- **Metrics**: multivariate time series (CSV): `timestamp`, one column per variable.
- **Events** (optional CSV): `timestamp`, `event_type`, `target`, `value` (deploys, config changes, restarts, scaling actions).
- **Variable metadata** (optional JSON/CSV): role (`kpi`, `controllable`, `exogenous`), unit, allowed range, action cost.
- **User query**: which KPI is failing and the time window (or auto-detected).

#### 4. Expected outputs

1. Detected anomaly windows with per-variable onset times.
2. Causal graph (directed, lagged edges with strength, lag, confidence).
3. Ranked root causes with evidence.
4. What-if results: KPI trajectory with vs without an intervention, with uncertainty band.
5. Recommended minimal intervention(s) with predicted recovery.
6. Plain-language explanation plus an assumptions list.

#### 5. Functional requirements

- FR1 Upload/ingest metrics (+ optional events and metadata); validate schema.
- FR2 Preprocess: align timestamps, resample, impute small gaps, normalise.
- FR3 Detect anomalies per variable and for the KPI.
- FR4 Discover a lag-aware causal graph with edge confidence.
- FR5 Rank root causes using causal evidence, not correlation alone.
- FR6 Simulate `do(variable = value)` and report effect on KPI.
- FR7 Recommend the cheapest intervention that restores the KPI.
- FR8 Explain results in plain language and show the evidence.
- FR9 Generate reproducible synthetic data with known ground truth.

#### 6. Non-functional requirements

- **Reproducibility**: every run is seeded and stores its config.
- **Honesty**: every causal claim carries confidence and listed assumptions.
- **Performance**: analysis of ≤15 variables × ≤10k rows in under ~60 s on a laptop.
- **Modularity**: each engine is testable without the web server.
- **Portability**: runs on Windows 11, Python 3.14, no GPU, no external services.
- **Simplicity**: SQLite, no Docker or message queue needed for the MVP.

#### 7. Real-world use cases

- Cloud infrastructure: latency spike after a deploy (memory leak vs traffic vs cache).
- Manufacturing: scrap-rate rise (tool wear vs temperature vs raw-material batch).
- Energy: grid frequency drift (generation dip vs demand surge).
- Industrial IoT: sensor chain failures with cascading alarms.

#### 8. Limitations and assumptions

- Causal conclusions are **conditional on assumptions** (listed in `causal_ai_strategy.md`): mainly no major unobserved confounders, correct lag range, and approximately stable mechanisms in normal operation.
- MVP models linear/additive relations; strong non-linearity is a known gap.
- Evaluation is mainly on synthetic data with known ground truth; real-data results are illustrative.
- The system recommends; it does not execute actions.

#### 9. How NeuroRoute differs from anomaly detection / predictive maintenance

| Conventional | NeuroRoute |
|---|---|
| Flags *that* something is abnormal | Explains *why* via a causal graph |
| Ranks by deviation size or correlation | Ranks by **mechanism change + counterfactual recovery** |
| Predicts the future from the past | Answers "what if we change X?" (interventions) |
| Output: alert / risk score | Output: root cause + minimal action + uncertainty |
| Black-box score | Graph, evidence and assumptions shown to the user |



## MVP scope

### MVP Scope

> Status: **PROPOSED**. Phase 0 (FastAPI foundation) is the only implemented code today.

#### Target workflow

```mermaid
flowchart LR
  A[Data ingestion] --> B[Preprocessing] --> C[Anomaly detection] --> D[Causal discovery]
  D --> E[Root cause identification] --> F[Intervention simulation]
  F --> G[Action recommendation] --> H[Explainable dashboard]
```

#### What the MVP WILL implement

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

#### What is explicitly OUT of scope (future versions)

- Non-linear / neural causal models, latent-variable discovery (FCI).
- Streaming / real-time ingestion; multi-tenant auth; PostgreSQL.
- Automatic execution of recommended actions.
- LLM-generated explanations (optional later, grounded on structured output only).
- DoWhy / EconML pipelines (DoWhy does not support Python 3.14 today).
- Docker/Kubernetes deployment, user accounts, alerting integrations.

#### MVP demo scenario

Synthetic "cloud service" with ~11 variables and 3 injected failures (bad-deploy memory leak, cache invalidation, traffic surge) plus one confounder trap. Details in `dataset_strategy.md`.

#### Success criteria

1. Full pipeline runs end-to-end from the dashboard on the demo dataset.
2. Root cause top-1 correct on ≥2 of 3 scenarios, top-3 on all.
3. Graph edge F1 clearly above a correlation-threshold baseline.
4. Recommended intervention, when simulated, restores the KPI in the ground-truth simulator.
5. Every result shows confidence and assumptions.

#### Realism check

~11 variables × a few thousand rows keeps discovery fast and statistically feasible. The risky parts are discovery quality on noisy data and frontend time; both have fallbacks listed in `development_roadmap.md`.



## Causal AI strategy

### Causal AI Strategy

> Status: **PROPOSED**. This is the design for the MVP causal engine; none of it is implemented.

#### 1. Principles

1. **Never claim proof.** Output is "a causal hypothesis supported by evidence under stated assumptions", with confidence.
2. **Time is evidence.** A cause must precede its effect; edges only point forward in time.
3. **Mechanisms, not magnitudes.** A root cause is a variable whose *behaviour given its parents* changed, not simply the one that moved most.
4. **Verify by intervention.** A candidate cause is only promoted if simulating its repair restores the KPI.

#### 2. Observational vs interventional data

- Most input is **observational**: it reveals associations; edge direction is only partly identifiable.
- **Interventional signals** come from the event log (scaling actions, config changes, deploys). They are the closest thing to experiments: where an event sets a variable externally, the variable's incoming edges are ignored for that period (the standard "mutilated graph" idea).
- MVP use: (a) events mark exogenous nodes and fix edge orientation; (b) a few logged interventions are **held out** to validate the simulator's predictions.

#### 3. Causal graph design

- Nodes: variables at time *t*; parents are variables at *t−1…t−L* (L ≤ 3) plus optional same-time parents.
- Edge attributes: `lag`, `strength` (standardised coefficient), `sign`, `confidence` (bootstrap frequency).
- Constraints: no edges into `exogenous` nodes; no backward-in-time edges; optional `tier` ordering for same-time edges (e.g. infrastructure → application → KPI).

#### 4. Discovery algorithm (MVP: PCMCI-lite)

1. Build a lag-expanded matrix `[X_t, X_{t-1}, …, X_{t-L}]` on the **baseline (normal) period**.
2. **Parent screening (PC1-style):** for each target `X_t^j`, start with all lagged candidates; drop candidates that are conditionally independent given the strongest remaining candidates (Fisher-z test on partial correlation), increasing conditioning-set size until stable.
3. **Momentary conditional independence (MCI):** re-test each surviving link `X_{t-τ}^i → X_t^j` conditioning on the parents of both ends. This removes spurious links caused by shared drivers and autocorrelation.
4. Orient same-time links using tiers/roles; leave unresolved ones undirected and flag them.
5. **Block bootstrap** (blocks preserve autocorrelation) ×50: edge `confidence` = fraction of resamples containing the edge. Show edges with confidence ≥ 0.6 as solid, 0.3–0.6 as dashed, below as hidden.
6. Baselines for comparison: (a) |correlation| > threshold, (b) VAR/Granger from statsmodels.

#### 5. Confounding

Example: `request_rate` drives both `cpu_util` and `db_queue_depth`, so those two correlate strongly. Conditioning on `request_rate` in step 3 removes the `cpu_util – db_queue_depth` link. The demo dataset includes this trap so the correlation baseline visibly fails. **Limit:** unobserved confounders cannot be removed; we report this as an assumption and run a "random common cause" sensitivity check.

#### 6. Root cause ranking

For each variable `v` inside the anomaly window:

1. **Mechanism shift** `S_v`: fit `v ~ parents(v)` on baseline; measure the standardised shift of residuals in the anomaly window (a large shift means the mechanism changed, even if parents look normal).
2. **Onset precedence** `P_v`: earlier CUSUM onset than its descendants raises the score; later onset than its parents lowers it.
3. **Counterfactual recovery** `C_v`: re-simulate the anomaly window with `v`'s mechanism restored to baseline; `C_v` = fraction of KPI deviation removed.
4. **Score** = weighted combination of `S_v`, `P_v`, `C_v` (weights fixed and documented; tuned only on a separate calibration scenario, not the demo). Output the top-k with each component shown.

Why this beats correlation ranking: downstream symptoms (e.g. `error_rate`) deviate most but have `C_v ≈ 0` and a late onset, so they rank low.

#### 7. Intervention simulation (`do`)

- Fit one ridge-regression structural equation per node on the graph: `X_t^j = Σ β · parents + ε`.
- To simulate `do(X = x)`: remove incoming edges of X, set it to `x` for the chosen steps, roll the system forward, compare KPI to the factual trajectory.
- **Uncertainty:** refit on 50 bootstrap samples → ensemble of trajectories → median and 5–95% band.

#### 8. Counterfactual reasoning

Abduction–action–prediction on the additive-noise model: (1) infer residuals `ε_t` from the observed anomaly window, (2) apply the intervention, (3) re-predict with the same residuals. Answers "what would the KPI have been *in this specific episode* if we had done X?" Valid only under the additive-noise, linear-approximation assumption.

#### 9. Minimal-intervention search

Candidates = controllable variables with allowed ranges and costs from metadata. Evaluate single actions, then pairs. Choose the action set with the lowest `cost × normalised change` such that ≥90% of ensemble trajectories bring the KPI inside its normal band within the horizon. Ties → fewer variables, then smaller magnitude.

#### 10. Confidence and uncertainty

| Quantity | Source |
|---|---|
| Edge confidence | Block-bootstrap frequency |
| Effect size interval | Bootstrap ensemble percentiles |
| Root-cause confidence | Score margin to next candidate + stability across bootstraps |
| Recommendation confidence | Fraction of ensemble members meeting the recovery goal |

#### 11. Validation and refutation (guards against over-claiming)

- **Ground truth** (synthetic): edge precision/recall/F1, structural Hamming distance, root-cause top-k, intervention correctness in the true simulator.
- **Placebo test:** shuffle a candidate cause in time; its effect should vanish.
- **Random common cause:** add a random confounder; edges should stay stable.
- **Held-out intervention test:** predicted effect of a logged action vs the observed effect.
- **Baselines:** correlation threshold, Granger/VAR; show they rank the wrong variable on the trap scenarios.

#### 12. Assumptions shown in the UI

1. No major unobserved confounders (causal sufficiency).
2. Causal Markov and faithfulness hold approximately.
3. Mechanisms are stable during the baseline period.
4. Lag window L covers true delays; sampling is fine enough.
5. Relationships are approximately linear/additive.
6. Controllable variables can be set independently as simulated.

#### 13. How we avoid "correlation proves causation"

Wording rules enforced in the explanation templates: "is consistent with", "most likely", never "proves/causes" without a confidence value; every claim links to its evidence (edge, shift score, counterfactual result) and to the assumption list; when confidence is low the system says so and withholds a recommendation instead of guessing.



## System architecture (design)

### System Architecture

> Status: **PROPOSED**. Implemented today: FastAPI foundation only (`app/main.py`, config, logging, health route, schemas). Everything below is planned.

#### Architecture diagram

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

#### Analysis sequence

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

#### Components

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

#### Data flow and typed contracts

Engines exchange **plain typed objects** (dataclasses/Pydantic models in `app/models/domain.py`), never HTTP objects or ORM rows. Services convert domain objects to API schemas and DB rows.

#### API communication

JSON over REST under `/api/v1`. Long analysis runs execute in a FastAPI background task; the client polls `GET /analysis/{id}` for `status`. Errors use the Phase 0 `ErrorResponse` envelope.

#### Independent testability

- Engines take a DataFrame + config and return a result object: unit-testable with the generator and a fixed seed, no server or DB.
- Services tested with an in-memory SQLite.
- API tested with `TestClient` and stub services.
- Evaluation harness (`evaluation/`) runs the whole pipeline against ground truth, independent of the UI.

#### Cross-cutting rules

- One seed per analysis; config snapshot stored with the run.
- Engines never import FastAPI or SQLAlchemy.
- Every causal output carries `confidence` and the list of assumptions it relies on.



## Technology stack

### Technology Stack

> Status: **PROPOSED**. Compatibility was checked against PyPI metadata on 2026-12-05 for **CPython 3.14**. Re-verify with `pip install --dry-run` before adding each package.

#### Compatibility check (Python 3.14)

| Package | Latest checked | 3.14 status | Verdict |
|---|---|---|---|
| numpy | 2.5.5 | cp314 wheels | Use |
| pandas | 3.1.2 | cp314 wheels | Use |
| scipy | 1.18.1 | cp314 wheels | Use |
| scikit-learn | 1.9.1 | cp314 wheels | Use (IsolationForest, Ridge) |
| statsmodels | 0.15.0 | cp314 wheels | Use (VAR/Granger baseline, tests) |
| networkx | 3.7 | pure Python, supports 3.14 (excludes 3.14.1 only) | Use for graph ops |
| SQLAlchemy | 2.1.x | wheels + pure Python | Use with SQLite |
| python-multipart | 0.0.34 | supports 3.14 | Needed for file upload |
| pyarrow | 26.x | cp314 wheels | Optional (Parquet) |
| **DoWhy** | 0.14 | **requires Python <3.14** | **Blocked** |
| **ruptures** | 1.1.10 | **requires Python <3.14** | **Blocked** (use own CUSUM) |
| causal-learn | 0.1.4.8 | no 3.14 classifier, heavy dependency tree | Avoid in MVP; optional benchmark only |
| EconML | 0.17.1 | wheels exist | Skip: heavy, solves heterogeneous treatment effects we do not need |
| tigramite (PCMCI) | 5.2.x | no 3.14 classifier | Avoid; implement a PCMCI-lite ourselves |
| pgmpy | 1.1.2 | supports <3.15 | Skip (not needed) |
| NOTEARS | no maintained pip package | n/a | Skip; weak on time-series, hard to tune |

#### Recommended stack

**Backend**: Python 3.14 · FastAPI · Pydantic v2 · pydantic-settings (already installed) · SQLAlchemy 2 + SQLite · python-multipart
**Data/ML**: NumPy · pandas · SciPy · scikit-learn · statsmodels · networkx
**Causal**: **in-house, lightweight engine** built on NumPy/SciPy/statsmodels (lagged PC-style discovery, ridge structural equations, simulation)
**Frontend**: React + Vite + TypeScript + Tailwind CSS · React Flow (causal graph) · Recharts (time series)
**Testing**: pytest · httpx (installed) · Vitest (frontend, optional)
**Infra**: Git/GitHub · `.env` configuration. No Docker for the MVP.

#### Why this stack

- **Own the causal core.** The libraries that would normally do it (DoWhy, tigramite, causal-learn) are not safely installable on 3.14. A small, transparent engine (~500 lines) is also easier to explain to judges and to test against ground truth.
- **SQLite over PostgreSQL**: zero setup on Windows, single file, enough for a single-user demo. SQLAlchemy keeps a later switch cheap.
- **statsmodels** adds credible baselines (Granger/VAR) to compare against, which strengthens the "beyond correlation" story.
- **React Flow + Recharts** are standard, well-documented, and map directly to the two main visuals (graph, time series).

#### Rejected / deferred

| Option | Reason |
|---|---|
| DoWhy | Python <3.14 only; its main value (refutation tests) is re-implemented simply (placebo, random common cause) |
| EconML | Heavy, aimed at treatment-effect heterogeneity |
| PyTorch / deep causal models | Unnecessary complexity and install size |
| PostgreSQL | Setup cost with no MVP benefit |
| Docker | Not needed for a local demo; revisit in Phase 9 if deploying |

#### Fallback if a 3.14 wheel is missing

Preferred: pin an older compatible version of that package. Last resort (needs your approval, since it changes your environment): a second venv on Python 3.12/3.13. Nothing in the plan requires this today.

#### Frontend note

Versions for React, Vite, Tailwind, `@xyflow/react` and Recharts are not pinned here; pick current stable releases at Phase 7 and record them in `package.json`. Node.js 20+ is required on the dev machine.



## Dataset strategy

### Dataset Strategy

> Status: **PROPOSED**. No dataset or generator exists yet.

#### Approach

**Synthetic-first.** Real systems never publish their true causal graph, so we cannot score discovery on them. We generate data from a **known structural causal model (SCM)**, then inject faults. Ground truth is exact and the dataset is reproducible from a seed. Public data is a secondary, illustrative check only.

#### Demo scenario: cloud web service

Time step: 1 minute · length: ~5,000 steps (≈3.5 days) · ~11 variables.

| Variable | Role | Notes |
|---|---|---|
| `request_rate` | exogenous | daily seasonality + noise; **confounder** |
| `deploy_event` | exogenous event (0/1) | injected |
| `replica_count` | controllable | cost: medium |
| `db_pool_size` | controllable | cost: low |
| `cache_hit_ratio` | exogenous (fault-injectable) | |
| `cpu_util` | internal | |
| `db_queue_depth` | internal | |
| `memory_usage` | internal, controllable via a "restart service" action | cost: high |
| `gc_pause_ms` | internal | |
| `latency_p95` | **KPI** | |
| `error_rate` | KPI / downstream symptom | |

##### Ground-truth edges (lag in steps)

```mermaid
flowchart LR
  request_rate -->|0| cpu_util
  replica_count -->|0, negative| cpu_util
  request_rate -->|1| db_queue_depth
  cache_hit_ratio -->|1, negative| db_queue_depth
  db_pool_size -->|1, negative| db_queue_depth
  deploy_event -->|1, leak| memory_usage
  memory_usage -->|1| gc_pause_ms
  gc_pause_ms -->|1| latency_p95
  cpu_util -->|1| latency_p95
  db_queue_depth -->|1| latency_p95
  latency_p95 -->|1| error_rate
```

Equations are linear with Gaussian noise (plus mild saturation clipping), e.g. `cpu_t = a·request_t − b·replicas_t + ε`.

##### Built-in traps

- **Confounder:** `cpu_util` and `db_queue_depth` correlate strongly through `request_rate` but have no edge.
- **Downstream symptom:** `error_rate` is the most anomalous variable but not a cause.

##### Injected failures (labelled)

| ID | Fault | True root cause | Best minimal fix |
|---|---|---|---|
| F1 | Bad deploy introduces memory leak (growing `memory_usage` slope) | `deploy_event → memory_usage` | Restart service, modelled as `do(memory_usage = baseline)` |
| F2 | Cache invalidation (`cache_hit_ratio` drops) | `cache_hit_ratio` | Increase `db_pool_size` (mitigation) |
| F3 | Traffic surge (`request_rate` ×2.5) | `request_rate` | Increase `replica_count` |

Events table logs deploys, scaling and config actions, including a few past interventions used for held-out validation.

#### Reproducibility

- Generator signature: `generate(scenario, seed, n_steps) → (metrics_df, events_df, metadata, truth)`.
- `truth` = JSON with edges (source, target, lag, sign, coefficient), fault windows, root causes and the best intervention.
- Same seed → byte-identical CSVs. Seeds and config stored in the AnalysisRun.
- Generated files go to `datasets/` (git-ignored if large); only the generator and the seed list are committed.

#### Evaluation protocol

1. **Calibration scenario** (separate seed/scenario) to tune score weights and thresholds.
2. **Test scenarios** (F1–F3 with unseen seeds) for reported numbers.
3. **Robustness runs:** vary noise level, series length, and add one mildly non-linear edge to show degradation honestly.
4. Metrics: edge precision/recall/F1, SHD, root-cause top-1/top-3, recommendation success in the true simulator, and the same for the correlation baseline.

#### Secondary datasets (optional, illustrative)

Use only if time permits; each must be checked for licence and format before use: SKAB (industrial anomaly benchmark), Tennessee Eastman process, RCAEval (microservice RCA benchmarks), NAB (generic anomaly series). They have labels for anomalies but little or no true causal graph, so they support the anomaly stage and qualitative RCA, not graph scoring.



## Database schema

### Database Schema

> Status: **PROPOSED**. No database exists yet. Target: SQLite via SQLAlchemy 2.

#### Storage decision (needs approval)

- **Metadata and results** live in SQLite tables.
- **Observations (the time series) live in files**, one per dataset (`data/datasets/{dataset_id}.parquet`, or CSV if pyarrow is not installed). Loading a wide DataFrame from a file is fast and simple; a row-per-value table is slow for pandas workloads.
- `Observation` is therefore a **logical** model: a long-format view `(timestamp, variable, value)` backed by that file, exposed through a Pydantic schema, not an SQL table.

#### Entity relationships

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

#### Tables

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

#### Notes

- Results (`result_json`, `evidence_json`) are JSON columns: they are read whole and never queried field-by-field.
- Deleting a Dataset cascades to its AnalysisRuns and their children and removes the data file.
- Migrations: skip Alembic for the MVP; create tables at startup; add Alembic only if the schema stabilises and persistence matters.



## API design

### API Design

> Status: **PROPOSED**. Only `GET /` and `GET /api/v1/health` exist today (Phase 0).

#### Conventions

- Base path `/api/v1`. JSON, UTF-8, ISO-8601 UTC timestamps, UUID string ids.
- **Refinement of your list:** health stays at `GET /api/v1/health` (already built and tested), not `/health`.
- Errors use the existing envelope: `{"error": str, "message": str, "detail": str | null}`.
- Long jobs: `POST /analysis/run` returns **202** and the client polls.
- Status values: `pending | running | completed | failed`.

#### Endpoints

##### 1. `GET /api/v1/health` — implemented
Liveness. Response `HealthResponse {status, service, version}`. Errors: none.

##### 2. `POST /api/v1/datasets/upload`
Upload metrics and optional events/metadata (multipart).
- Request: `metrics_file` (CSV, required) · `events_file` (CSV, optional) · `metadata_file` (JSON, optional) · form `name` (str).
- Response 201: `DatasetOut {id, name, n_rows, n_variables, start, end, step_seconds, variables[], created_at}`.
- Errors: 400 missing/invalid timestamp column · 413 file too large · 415 unsupported type · 422 schema/metadata validation failure.

##### 3. `POST /api/v1/datasets/demo`
Generate the synthetic scenario (also stores ground truth).
- Request: `{scenario: "cloud_service", seed: int = 42, n_steps: int = 5000, fault: "memory_leak" | "cache_invalidation" | "traffic_surge"}`.
- Response 201: `DatasetOut` (+ `has_ground_truth: true`).
- Errors: 422 unknown scenario/fault.

##### 4. `GET /api/v1/datasets`
List datasets. Response: `{items: DatasetOut[]}`. Errors: none.

##### 5. `GET /api/v1/datasets/{dataset_id}`
Dataset detail incl. variable metadata and a downsampled preview series.
- Response: `DatasetDetail {…DatasetOut, variables: VariableOut[], preview: {timestamps[], series{name: number[]}}}`.
- Errors: 404 dataset not found.

##### 6. `POST /api/v1/analysis/run`
Start the full pipeline.
- Request: `{dataset_id, kpi: str, baseline_window?: [start, end], anomaly_window?: [start, end] | null (auto-detect), max_lag: int = 3, n_bootstrap: int = 50, seed: int = 42}`.
- Response 202: `AnalysisOut {id, dataset_id, status, created_at}`.
- Errors: 404 dataset · 422 kpi not in dataset / bad windows / too few rows for baseline.

##### 7. `GET /api/v1/analysis/{analysis_id}`
Status and summary.
- Response: `AnalysisDetail {id, status, progress_stage, config, started_at, finished_at, error_message?, summary?: {n_anomalies, top_root_cause, top_recommendation}}`.
- Errors: 404.

##### 8. `GET /api/v1/analysis/{analysis_id}/anomalies`
- Response: `{kpi_windows: [{start, end, severity}], variables: [{name, onset, severity, series_ref}]}`.
- Errors: 404 · 409 analysis not completed.

##### 9. `GET /api/v1/causal-graph/{analysis_id}`
- Response: `CausalGraphOut {nodes: [{id, role, anomalous: bool}], edges: [{source, target, lag, strength, sign, confidence, oriented: bool}], assumptions: str[]}`.
- Errors: 404 · 409 not completed.

##### 10. `GET /api/v1/root-causes/{analysis_id}` *(added)*
- Response: `{items: [{variable, score, mechanism_shift, onset_precedence, counterfactual_recovery, confidence, evidence: str[]}]}` sorted by score.
- Errors: 404 · 409.

##### 11. `POST /api/v1/interventions/simulate`
Run a what-if.
- Request: `{analysis_id, interventions: [{variable, value, start, duration_steps}], horizon_steps: int = 120}`.
- Response: `SimulationOut {kpi: {timestamps[], factual[], counterfactual[], lower[], upper[]}, recovery_fraction, within_normal_band_probability, affected_variables[]}`.
- Errors: 404 analysis · 409 not completed · 422 variable not controllable/unknown or value outside allowed range.

##### 12. `GET /api/v1/recommendations/{analysis_id}`
- Response: `{items: [{rank, actions: [{variable, from_value, to_value}], cost, predicted_recovery, support (0–1), explanation_id}], withheld_reason?: str}`.
- Errors: 404 · 409.

##### 13. `GET /api/v1/explanations/{analysis_id}` *(added)*
- Response: `{summary: str, sections: [{title, text, evidence_refs[]}], assumptions: str[], confidence_notes: str[]}`.
- Errors: 404 · 409.

##### 14. `GET /api/v1/datasets/{dataset_id}/ground-truth` *(added, demo only)*
Used by the evaluation view. Response: `{edges[], faults[], root_causes[], best_intervention}`. Errors: 404 · 409 dataset has no ground truth.

#### Schema location

Pydantic models in `backend/app/schemas/` (`dataset.py`, `analysis.py`, `causal.py`, `intervention.py`, `recommendation.py`), reusing `ErrorResponse` and `HealthResponse` from `common.py`.



## Development roadmap

### Development Roadmap

> Status: **PROPOSED**. Phases 2–9 start only after you approve Phase 1. Effort uses S (≈½ day), M (≈1 day), L (≈2 days) for a small team; adjust once the deadline is known.

#### Target folder structure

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

#### Roadmap

```mermaid
flowchart LR
  P1[1 Plan] --> P2[2 Data] --> P3[3 Anomaly] --> P4[4 Causal] --> P5[5 What-if]
  P5 --> P6[6 Backend integration] --> P7[7 Frontend] --> P8[8 Explainability] --> P9[9 Test and demo]
```

##### Phase 2 — Data Engineering (M–L)
- **Objective:** reliable data in, reproducible synthetic ground truth.
- **Deliverables:** ingestion + preprocessing engines, `datagen/cloud_service.py`, truth JSON, SQLAlchemy models, dataset endpoints (upload, demo, list, detail).
- **Tech:** pandas, numpy, SQLAlchemy, python-multipart.
- **Depends on:** Phase 1 approval.
- **Done when:** same seed gives identical CSV; uploads validated; unit tests pass; demo dataset visible via API.

##### Phase 3 — Anomaly Detection (S–M)
- **Objective:** find when and where behaviour deviates.
- **Deliverables:** robust-z, own CUSUM onset, IsolationForest KPI window; `AnomalyReport`.
- **Tech:** numpy, scikit-learn.
- **Depends on:** Phase 2.
- **Done when:** injected fault windows detected with onset within a few steps on all 3 scenarios; low false-alarm rate on the baseline.

##### Phase 4 — Causal Inference (L, highest risk)
- **Objective:** lag-aware graph with confidence.
- **Deliverables:** PCMCI-lite discovery, block bootstrap, correlation and Granger baselines, graph scoring vs truth, `evaluation/run_benchmark.py`.
- **Tech:** numpy, scipy, statsmodels, networkx.
- **Depends on:** Phase 2 (3 for windows).
- **Done when:** edge F1 beats correlation baseline on the demo data; the confounder trap edge is absent; results stable across seeds.

##### Phase 5 — Intervention and What-if (M–L)
- **Objective:** simulate `do()`, counterfactuals, and root-cause ranking.
- **Deliverables:** structural-equation fitting, simulator, bootstrap ensemble, root-cause scoring, minimal-intervention search.
- **Tech:** numpy, scikit-learn (Ridge).
- **Depends on:** Phases 3–4.
- **Done when:** root cause top-1 on ≥2/3 scenarios and top-3 on all; recommended action restores the KPI in the true simulator; held-out intervention prediction error reported.

##### Phase 6 — Backend Integration (M)
- **Objective:** one API drives the whole pipeline.
- **Deliverables:** AnalysisService, background execution, analysis/graph/root-cause/simulate/recommendation endpoints, error handling, API tests.
- **Tech:** FastAPI, SQLAlchemy.
- **Depends on:** Phases 2–5.
- **Done when:** `POST /analysis/run` → poll → all result endpoints return valid data in tests.

##### Phase 7 — Frontend Development (L)
- **Objective:** usable dashboard.
- **Deliverables:** Vite + React + TS + Tailwind app; dataset page; anomaly timeline (Recharts); causal graph (React Flow); root-cause table; what-if panel; recommendation card.
- **Tech:** React, Vite, TypeScript, Tailwind, `@xyflow/react`, Recharts.
- **Depends on:** Phase 6 API contract (can start with mocked responses earlier).
- **Done when:** full demo flow works in the browser without the console.

##### Phase 8 — Explainability and Intelligence (M)
- **Objective:** trustworthy language and honesty features.
- **Deliverables:** template explanations, assumptions panel, confidence badges, refutation checks (placebo, random common cause), "recommendation withheld" logic.
- **Tech:** Python templates; optional LLM paraphrase (off by default).
- **Depends on:** Phases 4–7.
- **Done when:** every claim in the UI links to evidence; low-confidence cases produce a caution, not a guess.

##### Phase 9 — Testing, Deployment and Demo (M)
- **Objective:** a rehearsed, reliable demo.
- **Deliverables:** test pass, benchmark table (ours vs baselines), one-command run scripts for Windows, demo script, backup recorded run, README rewrite.
- **Tech:** pytest, (Vitest optional), PowerShell scripts; Docker only if a hosted demo is needed.
- **Depends on:** all.
- **Done when:** clean-machine run succeeds; demo takes <5 min; failure fallback ready.

#### Fallbacks if time runs short

- Phase 4 slips → ship Granger/VAR + tier constraints as the graph and say so.
- Phase 7 slips → one-page dashboard with graph + chart + recommendation only.
- Phase 8 refutation checks → drop the placebo test, keep assumptions panel.



## Data pipeline

### Phase 2 — Data Engineering & Pipeline

Reliable, reproducible data foundation for the causal-AI system. **No anomaly detection or causal discovery lives here** — labels and ground truth exist only for later evaluation.

#### 1. Synthetic industrial system
Generated from an explicit **structural causal model** (`app/data/generators/scm.py`). The same equation table drives the simulation *and* the exported ground truth, so they cannot disagree.

Dynamics per variable: `x[t] = ar·x[t-1] + (1-ar)·(intercept + Σ coef·parent[t-lag] + Σ fault_coef·severity[t]) + process_noise`, then measurement noise. All physical edges have lag ≥ 1.

| Variable | Role | Parents (lag in steps) |
|---|---|---|
| load_setpoint_pct, ambient_temp_c | exogenous | — |
| motor_rpm | process | load (1) |
| coolant_flow_lpm | process | cooling fault |
| coolant_temp_c | process | ambient (1), flow (1) |
| motor_temp_c | process | coolant_temp (2), rpm (1), bearing fault, sensor fault (measurement only) |
| motor_vibration_mm_s | process | rpm (1), bearing fault |
| hydraulic_pressure_bar | process | rpm (1), pressure fault |
| conveyor_speed_mps | process | pressure (1) |
| power_kw | process | rpm (1), vibration (1) |
| production_output_upm | KPI | conveyor (1) |

Latent fault nodes: `fault_cooling`, `fault_pressure`, `fault_bearing`, `fault_sensor`. Interaction: cooling degradation accelerates bearing wear (`severity × (1 + 0.5·cooling)`, clipped at 1.3). Sensor faults corrupt only the **measurement** (the true system is unaffected), so they do not propagate downstream.

#### 2. Scenarios
`cooling_degradation`, `hydraulic_pressure_loss`, `bearing_degradation`, `sensor_malfunction`, `multi_fault` (cooling + bearing interacting), `preventive_maintenance` (shutdown = do(load=0) for 30 steps, faults reset). Default schedule places them at fractions 0.07 / 0.24 / 0.40 / 0.58 / 0.72 / 0.93 of the run; the rest is normal operation.

#### 3. Ground truth & labels (evaluation only)
- `GET /datasets/{id}/ground-truth`: edges (source, target, lag, coefficient, kind), fault effects, episodes with start/end, root cause, affected variables, recommended fix, and documented simplifications.
- Labels file: `episode_id, scenario, is_abnormal, fault_*_severity`. Never used as a feature; `leakage_checks` in the quality report enforces this.

#### 4. Injected data-quality issues (default on)
Missing cells (0.4%), gaps of 3/4/5/20 steps, isolated spikes (10–20× the std of the first difference), 5 duplicate rows. Disable with `inject_quality_issues=false` / `--clean-data`.

#### 5. Pipeline
1. **Validate** (`validation/`): required `timestamp`, parseable and sorted timestamps, duplicates, non-numeric / infinite / out-of-range values, constant / all-missing columns, irregular sampling, high missing rate. Errors reject the dataset (HTTP 422 with `issues`); warnings are reported.
2. **Clean** (`preprocessing/cleaning.py`): sort, drop duplicate timestamps, nullify physically impossible values, regularise the time grid, forward-fill gaps ≤ 5 steps (longer gaps stay missing and are reported). Outliers are flagged with a centred Hampel filter; **only isolated (≤ 2 step), extreme (z > 12) spikes whose neighbours agree are corrected**. Step changes, sustained shifts and genuine failures are preserved.
3. **Features** (`preprocessing/features.py`): strictly causal (trailing windows, positive shifts). Per variable: `roll_mean_10`, `roll_std_10`, `ma_60`, `roc_1`, `lag_1..3`; plus health indicators `health__cooling|hydraulic|bearing|thermal` (NaN while the motor is stopped). 81 feature columns.
4. **Scaling** (`preprocessing/scaling.py`): invertible median/MAD `RobustScaler`; the processed table keeps original units, scaler parameters are stored in metadata.
5. **Quality report** (`ingestion/quality.py`): counts, missing, duplicates, coverage, normal/abnormal/maintenance/transition split, scenario and event distributions, cleaning actions, leakage checks.

#### 6. Storage (`backend/datasets/`, git-ignored)
```
raw/{id}_metrics.csv  raw/{id}_events.csv  raw/{id}_labels.csv
processed/{id}_processed.csv      # cleaned metrics + features
metadata/{id}.json                # quality report, ground truth, scenarios, scaler, config
metadata/neuroroute.db            # SQLite registry (datasets, system_variables)
```
IDs match `^ds_[0-9a-f]{12}$` (path-traversal guard). CSV is used; Parquet was not added to avoid a `pyarrow` dependency on Python 3.14.

#### 7. API (`/api/v1/datasets`)
`POST /generate`, `POST /upload` (multipart, `metrics_file` + optional `events_file`, 25 MB limit), `GET /`, `GET /{id}`, `GET /{id}/preview?source=raw|processed|events|labels&rows&offset`, `GET /{id}/statistics` (includes quality report), `GET /{id}/ground-truth`.
Errors use one envelope: `{error, message, detail, issues}` — 400, 404, 413, 422.

#### 8. Commands (from `backend/`, Windows)
```
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m app.data.generate --seed 42 --n-steps 10000
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

#### 9. Limitations
- Linear Gaussian SCM; real plants have non-linearities and non-stationarity.
- Lags are in steps, not seconds; changing `step_seconds` does not rescale physics.
- Processed CSVs are large (81 feature columns).
- Phase 2 tests ran on Python 3.13 in the sandbox; target runtime is 3.14.
- DoWhy 0.14 and ruptures require Python < 3.14 and causal-learn / tigramite list no 3.14 support — a Phase 3 decision.



# Part 3 - Phases 3-5: anomaly, causal, intervention




## Anomaly detection

### Phase 3 — Anomaly Detection Engine

Detects *that* and *when* a sensor misbehaves. It does **not** say *why* (root cause is Phase 4).
Code: `backend/app/anomaly/` (engine), `services/anomaly_service.py`, `api/routes/anomalies.py`.

#### 1. Architecture

```
processed CSV (clean metrics + Phase 2 features) ──► AnomalyService (loads; labels read ONLY for evaluation)
                                                        │
                                          AnomalyEngine.fit(train window)   ← only place models are fitted
                                                        │
                                          AnomalyEngine.detect(all rows)    ← no labels, trailing windows only
   ContextModel ─► residual z ─► detectors (robust_z | cusum | mahalanobis | iforest)
        │                                   │
   out-of-context guard ──────────────► alarms ─► episodes ─► type + severity + explanation ─► AnomalyReport
                                                        │
                                          evaluation.py (labels used here, after detection)
                                                        │
                                          SQLite AnomalyRun row + anomalies/{run_id}.json
```

| Module | Role |
|---|---|
| `config.py` | `AnomalyConfig`, `SeverityThresholds` (all knobs, validated) |
| `context.py` | context-conditioned baseline ("expected value") + guard |
| `detectors.py` | the four detectors |
| `engine.py` | fit / detect, episode building, related Phase 2 features |
| `severity.py`, `explain.py` | severity rule, plain-language explanations |
| `evaluation.py` | metrics, per-scenario, limitations, markdown report |
| `run.py` | CLI for multi-seed evaluation reports |

#### 2. Algorithms and why

Intuition: a sensor value is only "abnormal" relative to what it *should* be given the plant's operating conditions (load, ambient temperature). So we first predict the expected value, then flag unusual residuals.

- **Baseline:** ridge regression on trailing means (windows 1/5/20) of `load_setpoint_pct` and `ambient_temp_c` only. Sensors that can fail are never used as context. Fitted on the training window; residual scale = max(in-sample, held-out calibration) MAD-sigma. Not causal discovery.
- **Prediction-interval inflation:** z is divided by sqrt(1 + d²/n_eff), because slow inputs give few independent samples, so slopes are uncertain far from training conditions. This fixed a 34% FPR on a held-out seed.
- **robust_z** (MAD-based): point rule (|z| ≥ 8) + sustained rule (|z| ≥ 4 for 3 steps, hysteresis). Catches spikes/drops and level shifts.
- **cusum**: two-sided CUSUM on AR(1)-whitened residuals. Catches slow drift and early onset.
- **mahalanobis**: multivariate distance on 5-step residual vectors. Catches collective anomalies where no single sensor is extreme.
- **iforest** (optional, scikit-learn): included for comparison; weak here (recall ~0.2) and reported honestly.
- **ensemble**: a row is alarmed when ≥ 2 requested methods agree.
- **Skipped:** plain z-score/IQR (MAD is the robust version of both); LOF (adds cost, no gain over Mahalanobis on this data); change-point libraries such as `ruptures` (no Python 3.14 support) — CUSUM covers onset detection.

Default methods: `robust_z`, `cusum`, `mahalanobis` (numpy/pandas only).

#### 3. Feature usage (Phase 2 pipeline)

The engine reads the processed CSV. Alarms use clean metric values; Phase 2 features enrich each anomaly's `related_features`: `{var}__roll_mean_10`, `{var}__roc_1`, `health__*`, and the `{var}__ma_60` baseline before onset.

#### 4. No-leakage guarantees

- Trailing windows only; alarms are emitted only after the training window.
- `AnomalyEngine` has no label parameter; labels are read by the service after detection.
- Scalers/models fit on the training window only.
- Tests: truncating the future changes no past alarm; data after the training window does not affect fitting; seeds give identical output.

#### 5. Out-of-context guard

If a context variable leaves its training range ± 6 training std (e.g. planned shutdown), alarms are suppressed, plus a 60-step settle. A report note appears when > 25% of rows are suppressed.

#### 6. Anomaly types

`spike`/`drop` (≤ 2 steps), `level_shift` (< 60 steps), `drift` (plateau reached after ≥ 25% of duration), `persistent_deviation` (≥ 60 steps), `collective` (multivariate). `contextual = true` when the raw value is in normal range (|global z| < 4) but the residual is not.

#### 7. Severity (not failure probability)

`ratio = peak evidence / alarm threshold` (univariate: |residual z| / 4; multivariate: distance / threshold).

| Severity | Ratio (configurable) |
|---|---|
| LOW | < 2 |
| MEDIUM | ≥ 2 |
| HIGH | ≥ 4 |
| CRITICAL | ≥ 8 |

Episodes lasting ≥ 60 steps are escalated one level (cap CRITICAL). Set via `config.severity`.

#### 8. API (`/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| POST | `/datasets/{dataset_id}/anomaly-runs` | run detection (201; body optional: `config`, `evaluate`) |
| GET | `/datasets/{dataset_id}/anomaly-runs` | list runs |
| GET | `/anomaly-runs/{run_id}` | run summary + report notes |
| GET | `/anomaly-runs/{run_id}/anomalies` | filter: `severity`, `min_severity`, `variable`, `method`, `anomaly_type`, `start`, `end`; `sort`=time\|severity\|score; `limit` 1–500, `offset` |
| GET | `/anomaly-runs/{run_id}/statistics` | counts by severity / method / sensor / type |
| GET | `/anomaly-runs/{run_id}/evaluation` | method comparison (404 if not evaluated) |

Errors use the existing envelope `{error, message, detail, issues}`: 400 (engine error), 404 (unknown dataset/run), 422 (validation).

#### 9. Evaluation

Labels are used only here. Positives = `is_abnormal` rows; negatives = `normal` scenario rows; maintenance/transition rows excluded from the confusion matrix (alarm rates reported separately); training window excluded.

**Default dataset (seed 42, 10k steps, 500-row training window):**

| Method | Precision | Recall | F1 | FPR | Latency (steps) |
|---|---|---|---|---|---|
| robust_z | 0.992 | 0.989 | 0.991 | 0.0033 | 5.8 |
| cusum | 0.993 | 0.981 | 0.987 | 0.0030 | 10.4 |
| mahalanobis | 0.979 | 0.969 | 0.974 | 0.0089 | 12.8 |
| iforest | 0.985 | 0.278 | 0.433 | 0.0019 | 78.2 |
| ensemble | 0.988 | 0.983 | 0.985 | 0.0053 | 9.6 |

**Tuned seeds (42, 7, 2024, 123, 99) — optimistic:** ensemble P 0.998, R 0.946, F1 0.971, FPR 0.0011.
**Held-out seeds (1001, 2002, 3003, 4004, 5005) — unbiased:** ensemble P 0.995, R 0.921 [0.791–0.977], F1 0.955, FPR 0.0020, latency 18.9 steps; robust_z F1 0.951, cusum 0.952, mahalanobis 0.955, iforest F1 0.286.
**Short datasets:** deliberately cautious — ensemble recall 0.73 (n=4000), 0.29 (n=2500), FPR ≈ 0, 52–69% rows suppressed; Mahalanobis FPR 25% at n=2500 (125-row training).

Full tables: `evaluation/anomaly_report_seed*.md`, `evaluation/anomaly_summary_*.md`.

#### 10. Limitations

- Synthetic, linear-Gaussian generator resembles the engine's assumptions; real data will score lower.
- Only 5 fault episodes per dataset; per-scenario numbers are noisy.
- Injected measurement spikes are labelled normal, so correct flags count as false positives.
- Latency is measured against the label threshold, not the physical onset.
- Defaults were tuned on 8 seeds; use held-out numbers.
- Needs ~300+ clean training rows; short windows reduce recall.
- Context variables are an explicit config list (load, ambient), not discovered.
- IsolationForest is weak here. Co-occurring sensors in explanations are **not** causal statements.

#### 11. Python 3.14 / Windows notes

- Default install needs only numpy/pandas (already in `requirements.txt`). `requirements-optional.txt` adds scikit-learn for `iforest` only; verify a cp314 wheel installs before relying on it.
- Change-point libraries (`ruptures`) lack Python 3.14 support and were not used.
- The Windows Code Integrity block on `pandas/_libs/tslibs/fields.cp314-win_amd64.pyd` is an environment issue. It was not touched or bypassed; resolve with your administrator or an allowed Python build. **Nothing in Phase 3 was run on your Windows machine** — all test numbers come from a Linux sandbox (Python 3.13).

#### 12. How to run

```powershell
cd backend
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m app.anomaly.run --seed 42 --out-dir ..\evaluation
.venv\Scripts\python.exe -m app.anomaly.run --seed 1001 2002 3003 --out-dir ..\evaluation
.venv\Scripts\python.exe -m uvicorn app.main:app --reload   # then /docs
```



## Causal discovery

### Phase 4 — Causal Discovery & Root-Cause Intelligence

Answers *what drives what* (a lagged causal graph) and *which variable is the likely root cause of an incident*, with
evidence and honest uncertainty. Everything is a **hypothesis under stated assumptions**, never proof. Phase 5
(intervention simulation, what-if, recommendations) is **not** implemented.
Code: `backend/app/causal/`, `services/causal_service.py`, `api/routes/causal.py`.

#### 1. Architecture

```
Phase 3 run (anomalies + operating-context guard)
        │ baseline_mask: rows outside padded anomaly episodes and outside the operating context (label-free)
        ▼
 discover()  ── PCMCI-lite on baseline rows only ──► CausalGraph (edges: lag, strength, confidence, evidence)
        │
        ▼
 rank_root_causes(frame, graph, anomalies, baseline)  ──► incidents → ranked hypotheses
        │
        ├─► viz.build_view()  → frontend JSON (highlights, overlays, filters)
        └─► evaluation.evaluate_all()  ← the ONLY place the Phase 2 ground truth is read (after inference)
```

| Module | Role |
|---|---|
| `config.py` | `CausalConfig`, `RootCauseWeights` (every threshold configurable and validated) |
| `discovery.py` | PCMCI-lite, block bootstrap, edge construction |
| `graph.py` | `CausalEdge`, `CausalNode`, `CausalGraph`, assumptions |
| `rootcause.py` | incidents, mechanism models, scoring, explanations |
| `baseline.py` | clean baseline selection from Phase 3 outputs |
| `baselines.py` | naive comparison methods (correlation threshold, pairwise Granger) |
| `viz.py` | graph JSON for a frontend |
| `evaluation.py`, `run.py` | metrics vs ground truth; CLI |

Domain knowledge is kept separate from learned structure: the only prior is the config list of plant inputs
(`exogenous`: load, ambient temperature) which may not have learned parents, plus optional `forbidden_edges`.
The Phase 2 ground truth is never given to inference (enforced by tests that scan the source and the signatures).

#### 2. Algorithms, assumptions, suitability

**Selected: PCMCI-lite** (numpy only). Per target sensor: (1) lag-expand the baseline data (trailing values only);
(2) PC1 screening with Fisher-z partial correlations; (3) MCI re-test conditioning on the target's other parents *and the
source's own parents* (removes links caused by autocorrelation and shared drivers); (4) block bootstrap → confidence.

| Algorithm | Decision | Why |
|---|---|---|
| PCMCI-lite | **implemented** | designed for lagged, autocorrelated series; time gives direction; handles shared drivers |
| Pairwise Granger | baseline only | unconditioned, so it links every indirect pair (≈4× too many edges here) |
| Correlation threshold | baseline only | symmetric; confounding and chains create most of its edges |
| PC (static) | not used | ignores time order, so it cannot orient most edges in autocorrelated data |
| LiNGAM | not used | needs non-Gaussian noise and no autocorrelation; the data is Gaussian and strongly autocorrelated |
| `tigramite`, `causal-learn`, `statsmodels` | not used | extra compiled dependencies; not verified for Python 3.14 on Windows |

**Assumptions** (also returned by the API): no important hidden common causes; Markov + faithfulness; stable, roughly linear
mechanisms on the clean baseline; lag window covers true delays; independent sensor noise; inputs are not caused by sensors.

**Confounding.** Conditioning removes the link between two effects of one *observed* driver (tested). A *hidden* driver
cannot be removed: tests show it produces an undirected same-time link and even a spurious lagged edge, so every edge
carries the assumption text.

**Temporal handling.** Only trailing values are used. Lag ≥ 1 edges are directed by time order. Lag-0 links cannot be
oriented, so they are `undirected`, `tentative`, and never `supported`. Edges report the dominant lag plus `other_lags`.

#### 3. Graph representation

`CausalEdge`: `source, target, direction` (`directed|undirected`), `lag`, `contemporaneous`, `sign`, `strength`
(|partial correlation|), `partial_correlation`, `p_value`, `confidence` (bootstrap frequency), `lag_confidence`,
`status` (`supported` ≥ 0.7 and lagged / `tentative` ≥ 0.4; below 0.4 not reported), `method`, `other_lags`, `evidence[]`,
`causal_claim`. Without bootstrap nothing can be `supported`. Edges below the tentative confidence are dropped.

`GET /graph` returns `nodes` (metadata, `anomaly` overlay, `root_cause`, `downstream_impact`, `explained_effect`) and `edges`
(`style` solid/dashed/dotted, `weight`, `on_root_path`, `evidence`), plus `legend` and applied `filters`.

#### 4. Root-cause scoring

Idea: the root cause is not the sensor that moved most; it is the sensor whose behaviour **given its discovered causes** changed.
Anomalies from Phase 3 are merged per sensor, then clustered into **incidents** (gap ≤ `incident_gap_steps`).
Per candidate *v*, all components in 0–1:

| Component | Definition |
|---|---|
| mechanism_shift | 75th percentile of \|residual z\| of *v* vs a ridge model on its discovered parents (with an extrapolation penalty), ÷ `shift_saturation` (8) |
| onset_precedence | share of anomalous descendants that start no earlier than *v* (tolerance 10 steps); capped at 0.2 if an anomalous ancestor started clearly earlier; 0.5 if no descendants |
| downstream_coverage | share of the other anomalous variables reachable from *v* along discovered edges (0.5 for a lone sensor) |

`score = w·components` (defaults 0.5 / 0.2 / 0.3, configurable, normalised). Eligibility: shift ≥ `min_shift_z` (1.5), and a plant input
needs an anomalous downstream response. `confidence = score × (0.6 + 0.4·stability) × (0.7 + 0.3·margin)` where stability is the mean
bootstrap confidence of the edges to the explained anomalies and margin is the lead over the next candidate.
**It is a ranking confidence, not a probability.**

Incident kinds: `failure`, `operating_condition_change` (only plant inputs deviated, e.g. planned shutdown), `transient`
(< `min_incident_steps` rows, e.g. an isolated spike), `unexplained`. Each hypothesis lists supporting Phase 3 anomalies, downstream
effects with path/lag/temporal consistency, temporal and graph evidence, an explanation, alternatives and uncertainty notes
(e.g. "no downstream effects: could be a sensor fault", "candidates deviate independently: a hidden common cause cannot be excluded").

#### 5. API (`/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| POST | `/datasets/{id}/causal-runs` | run discovery + ranking (body optional: `config`, `anomaly_run_id`, `evaluate`) |
| GET | `/datasets/{id}/causal-runs` | list runs |
| GET | `/causal-runs/{run_id}` | summary, parameters, assumptions, warnings |
| GET | `/causal-runs/{run_id}/graph` | visualization JSON; filters `min_confidence, status, variable (repeat), only_anomalous, include_contemporaneous, incident_id, max_lag` |
| GET | `/causal-runs/{run_id}/edges` | paged edge list; filters `source, target, status, min_confidence, lag, contemporaneous`; `sort=confidence|strength|lag` |
| GET | `/causal-runs/{run_id}/edges/{source}/{target}` | evidence and confidence of one edge, hypotheses using it |
| GET | `/causal-runs/{run_id}/root-causes` | paged incidents with ranked hypotheses; filters `incident_id, kind, min_confidence` |
| GET | `/causal-runs/{run_id}/variables/{variable}` | parents, children, ancestors, descendants, anomaly and hypothesis involvement |
| GET | `/causal-runs/{run_id}/evaluation` | graph and ranking metrics vs ground truth (404 if not evaluated) |

Errors use the existing envelope `{error, message, detail, issues}`: 400 (unknown variable, too little clean data, foreign anomaly run, bad filter), 404, 422.
If no `anomaly_run_id` is given, Phase 3 runs with defaults first.

#### 6. Evaluation (ground truth used only for scoring)

Truth = observed-to-observed physical edges of the Phase 2 model (11 edges). Root-cause truth = the sensors a latent fault acts on (its direct effects). Reports in `evaluation/causal_*.md`.

**Seeds never inspected during development (8008, 9009, 1111, 12121, 13131), mean [min–max]:**

| Method | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction acc | Lag acc |
|---|---|---|---|---|---|---|---|
| PCMCI-lite (this engine) | 0.85 | 0.91 | 0.88 [0.82–0.96] | 0.88 | 2.8 [1–4] | 1.00 | 0.98 [0.89–1.00] |
| PCMCI-lite, supported only | 0.91 | 0.91 | 0.91 | 0.91 | 2.0 | 1.00 | 0.98 |
| Pairwise Granger | 0.33 | 1.00 | 0.49 | 0.35 | 28.2 | 0.68 | 0.84 |
| Correlation ≥ 0.6 | 0.32 | 0.91 | 0.48 | 0.00 | 32 | – | – |

| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |
|---|---|---|---|---|
| This engine | 1.00 | 1.00 | 1.00 | 0.96 |
| Most anomalous sensor | 0.96 [0.80–1.00] | – | 0.98 | 0.56 |
| Earliest onset | 0.88 [0.80–1.00] | – | 0.94 | 0.56 |

False failure incidents per dataset: 0.0. **Development seeds (42, 7, 2024, 1001, 2002, 3003)** are optimistic: skeleton F1 0.87, root-cause top-1 0.93, top-3 1.00.

**Reading these numbers honestly.** Top-1 is nearly tied with "most anomalous sensor" because in this generator the faulty sensor is also the most anomalous one. The real gain is the candidate list: 0.96 vs 0.56 precision (explained downstream effects are removed). A designed trap (tests) where an effect is amplified 3× shows the engine still ranks the true cause first. The 2–3 missed or extra edges are weak links (small effect relative to noise, e.g. motor_rpm → vibration) and one lag-ambiguous load → pressure link. Lag accuracy is high only for edges that were found.

#### 7. Limitations

- Synthetic, linear, Gaussian, acyclic data close to the method's assumptions; real plants will score lower.
- Hidden confounders cannot be excluded; a latent fault hitting two sensors appears as two roots (flagged as uncertainty).
- Weak true edges (effect ≪ noise, collinear through a slow input) are missed; slow inputs make lags ambiguous.
- Bootstrap confidence measures stability, not truth; stable wrong edges are possible.
- Needs enough clean baseline rows (default ≥ 400 after excluding anomalies and shutdowns); short datasets give a sparser graph.
- Depends on Phase 3: anomalies Phase 3 misses cannot be ranked; its onset errors affect temporal evidence.
- Only 5 fault episodes per dataset; defaults were tuned on a few seeds; fresh-seed numbers are the least biased.
- Not implemented (Phase 5): interventions, counterfactuals, treatment effects, maintenance recommendations.

#### 8. Dependencies and environment

No new dependencies: numpy, pandas, pydantic, SQLAlchemy only (`requirements.txt` unchanged). Nothing compiled beyond what Phase 2 already needs.
The Windows Code Integrity block on `pandas/_libs/tslibs/fields.cp314-win_amd64.pyd` is an environment issue; it was not touched or bypassed
(do not disable the policy; ask your administrator or use an allowed Python build). **All results above come from a Linux sandbox (Python 3.13), not from your Windows machine.**

#### 9. How to run

```powershell
cd backend
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m app.causal.run --seed 8008 9009 --out-dir ..\evaluation
.venv\Scripts\python.exe -m uvicorn app.main:app --reload   # POST /api/v1/datasets/generate, then /datasets/{id}/causal-runs
```



## Intervention engine

### Phase 5 — Intervention Engine & What-If Simulation

Answers: *what happens if we intervene on a variable, which intervention reduces the detected failure, what does it
cost, what is the smallest effective one, and how sure are we?* Every number is a **model estimate under stated
assumptions**, never a guarantee. Phase 6 (frontend / final integration) is **not** implemented.
Code: `backend/app/intervention/`, `services/intervention_service.py`, `api/routes/interventions.py`, `schemas/intervention.py`.

#### 1. Architecture

```
Phase 3 (anomaly run, ContextModel)      Phase 4 (CausalGraph, incidents, hypotheses)
              │                                        │
              └─────────────┬──────────────────────────┘
                            ▼
   InterventionEngine.build(frame, graph, incidents, context, guard, config, incident_id)
        1. anchor row  = incident start + 0.75 x duration  (or `anchor_at`)      -- "now"; later rows are never read
        2. StructuralModel.fit(rows <= anchor)  -- one lagged equation per node, on Phase 4 directed edges
        3. AnchorState  = recent history + hidden fault offsets + held inputs
        4. bootstrap ensemble of the coefficients (uncertainty)
                            │
   ┌────────────────────────┼─────────────────────────────┐
   ▼                        ▼                             ▼
 evaluate(do(...))      optimize()                    outcome()/explain
 (simulate, score)      (search + constraints)        (JSON for the API / a frontend)
        └────────── persisted as scenarios / simulations (SQLite + interventions/*.json) ──────────┘

 evaluation.py / run.py  <- the ONLY code that reads the true equations, true states or labels (after the engine answered)
```

| Module | Role |
|---|---|
| `config.py` | `FullConfig` = `SimulationConfig`, `SafetyConfig`, `CostModel`, `TargetSpec`, `OptimizerConfig`/`ObjectiveWeights` — all configurable, validated, illustrative |
| `model.py` | `StructuralModel`: equations, ensemble, hidden offsets, do-operator simulation |
| `fitting.py` | which rows may fit which equation (label-free: Phase 3 guard + Phase 4 incidents) |
| `interventions.py` | `InterventionSpec`, validation (ranges, move size, duplicates, incompatible pairs), resolution, cost |
| `risk.py` | anomaly score via the Phase 3 `ContextModel`, severity, residual risk |
| `engine.py` | facade: build, evaluate, outcome (series, targets, downstream, cost, confidence), safety |
| `optimizer.py` | smallest effective, cheapest, safe option; partial / infeasible handling |
| `explain.py` | templated explanations filled only from simulation outputs |
| `evaluation.py`, `run.py` | oracle scoring vs the known true equations; CLI |

Variables are **only** those of the project catalogue. Three are actuators: `load_setpoint_pct`, `coolant_flow_lpm`,
`hydraulic_pressure_bar`. Internal sensors accept `do()` only as an explicitly labelled *hypothetical*
(`allow_hypothetical`) and are never optimised or recommended; `ambient_temp_c` and the latent fault nodes cannot be
intervened on. No lubrication (or any other) variable is invented.

#### 2. Causal simulation methodology

* **Structure** comes from the Phase 4 graph (directed, lag >= 1, supported or tentative edges). Coefficients are
  re-estimated here by ridge regression on rows up to the anchor; a variable's equation excludes incident windows where
  it is a hypothesised root cause (its mechanism changed), downstream equations keep them.
* **do-operator.** `do(X = x)` *replaces* the equation of X (its incoming edges and its hidden offset are cut) and the
  change travels only along the **outgoing** edges of X, with their lags. Intervening on a descendant does not move its
  ancestors (tested). Values are never edited downstream by hand and correlations are never "changed".
* **Held inputs.** Plant inputs (`ambient_temp_c`) and the operator-set load stay at their current level unless
  intervened on. Interventions may start later (`start_step`) and ramp (`ramp_steps`).
* **Hidden mechanism shifts.** If the last 20 one-step residuals of a node are significantly non-zero (t >= 3) they are
  treated as a persistent offset (e.g. a developing fault), kept over the horizon, and removed only if that node is
  itself intervened on. This is how `do(coolant_flow)` removes the cooling fault while `do(load)` does not.
* **Three kinds of values are kept apart:** *observed* (data up to now), *model-estimated* (the no-intervention
  forecast) and *simulated counterfactual* (under do()). Every series carries a `provenance` field.
* **Time horizon.** Default 120 steps (60 s each), checkpoints at 10/30/60/120 and a settling step.
* **Uncertainty.** A block-bootstrap ensemble (default 30 models, seeded) gives 5-95 % bands, the share of models that
  meet the target, paired effects vs the baseline, and an extrapolation flag when simulated states leave the training
  range. The bands cover **parameter** uncertainty only.
* **Anomaly score / "failure".** Phase 3 context-conditioned residual z-scores, measured against what is normal for the
  operating conditions at the anchor and in the direction of the observed failure (`target.context = frozen`; otherwise
  an anomaly could be "cured" merely by moving the operating point). Severity uses the Phase 3 thresholds. This is a
  deviation score, **not** a failure probability.

#### 3. Structural equations

Per non-input variable `v` (noise-free expectation):

```
v[t] = c_v + a_v * v[t-1] + sum_p b_{v,p} * p[t - lag_{p->v}] + delta_v
```

`p, lag` = the discovered parents; `delta_v` = hidden offset (0 unless significant). Example fit (seed 1001, 6 of 9 shown;
"true" = (1 - ar) x generator coefficient, used only to check, never by the engine):

| Target | Parents (lag) | Fitted slopes | True slopes |
|---|---|---|---|
| motor_rpm | load (1) | 8.77 | 8.5 |
| coolant_temp_c | flow (1), ambient (1) | -0.22, 0.22 | -0.2, 0.2 |
| motor_temp_c | coolant_temp (2), rpm (1) | 0.71, 0.0061 | 0.56, 0.0048 |
| hydraulic_pressure_bar | rpm (1), load (2) | 0.046, 0.27 | 0.056, - |
| conveyor_speed_mps | pressure (1) | 0.0052 | 0.005 |
| production_output_upm | conveyor (1), pressure (3) | 7.98, 0.067 | 12.0, - |

Slopes are close, but autoregressive terms are attenuated by measurement noise (e.g. 0.49 fitted vs 0.7 true for
coolant flow) and weak or spurious extra edges exist (pressure <- load, output <- pressure). These are the sources of the
model error reported in section 8.

#### 4. Optimization formulation

```
minimise   J = w_cost * cost / cost_scale + w_disruption * disruption + w_risk * residual_risk
over       a set of at most K interventions  { do(actuator_i = value_i) }
subject to operating range of every actuator                      (illustrative, configurable)
           |move| <= max_change_fraction x range                  (default 60 %)
           no duplicate variable; at most K interventions         (default K = 2, hard cap 3)
           no incompatible pair (e.g. load up + coolant flow down)
           predicted settled values within illustrative limits    (a limit already exceeded without action is
                                                                    reported as pre-existing, not blamed on the option)
           every target's settled excess deviation <= z_target    (default 3.0) in >= 80 % of the bootstrap models
```

* **cost** = per intervention `fixed + unit_cost x |move| / range / 0.1` — *synthetic effort points*, labelled as such;
  `unit_cost` defaults to the catalogue `action_cost` (load 1, coolant 2, pressure 3) and can be overridden.
* **disruption** = mean production shortfall caused by the intervention vs the no-intervention forecast, as a fraction
  of nominal output.
* **residual risk** = `0.5 max_t r_t + 0.5 mean_t r_t`, `r_t = 1 - exp(-(z_t - z_target)+ / (z_sat - z_target))`: 0 when the
  target is met, strictly increasing otherwise (so a bad option can be told from a worse one).
* **Search** is deterministic: do-nothing; per actuator and direction a 41-point grid towards the bound (point model);
  the smallest feasible magnitude is then widened in 10 % steps until the bootstrap criterion holds; combinations on a
  coarse grid, the best few verified with the ensemble. The result is **not** the largest improvement: once the target is
  met, cost and disruption only grow with the move, so the smallest robust move has the lowest `J`.
* **Infeasible / partial.** If no option meets every target the optimizer finds the largest jointly reachable target set,
  returns the cheapest option for it (`status = partial`) and lists every unreachable target with `z_best`, the actuators
  that have a causal path to it, and a reason (e.g. *a persistent shift in its own mechanism is not removable by any
  allowed actuator*; *reachable alone but not together within K interventions*). With nothing reachable: `infeasible`.

#### 5. Scenario comparison

`POST /causal-runs/{id}/comparisons` returns, for **no intervention, scenario A, B, ... , combined, optimized**: predicted
series (central + band, per variable), anomaly-score change per target (now -> end, severity now -> end), downstream impact
with the causal edges used, cost, disruption, residual risk, objective, safety, confidence. Invalid options are listed in
`skipped` with the reason (impossible combinations are prevented, not simulated). `best` = lowest-objective option that
meets the targets safely and robustly, or `null`.

#### 6. API (`/api/v1`, errors use the shared envelope `error / message / detail / issues`)

| Method | Path | Purpose |
|---|---|---|
| POST | `/causal-runs/{run_id}/scenarios` | create + validate a scenario (400 with `issues` codes if invalid) |
| GET | `/causal-runs/{run_id}/scenarios`, `/scenarios/{scenario_id}` | list / read scenarios |
| POST | `/scenarios/{scenario_id}/simulations` | what-if (`ensemble`, `horizon_steps`) -> baseline + outcome + explanation |
| POST | `/causal-runs/{run_id}/comparisons` | compare A/B (inline or saved), combined, optimized |
| POST | `/causal-runs/{run_id}/optimizations` | find the smallest effective safe option, or explain why none exists |
| GET | `/causal-runs/{run_id}/simulations` | history (`kind=whatif\|comparison\|optimization`, `limit`, `offset`) |
| GET | `/simulations/{simulation_id}` | stored result |
| GET | `/simulations/{simulation_id}/explanation` | explanation sections |

Issue codes: `empty`, `unknown_variable`, `not_intervenable`, `not_actuatable`, `outside_operating_range`,
`change_too_large`, `duplicate_variable`, `too_many_interventions`, `incompatible_combination`, `conflicting_values`.
Persistence: tables `intervention_scenarios`, `simulation_records`; payloads in `datasets/interventions/{scn_*,sim_*}.json`;
both are removed when the dataset is deleted.

#### 7. Explainability

`explain.py` fills fixed templates with numbers taken from the simulation outputs: what was selected, the objective
split, the smallest-effective-move argument (point-model minimum, largest failing move, robustness margin), the
rejected alternatives with reason codes, the causal edges used, expected change per target (with band and severity),
constraints, uncertainty, the limitations list and a disclaimer. If an option only *compensates* for a persistent
hidden shift instead of removing it, the text says so. If a target is a leaf variable with a persistent shift (nothing
downstream to corroborate it), a **sensor-fault warning** is attached and confidence is lowered one level.

#### 8. Evaluation (true equations used only for scoring)

**Oracle.** `evaluation.Oracle` re-simulates the *true* equations (noise-free) from the true physical state at the anchor, with
the true fault severities frozen at their anchor level and the same plant inputs as the engine. It is read only after the
engine has answered (enforced by a source-scan test). **Model performance** (engine vs oracle under identical assumptions)
is reported separately from **simulator assumptions** (oracle vs what actually happened next: load changes, fault growth, noise).
Incidents are the failure incidents Phase 4 finds (anchor at 75 % of the incident). Commands are in section 11; full per-incident
tables: `evaluation/intervention_tuned_summary.md`, `evaluation/intervention_fresh_summary.md` (+ `*_results.json`).

Seeds: **tuned** = 1001 (Phase 5 was developed looking at it; 5 incidents); **fresh** = 2002, 3003, 7007, 8008, 9009 (25 incidents; no Phase 5
setting was tuned on them, but Phase 4 discovery was developed on 2002/7007 and 8008/9009 were its held-out seeds).

| Metric | Tuned (1 seed) | Fresh (5 seeds) |
|---|---|---|
| Incidents: optimal / partial / infeasible | 3 / 2 / 0 | 12 / 10 / 3 |
| Real physical deviation / measurement-only artefact (oracle) | 4 / 1 | 20 / 5 |
| **Optimization feasibility** (status optimal), real problems | 50% | 50% |
| Oracle-feasible (some candidate truly meets every target), real problems | 50% | 50% |
| **Target achievement** of recommendations with status optimal (oracle) | 100% | 100% |
| False assurance, status optimal | 0% | 0% |
| **Target achievement of status partial** (reachable targets, oracle) | 100% | 40% |
| Partial: mean reduction of the worst true deviation | 94% | 79% |
| Measurement artefacts: unnecessary action / no action | 1 / 0 | 2 / 3 |
| **Cost vs restore-all-to-nominal** (ratio; both meet target) | 0.40 | 0.42 |
| Cost vs best-improvement-ignoring-cost (ratio) | 0.48 | 0.53 |
| Restore-all-to-nominal meets the target (oracle) | 50% | 35% |
| **Intervention effect error**, mean abs, % of nominal | 3.02 | 1.68 |
| Intervention effect error, median abs, residual-sigma units | 0.06 | 0.08 |
| Effect sign accuracy | 90% | 91% |
| **Prediction error**: engine vs oracle baseline, % of nominal (model error) | 2.65 | 1.85 |
| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | 3.40 | 3.65 |
| Baseline forecast MAE vs actual data, 30 steps: engine / persistence | 3.08 / 3.06 | 3.20 / 3.31 |
| **Stability**: same selected variables across 3 ensemble seeds / cost range | 100% / 0.2 % | 100% / 0.4 % |

Reading the numbers honestly:

* **Cooling and pressure incidents work** in every case: the recommended move meets the target in the oracle, at about 40 % of the
  cost of restoring everything to nominal (which itself reaches the target in only ~35% of real problems), and the optimizer is
  stable across ensemble seeds. The pressure-loss incident is usually handled by a *cheap load increase* (it lifts pressure
  through rpm) rather than by restoring the faulty actuator - a valid mitigation in the model that the oracle confirms, but it
  treats the symptom, not the fault (stated in the explanation).
> **Update (Phase 7):** the 40 % / 79 % figures in the next bullet describe the Phase 5 fixed-offset engine. With the adaptive offset, reachable targets were met in 95 % of partial cases on fresh seeds (39/41; fixed 33/42) and the worst true deviation fell by 91 % (fixed 87 %). The explanation given in that bullet (slope bias) turned out to be wrong: the cause was the 20-step window used to estimate the persistent offset. See `docs/optimization_engine.md`.

* **Bearing-wear / multi-fault incidents are not fully fixable** by the three actuators (vibration has no actuator path): the engine
  says so (`partial`) and lists what is unreachable. The partial option reduces the worst true deviation by ~79% on average, but reaches the
  threshold on the reachable targets in only 40% of fresh cases (the engine predicted success): the size of an *offsetting* move
  (derating load to cancel a persistent shift) depends on slope estimates that are biased by measurement noise, and the
  bootstrap band does not cover bias. Such options are therefore capped at confidence `low` and carry a warning.
* **Sensor malfunction** (measurement-only) cannot be told from a physical shift on a leaf variable: in 5 fresh incidents
  the physical state was already normal; the engine recommended an unnecessary action in 2 and took no action in 3. A sensor-fault warning and lower
  confidence are attached.
* **Forecast.** The no-intervention forecast is about as accurate as persistence over the real future (assumption gap
  dominates); the value of the engine is in the *effects of interventions*, which are estimated to ~1.68 % of nominal with the right sign 91% of the time.
* Limits of this evidence: synthetic data, 25 + 5 incidents, one oracle, a fixed anchor rule, and the assumption that faults stay at
  their anchor severity.

##### Scenario comparison example (live API run, seed 11, incident_1 = cooling degradation)

| Option | Interventions | Target met (P) | Worst deviation now -> end | Cost | Disruption | Residual risk | Confidence |
|---|---|---|---|---|---|---|---|
| no_intervention | - | no (0.00) | 9.2 -> 9.2 | 0 | 0.0% | 0.50 | low |
| A restore cooling | coolant_flow_lpm 24.5882->40 | yes (1.00) | 9.2 -> 0.6 | 6.137 | 0.0% | 0.00 | medium |
| B derate load | load_setpoint_pct 85.4805->75.4805 | no (0.00) | 9.2 -> 9.2 | 2.25 | 13.4% | 0.50 | low |
| combined | coolant_flow_lpm 24.5882->40, load_setpoint_pct 85.4805->75.4805 | yes (1.00) | 9.2 -> 0.6 | 8.387 | 13.4% | 0.00 | medium |
| optimized | coolant_flow_lpm 24.5882->36.2882 | yes (1.00) | 9.2 -> 2.7 | 4.9 | 0.0% | 0.00 | medium |

`best` = optimized. The combined option adds a load cut that costs 13 % production for no extra benefit; scenario B alone does
not address the cooling fault (it lowers load, but the deviation is relative to the operating conditions at the anchor).


#### 9. Limitations

* Linear, lagged, estimated from observational data with the Phase 4 structure; valid near conditions seen in training.
* Measurement noise attenuates autoregressive terms; weak/spurious edges survive discovery (see section 3).
* Hidden offsets are estimated from ~20 recent rows and assumed constant over the horizon; they may grow or heal.
* Plant inputs are held constant; load changes or fault growth after "now" are not forecast (see the assumption gap).
* A physical fault and a **sensor fault** on a leaf variable look the same (observed once: bearing-style recommendation
  for a sensor malfunction). The engine warns but cannot tell them apart.
* Do-interventions on a faulty actuator are read as *restoring* that variable (repair / bypass); whether that is physically
  possible is outside the model.
* Residual risk and severity are deviation scores, not failure probabilities. Bands cover parameter uncertainty only
  (no structural or confounding error). Ensemble size and seed affect the bands slightly.
* Costs, operating ranges, safety limits and incompatibility rules are illustrative placeholders; none is plant data.
* Synthetic data only: no claim is made for real plants. The hidden-confounder and weak-edge limits of Phase 4 carry over.

#### 10. Dependencies and environment

No new dependencies (numpy, pandas, pydantic, SQLAlchemy, FastAPI, already required). Pure Python / numpy, so it works
on Python 3.14 and Windows wherever those wheels do. Nothing was run on Windows by the author: the Code Integrity block on
the pandas `.pyd` in the user's environment is untouched and no security policy is changed.

#### 11. How to run

```powershell
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload            # then see /docs
.venv\Scripts\python.exe -m app.intervention.run --seeds 1001 --out-dir ..\evaluation --name intervention_tuned --stability
.venv\Scripts\python.exe -m app.intervention.run --seeds 2002 3003 7007 8008 9009 --out-dir ..\evaluation --name intervention_fresh --stability
.venv\Scripts\python.exe -m pytest tests\intervention
```

Typical flow: generate dataset -> `POST /datasets/{id}/causal-runs` -> `POST /causal-runs/{run}/optimizations` (or create
scenarios, simulate, compare) -> read `/simulations/{id}/explanation`.



# Part 4 - Phases 6-9: confidence, optimization, quality, API




## Confidence engine

### Confidence and reliability engine (Phase 6)

Code: `backend/app/reliability/` (`sensors.py`, `confidence.py`, `recommendation.py`). Endpoints: `GET /causal-runs/{id}/reliability`, `POST /causal-runs/{id}/reliability/recommendation`, `GET /causal-runs/{id}/sensor-diagnostics`.

#### What it is - and is not
An **evidence index**, not a probability. Each signal is a measured quantity mapped to 0-1 by a documented piecewise-linear ramp (`ramp(x, poor, good)`). A component's score is the geometric mean of its signals (one terrible signal pulls the score down), hard caps can only lower the level, and the **overall level is the weakest component**. Levels: `high` >= 0.75, `medium` >= 0.5, `low`, and `insufficient` when the evidence needed does not exist (for example, no discovered edge connects the incident's variables - 35 of the 108 incidents in the evaluation - or fewer than 500 healthy baseline rows). Causal statements are always labelled hypotheses.

#### Components (assessed separately, never averaged away)
| Component | Signals (examples) | Typical caps |
|---|---|---|
| `data_quality` | share of affected rows on the incident's variables, frozen/gap/spike flags, propagation verdicts | sensor-fault suspicion -> low |
| `anomaly_detection` | alarm persistence, excess over threshold, held-out calibration exceedance ratio | - |
| `causal_structure` | edge bootstrap confidence, lag confidence, `supported` share, baseline rows | no edge among the incident variables, or < 500 baseline rows -> insufficient; an unstable edge -> medium |
| `root_cause` | score margin to the runner-up, persistence, sensor-fault verdict | near-tie between hypotheses -> low/medium |
| `intervention_prediction` | decision certainty (bootstrap share meeting the target), extrapolation vs the no-action forecast, in-sample backtest skill vs persistence, share of tentative edges, direction consistency | model worse than persistence -> low; tentative edges -> medium; measurement-suspect target -> low |
| `optimization` | optimizer status, robust probability, (optional) selection stability across ensemble seeds | partial -> medium; compensating or measurement-suspect option -> low; infeasible -> low |

#### What the evaluation showed (`evaluation/comparison_report.md`, seeds 75757-78787, oracle-verified)
* **Run-level confidence separates root-cause correctness only weakly**: top-1 correct in 31/31 `high`, 8/12 `medium`, 28/29 `low`, 25/28 `insufficient`. Not monotonic; do not read it as calibrated.
* **Recommendation-level confidence is conservative and not discriminating**: of 108 incidents, 1 was `high`, 0 `medium`, 72 `low`, 35 `insufficient`. Of the 68 `low` recommendations that were actually made (the other 4 `low` were `infeasible` incidents), 66 met their targets in the oracle. The level therefore under-states how often recommendations work on this simulator. It produced **no false assurance** (the single `high` met its target), but a level that is almost always `low` carries little information.
* Why: the remaining `low` is driven by the "compensating option" cap, which fires whenever an option offsets a persistent shift through other variables - nearly always in a fault state - and by the partial-status score. That cap's wording dates from the fixed-offset engine (Phase 5), whose over-optimism was fixed in Phase 7 (`optimization_engine.md`). It was **not** re-tuned after the final evaluation.
* History (`evaluation/phase9/round1_confidence_finding.md`): round 1 showed *no* `high`/`medium` at all; the margin and runner-up signals were removed from the score because the optimizer returns the smallest effective option, so both are near zero by construction. Round 2 on new seeds is what is reported above.

#### Known limits
* Levels are evidence indices; no probability calibration was achieved. The backtest is in-sample and labelled as such.
* Hidden confounders and model misspecification are not covered. Thresholds are conventions.
* Suggested next step (not done): replace the stale cap by a check against the measured offset reliability, then re-evaluate on fresh seeds.



## Data quality and sensor faults

### Data quality and sensor-fault layer (Phase 6)

Code: `backend/app/reliability/sensors.py`; endpoint `GET /causal-runs/{id}/sensor-diagnostics`. Ingestion (`docs/data_pipeline.md`) cleans first (short gaps interpolated, spikes replaced); this layer looks at what remains.

#### What it checks
| Check | Rule | Notes |
|---|---|---|
| Frozen / filled | >= 8 identical consecutive readings on a variable that normally changes every step | variables that repeat exactly > 20 % of the time in the reference slice are skipped; forward-filled gaps look the same |
| Gap | >= 8 consecutive NaNs still present after cleaning (new in Phase 9) | shorter gaps are interpolated by ingestion and cannot be seen here |
| Spike | step > 10 robust sigma that returns next step | **ingestion already replaces most spikes**, so the cleaned data rarely shows one; the count ingestion corrected is reported per variable (`spikes_corrected`) with a warning |
| Level shift / drift | rolling mean (30 rows) of the context-residual z > 3 for >= 40 rows; onset <= 20 steps = shift, else drift | needs the operating-context model |
| Missing share | raw missing fraction > 2 % | from ingestion metadata |
| Propagation check | do the discovered children of the shifted variable move as the edges predict? | verdicts below |

Plant inputs (`load_setpoint_pct`, `ambient_temp_c`) are not treated as sensors.

#### Propagation verdicts - and what they cannot tell you
* `corroborated_physical`: all downstream variables moved as predicted. Supports a physical change; **not proof**.
* `inconsistent_with_physical`: none moved. A sensor fault is suspected **or the edges are wrong**.
* `weakly_corroborated`: mixed.
* `ambiguous_leaf`: no reliable downstream variable. **A biased or drifting sensor cannot be told apart from a real change with this data**; an independent measurement is required. The API says so in the explanation text.

Not distinguishable (explicit): a calibration bias or drift in a leaf sensor vs a real change; faults present during the reference period; the same fault on several sensors at once; slow drift shared by all sensors; frozen vs forward-filled gaps.

#### Measured (`evaluation/robustness_report.md`, condition `sensor_faults`, 4 new seeds, 10 injected faults per run)
| Injected | n | Corrected by ingestion | Flagged by diagnostics | Right kind | Anomaly engine alarmed | 3-sigma threshold alarmed |
|---|---|---|---|---|---|---|
| frozen | 8 | - | 8/8 | 8/8 | 1/8 | 7/8 |
| spike | 7 | 7/7 | 0/7 | 0/7 | 0/7 | 6/7 |
| drift | 7 | - | 5/7 | 5/7 | 6/7 | 7/7 |
| bias | 8 | - | 7/8 | 5/8 | 5/8 | 8/8 |
| disconnect | 7 | - | 7/7 | 7/7 | 0/7 | 7/7 |

Spurious flags in healthy rows: 4 over 27,680 rows. Take-aways: freezing and disconnection are caught by diagnostics but **missed by the anomaly engine** (by design it monitors values, not repetition); drift/bias are alarmed by the anomaly engine and propagation verdicts were mostly `ambiguous_leaf` or `inconsistent_with_physical`, with one `corroborated_physical` on an injected bias - a wrong "physical" call is possible. Sensor-fault injections lowered anomaly precision (FPR 3.8 % vs 0.3 % base) and produced 10 false incidents over 4 runs.



## Optimization engine

### Optimization engine (Phase 5, improved in Phase 7)

Full design of the structural model, do-operator, ensemble and optimizer: `docs/intervention_engine.md`. This page covers what changed in Phase 7 and what was measured.

#### Phase 7 diagnosis (before changing anything)
Phase 5 reported that partial recommendations met their reachable targets in only ~40 % of oracle-checked cases. Inspecting the failing incidents (seeds 7007 and 8008) showed the cause was **not slope bias** (the first theory) but the *anchor offset*: the persistent shift of a variable is estimated from the last 20 one-step residuals, whose statistical power scales with (1 - a) * sqrt(n) for an AR coefficient `a`. For slow variables (a ~ 0.98) a 20-step window misses a persistent shift (t = 1.57 at 20 steps, 4.5 at 200 for motor temperature in the example), so the model "saw" a smaller problem than existed.

#### Change
`SimulationConfig.offset_mode = "adaptive"` (default): candidate windows 20, 40, 80, 120, 200; the shortest window whose offset has t >= 3.3 wins; the offset's standard error (autocorrelation-adjusted effective sample size) is drawn per ensemble member, so the bootstrap bands now include offset uncertainty. `"fixed"` reproduces Phase 5 exactly (kept, selectable via `--offset-mode fixed` and in the API config). The grid search is unchanged; adaptive grid refinement was considered and **not** implemented (risk to the partial/infeasible logic); multi-step (staged) planning is **not implemented**.

#### Evidence (oracle-verified, held-out seeds)
| | Phase 5 fixed | Phase 7 adaptive |
|---|---|---|
| Phase 7 held-out (5 seeds), partial: reachable targets met | 60 % | 90 % |
| Phase 9 round 2 (4 new seeds x 5 conditions, 108 incidents): partial met | 33/42 (78 %) | 39/41 (95 %) |
| Phase 9 round 2: false assurance (optimal) | 1/50 | 0/49 |
| Phase 9 round 2: worst-deviation reduction, partial | 87 % | 91 % |
| Phase 9 round 2: 30-step forecast MAE, % nominal (persistence 3.61) | 3.61 | 3.45 |

Weak spots, not fixed: of 3 `infeasible` claims on real problems, 2 were confirmed by the oracle (1 wrong; fixed mode: 1 of 2); one `partial` recommendation (noise condition) let the true motor temperature leave the illustrative limit in both modes; the optimizer only plans one-step set-point moves.

#### Speed (Phase 8, bit-identical results; `evaluation/performance_report.md`)
Full search 10.7-11.2 s -> 2.2 s per incident on 6,000 rows (identical SHA-256 of the serialized result on 3 incidents). Round 2 measured 2.4 s mean / 2.7 s P95 per incident on 10,000 rows (2 vCPU sandbox, first call, uncached); repeats are served from a per-engine memo in ~6 ms. Determinism is preserved: same seed, same output.



## API reference

### API reference (`/api/v1`)

Interactive docs: `http://127.0.0.1:8000/docs` (FastAPI/OpenAPI, generated from the code - the authoritative list). Errors share one shape: `{ "error", "message", "detail", "issues" }` with 400 / 404 / 413 / 422. All data is synthetic unless you upload your own.

#### Pipeline order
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

#### New in Phase 6-9
##### `GET /causal-runs/{run}/sensor-diagnostics`
Returns `variables[]` (missing fraction, frozen steps, spikes seen, `spikes_corrected` by ingestion, reliability), `flags[]` (`frozen_or_filled | spike | level_shift | drift | missing`, window, magnitude, evidence), `propagation[]` (verdict per shift), `warnings[]`, `limitations[]`. See `docs/data_quality.md` for what cannot be distinguished.

##### `GET /causal-runs/{run}/reliability`
`{ incident_id, overall, limiting_component, components{data_quality, anomaly_detection, causal_structure, root_cause}, warnings[], causal_statement, method_note }`. Each component: `level`, `score`, `signals[{name, value, score, basis}]`, `caps[]`, `warnings[]`, `insufficient_evidence`. Unknown incident -> 400, unknown run -> 404. Levels are evidence indices, not probabilities (`docs/confidence_engine.md`).

##### `POST /causal-runs/{run}/reliability/recommendation`
Body: `{ incident_id?, config?, scenario?, stability_seeds? (<= 5), reliability? }`. Without `scenario` it assesses the optimizer's recommendation. Returns `overall`, `limiting_component`, the run reliability, `intervention_prediction`, `optimization`, an in-sample `backtest`, `warnings[]`.

##### `GET /causal-runs/{run}/dashboard`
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

#### Integration boundary for a frontend
There is **no frontend in this repository** and none was added (no new stack). A dashboard needs only HTTP+JSON: call the endpoints above; send a run id and optional incident id; never recompute statistics client-side. CORS origins are configured in `backend/.env` (`CORS_ORIGINS`). Nothing here was tested against a browser client.



# Part 5 - Evaluation reports




## Benchmark report

### Benchmark report (base condition)

**Scope.** Synthetic data only; a plant simulator with known structural equations produced both the data and the ground truth. Results say how the methods behave on this simulator, not on a real plant. 
Seeds: 75757, 76767, 77777, 78787 (new seeds, not used for tuning or diagnosis in earlier phases). 4 of 4 runs completed. Rows per run: 10000. Per-seed raw outputs: `evaluation/phase9/raw/`. Cells show mean [min - max] across runs unless stated.

#### 1. Anomaly detection

Precision, recall, F1 and false-positive rate are per row on monitored (post-training) data; detection delay is the mean number of steps from fault onset to the first alarm. The threshold row is a baseline (any variable beyond 3 sd of the training mean; not context-aware).

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| cusum | 1.00 [0.99 - 1.00] | 0.89 [0.83 - 0.96] | 0.94 [0.90 - 0.98] | 0.0011 [0.0000 - 0.0026] | 1.00 [1.00 - 1.00] | 28.3 [20.0 - 50.4] | 0.8 |
| ensemble | 0.99 [0.98 - 1.00] | 0.90 [0.83 - 0.97] | 0.94 [0.90 - 0.98] | 0.0026 [0.0000 - 0.0078] | 1.00 [1.00 - 1.00] | 26.1 [13.8 - 45.2] | 2.8 |
| mahalanobis | 0.99 [0.97 - 1.00] | 0.90 [0.82 - 0.99] | 0.94 [0.90 - 0.98] | 0.0042 [0.0000 - 0.0134] | 1.00 [1.00 - 1.00] | 28.9 [6.2 - 41.6] | 1.5 |
| robust_z | 0.99 [0.98 - 1.00] | 0.90 [0.83 - 0.98] | 0.94 [0.90 - 0.98] | 0.0040 [0.0000 - 0.0079] | 1.00 [1.00 - 1.00] | 23.6 [13.6 - 40.0] | 3.5 |
| threshold_3sigma (baseline) | 0.37 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.54 [0.53 - 0.54] | 0.7419 [0.7279 - 0.7523] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.0] | 68.0 |

#### 2. Causal discovery

| Method | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction accuracy |
|---|---|---|---|---|---|---|
| pcmci_lite | 0.89 [0.83 - 1.00] | 0.91 [0.82 - 1.00] | 0.90 [0.86 - 0.95] | 0.89 [0.86 - 0.92] | 2.5 [2.0 - 3.0] | 1.00 [1.00 - 1.00] |
| pcmci_lite (supported only) | 0.89 [0.83 - 1.00] | 0.86 [0.73 - 1.00] | 0.87 [0.80 - 0.92] | 0.87 [0.80 - 0.92] | 2.8 [2.0 - 4.0] | 1.00 [1.00 - 1.00] |
| granger (pairwise baseline) | 0.31 [0.28 - 0.34] | 1.00 [1.00 - 1.00] | 0.47 [0.44 - 0.51] | 0.34 [0.33 - 0.37] | 30.0 [25.0 - 33.0] | 0.68 [0.61 - 0.73] |
| correlation >= 0.6 (baseline) | 0.32 [0.32 - 0.32] | 0.91 [0.91 - 0.91] | 0.48 [0.48 - 0.48] | 0.00 [0.00 - 0.00] | 32.0 [32.0 - 32.0] | - |

#### 3. Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 95% | 100% | 0.97 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 85% | - | 0.93 |
| Baseline: correlation hub | 35% | 95% | 0.62 |

Per scenario (a multi-fault episode has several true roots; top-1 counts a hit on any of them):

| Scenario | Episodes | Engine top-1 | Engine top-3 | Most-anomalous top-1 | Earliest-onset top-1 | Episodes with no incident |
|---|---|---|---|---|---|---|
| bearing_degradation | 4 | 4/4 | 4/4 | 4/4 | 4/4 | 0 |
| cooling_degradation | 4 | 3/4 | 4/4 | 3/4 | 3/4 | 0 |
| hydraulic_pressure_loss | 4 | 4/4 | 4/4 | 4/4 | 4/4 | 0 |
| multi_fault | 4 | 4/4 | 4/4 | 3/4 | 2/4 | 0 |
| sensor_malfunction | 4 | 4/4 | 4/4 | 4/4 | 4/4 | 0 |

#### 4. Intervention and optimization (oracle-verified)

Incidents: adaptive n=20, fixed n=20 (pooled over runs).

| Metric | Phase 7 (adaptive offset) | Phase 5 (fixed offset) |
|---|---|---|
| Status optimal / partial / infeasible | 9 / 9 / 2 | 9 / 9 / 2 |
| Target achievement, status optimal (oracle-verified) | 100% | 100% |
| Target achievement, status partial (reachable targets) | 89% | 78% |
| Partial: reduction of the worst true deviation | 89% | 86% |
| False assurance (engine says met, oracle says not) | 0% | 0% |
| Infeasible claims confirmed by the oracle | - | - |
| True safety-limit violation of the recommendation | 0/18 | 0/18 |
| Raw counts | optimal met 9/9; partial met 8/9; infeasible confirmed (real problems) 0/0; infeasible on incidents where the oracle says the targets were already met 2/2 | optimal met 9/9; partial met 7/9; infeasible confirmed (real problems) 0/0; infeasible on incidents where the oracle says the targets were already met 2/2 |
| Effect sign accuracy | 88% | 88% |
| Effect error, mean abs, % of nominal | 2.61 | 2.61 |
| Forecast MAE at 30 steps, % of nominal (engine) | 3.22 | 3.30 |
| Forecast MAE at 30 steps, % of nominal (persistence baseline) | 3.37 | 3.37 |
| Cost vs restore-all-to-nominal (ratio, both meet target) | 0.29 | 0.29 |
| Restore-all-to-nominal meets target (oracle, real problems) | 38% | 38% |
| Brier score of P(target met), status optimal only | 0.009 (n=9) | 0.007 (n=9) |
| Expected calibration error (5 bins), status optimal only | 0.056 | 0.048 |

#### 5. System

| Stage (per run of 10,000 rows) | Mean s | P95 s | Max s |
|---|---|---|---|
| anomaly | 0.16 | 0.17 | 0.17 |
| causal_discovery | 0.55 | 0.57 | 0.57 |
| data_prep | 0.24 | 0.24 | 0.24 |
| optimization_adaptive | 12.08 | 13.62 | 13.76 |
| optimization_fixed | 12.19 | 14.08 | 14.27 |
| root_cause | 0.03 | 0.04 | 0.04 |
| sensor_diagnostics | 0.03 | 0.03 | 0.03 |
| optimization, adaptive, per incident (full search, uncached) | 2.42 | 2.72 | 2.75 |

Optimization rows above are the sum over all failure incidents of a run (mean 5.0 incidents per run).

| Whole job | Mean s | P95 s | Max s |
|---|---|---|---|
| incl. both optimizer modes and oracle scoring | 32.2 | 36.6 | 37.1 |

Peak resident memory of a worker process: mean 125 MB, max 129 MB (a worker handles several jobs in turn, so this is a high-water mark, not a per-job figure).
Pipeline job failures (exceptions): 0 of 4.

##### API (separate benchmark run)

| Endpoint | First call s | n | Mean ms | P95 ms | Max ms | Failures |
|---|---|---|---|---|---|---|
| POST /datasets/generate | 0.87 | - | - | - | - | - |
| POST /datasets/{id}/anomaly-runs | 0.21 | - | - | - | - | - |
| POST /datasets/{id}/causal-runs | 1.11 | - | - | - | - | - |
| POST /causal-runs/{id}/optimizations (first call: engine build + search; repeats served from the engine cache) | 2.32 | 3 | 6.2 | 6.7 | 6.7 | - |
| POST /causal-runs/{id}/comparisons | - | 3 | 18.0 | 18.4 | 18.4 | - |
| POST /causal-runs/{id}/reliability/recommendation (first call, after the optimization above) | 0.06 | 3 | 31.1 | 31.4 | 31.4 | - |
| GET /causal-runs/{id}/reliability | - | 30 | 9.1 | 10.4 | 10.9 | - |
| GET /causal-runs/{id}/sensor-diagnostics | - | 30 | 4.4 | 5.2 | 5.5 | - |
| GET /causal-runs/{id}/dashboard (optimization memoised) | - | 30 | 41.6 | 52.3 | 58.8 | - |
| GET /causal-runs/{id}/graph | - | 30 | 5.3 | 6.1 | 8.8 | - |
| GET /causal-runs/{id}/root-causes | - | 30 | 4.7 | 5.7 | 6.0 | - |
| GET /causal-runs/{id}/simulations (DB query) | - | 30 | 4.4 | 5.1 | 6.8 | - |
| GET /datasets (DB query) | - | 30 | 3.4 | 3.9 | 4.0 | - |
| GET /health | - | 30 | 2.7 | 2.8 | 3.1 | - |
| API failure rate over 30 GETs | - | 30 | - | - | - | 0 |

API failures: 0 of 30 repeated GET calls returned HTTP >= 400. Every POST in the benchmark is asserted to return HTTP < 400 and the run would have aborted otherwise. A single-client, in-process test (FastAPI TestClient); it says nothing about concurrent load.



## Robustness report

### Robustness report

**Scope.** Synthetic data only; a plant simulator with known structural equations produced both the data and the ground truth. Results say how the methods behave on this simulator, not on a real plant. 
Seeds: 75757, 76767, 77777, 78787 (new seeds, not used for tuning or diagnosis in earlier phases). 20 of 20 runs completed. Rows per run: 10000. Per-seed raw outputs: `evaluation/phase9/raw/`. Cells show mean [min - max] across runs unless stated.

Each condition degrades the same family of runs differently; ground truth always comes from the generator, never from the degraded data.

- **base**: Default generator settings (0.4% missing, 0.1% spikes).
- **noise_high**: Extra Gaussian noise added to every non-input sensor, sd = the sensor's own robust one-step noise level (roughly doubles the short-term noise variance). Ground truth and true states untouched.
- **missing_10pct**: 10% of values missing at random plus longer gaps (3, 5, 10, 30 steps).
- **sensor_faults**: 10 injected sensor faults in normal periods (2 each: frozen, spike, drift, bias, disconnect) on non-input sensors.
- **ambient_shift**: Sudden persistent +6 C shift of the true ambient temperature half-way through the series (distribution shift).

#### Headline metrics by condition

| Condition | Runs | Anomaly F1 | Anomaly FPR | Detection delay (steps) | Edge F1 (skeleton) | SHD | Root cause top-1 | Partial/optimal target met (oracle) | Safety violations |
|---|---|---|---|---|---|---|---|---|---|
| base | 4 | 0.94 [0.90 - 0.98] | 0.0026 [0.0000 - 0.0078] | 26.1 [13.8 - 45.2] | 0.90 [0.86 - 0.95] | 2.5 [2.0 - 3.0] | 95% | 17/18 (94%) | 0/18 |
| noise_high | 4 | 0.94 [0.90 - 0.97] | 0.0026 [0.0000 - 0.0079] | 35.0 [21.2 - 47.0] | 0.77 [0.70 - 0.83] | 5.5 [4.0 - 7.0] | 90% | 15/15 (100%) | 1/15 |
| missing_10pct | 4 | 0.94 [0.90 - 0.98] | 0.0023 [0.0000 - 0.0076] | 26.8 [16.2 - 44.8] | 0.82 [0.73 - 0.87] | 4.5 [3.0 - 6.0] | 90% | 18/18 (100%) | 0/18 |
| sensor_faults | 4 | 0.90 [0.83 - 0.95] | 0.0377 [0.0217 - 0.0648] | 26.1 [13.8 - 45.2] | 0.88 [0.83 - 0.92] | 3.0 [2.0 - 5.0] | 100% | 20/21 (95%) | 0/21 |
| ambient_shift | 4 | 0.85 [0.80 - 0.89] | 0.0012 [0.0002 - 0.0022] | 29.1 [15.4 - 46.2] | 0.90 [0.76 - 1.00] | 2.2 [0.0 - 5.0] | 85% | 18/18 (100%) | 0/18 |

Failed runs (exceptions), if any:

- none

#### Condition: base

Default generator settings (0.4% missing, 0.1% spikes).

##### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 0.99 [0.98 - 1.00] | 0.90 [0.83 - 0.97] | 0.94 [0.90 - 0.98] | 0.0026 [0.0000 - 0.0078] | 1.00 [1.00 - 1.00] | 26.1 [13.8 - 45.2] | 2.8 |
| threshold_3sigma (baseline) | 0.37 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.54 [0.53 - 0.54] | 0.7419 [0.7279 - 0.7523] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.0] | 68.0 |

##### Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 95% | 100% | 0.97 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 85% | - | 0.93 |
| Baseline: correlation hub | 35% | 95% | 0.62 |


#### Condition: noise_high

Extra Gaussian noise added to every non-input sensor, sd = the sensor's own robust one-step noise level (roughly doubles the short-term noise variance). Ground truth and true states untouched.

##### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 0.99 [0.98 - 1.00] | 0.89 [0.82 - 0.96] | 0.94 [0.90 - 0.97] | 0.0026 [0.0000 - 0.0079] | 1.00 [1.00 - 1.00] | 35.0 [21.2 - 47.0] | 2.8 |
| threshold_3sigma (baseline) | 0.37 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.54 [0.53 - 0.54] | 0.7418 [0.7283 - 0.7512] | 1.00 [1.00 - 1.00] | 0.6 [0.0 - 1.4] | 83.8 |

##### Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 90% | 100% | 0.95 |
| Baseline: most anomalous sensor | 100% | - | 1.00 |
| Baseline: earliest onset | 80% | - | 0.90 |
| Baseline: correlation hub | 35% | 95% | 0.63 |


#### Condition: missing_10pct

10% of values missing at random plus longer gaps (3, 5, 10, 30 steps).

##### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 0.99 [0.98 - 1.00] | 0.90 [0.83 - 0.97] | 0.94 [0.90 - 0.98] | 0.0023 [0.0000 - 0.0076] | 1.00 [1.00 - 1.00] | 26.8 [16.2 - 44.8] | 3.0 |
| threshold_3sigma (baseline) | 0.37 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.54 [0.53 - 0.54] | 0.7424 [0.7290 - 0.7526] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.0] | 64.0 |

##### Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 90% | 100% | 0.94 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 90% | - | 0.95 |
| Baseline: correlation hub | 35% | 95% | 0.61 |


#### Condition: sensor_faults

10 injected sensor faults in normal periods (2 each: frozen, spike, drift, bias, disconnect) on non-input sensors.

##### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 0.91 [0.85 - 0.95] | 0.90 [0.83 - 0.97] | 0.90 [0.83 - 0.95] | 0.0377 [0.0217 - 0.0648] | 1.00 [1.00 - 1.00] | 26.1 [13.8 - 45.2] | 5.5 |
| threshold_3sigma (baseline) | 0.36 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.53 [0.53 - 0.54] | 0.7525 [0.7344 - 0.7617] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.0] | 71.5 |

##### Root-cause ranking

20 fault episodes pooled over 4 runs; 10 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 100% | 100% | 1.00 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 85% | - | 0.93 |
| Baseline: correlation hub | 30% | 95% | 0.60 |

##### Sensor-fault diagnostics

| Injected fault | Injected | Corrected by ingestion | Flagged by diagnostics | Right kind | Anomaly engine alarmed | Threshold baseline alarmed | Propagation verdicts on matches |
|---|---|---|---|---|---|---|---|
| frozen | 8 | - | 8/8 | 8/8 | 1/8 | 7/8 | - |
| spike | 7 | 7 | 0/7 | 0/7 | 0/7 | 6/7 | - |
| drift | 7 | - | 5/7 | 5/7 | 6/7 | 7/7 | ambiguous_leaf: 3, inconsistent_with_physical: 2 |
| bias | 8 | - | 7/8 | 5/8 | 5/8 | 8/8 | inconsistent_with_physical: 2, ambiguous_leaf: 2, corroborated_physical: 1 |
| disconnect | 7 | - | 7/7 | 7/7 | 0/7 | 7/7 | - |

Spurious flags (not near an injection, lying wholly in healthy rows): 4 over 27680 healthy rows (0.14 per 1000).

Read with `docs/data_quality.md`: only some faults are distinguishable from a physical change; the table shows how many the diagnostics caught here, not a guarantee.


#### Condition: ambient_shift

Sudden persistent +6 C shift of the true ambient temperature half-way through the series (distribution shift).

##### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 1.00 [0.99 - 1.00] | 0.75 [0.67 - 0.80] | 0.85 [0.80 - 0.89] | 0.0012 [0.0002 - 0.0022] | 1.00 [1.00 - 1.00] | 29.1 [15.4 - 46.2] | 1.8 |
| threshold_3sigma (baseline) | 0.33 [0.32 - 0.34] | 1.00 [1.00 - 1.00] | 0.49 [0.49 - 0.50] | 0.8752 [0.8492 - 0.9019] | 1.00 [1.00 - 1.00] | 0.0 [0.0 - 0.0] | 22.8 |

##### Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 85% | 100% | 0.93 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 85% | - | 0.93 |
| Baseline: correlation hub | 45% | 95% | 0.69 |



## Comparison report

### Comparison report: engine vs baselines

**Scope.** Synthetic data only; a plant simulator with known structural equations produced both the data and the ground truth. Results say how the methods behave on this simulator, not on a real plant. 
Seeds: 75757, 76767, 77777, 78787 (new seeds, not used for tuning or diagnosis in earlier phases). 20 of 20 runs completed. Rows per run: 10000. Per-seed raw outputs: `evaluation/phase9/raw/`. Cells show mean [min - max] across runs unless stated.

All conditions and seeds pooled (runs: base 4, noise_high 4, missing_10pct 4, sensor_faults 4, ambient_shift 4). The same table restricted to the base condition is in `benchmark_report.md`.

#### Anomaly detection vs simple threshold

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| cusum | 0.98 [0.81 - 1.00] | 0.86 [0.68 - 0.97] | 0.91 [0.81 - 0.98] | 0.0101 [0.0000 - 0.0832] | 1.00 [1.00 - 1.00] | 28.9 [19.2 - 51.4] | 1.1 |
| ensemble | 0.98 [0.85 - 1.00] | 0.87 [0.67 - 0.97] | 0.92 [0.80 - 0.98] | 0.0093 [0.0000 - 0.0648] | 1.00 [1.00 - 1.00] | 28.6 [13.8 - 47.0] | 3.1 |
| mahalanobis | 0.97 [0.84 - 1.00] | 0.87 [0.67 - 0.99] | 0.92 [0.80 - 0.98] | 0.0110 [0.0000 - 0.0651] | 1.00 [1.00 - 1.00] | 30.5 [6.2 - 47.0] | 1.9 |
| robust_z | 0.97 [0.84 - 1.00] | 0.87 [0.68 - 0.98] | 0.92 [0.81 - 0.98] | 0.0105 [0.0000 - 0.0687] | 1.00 [1.00 - 1.00] | 26.2 [13.6 - 45.8] | 4.0 |
| threshold_3sigma (baseline) | 0.36 [0.32 - 0.37] | 1.00 [1.00 - 1.00] | 0.53 [0.49 - 0.54] | 0.7708 [0.7279 - 0.9019] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.4] | 62.0 |

#### Causal graph vs correlation and Granger baselines

| Method | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction accuracy |
|---|---|---|---|---|---|---|
| pcmci_lite | 0.83 [0.67 - 1.00] | 0.88 [0.73 - 1.00] | 0.85 [0.70 - 1.00] | 0.85 [0.70 - 1.00] | 3.5 [0.0 - 7.0] | 1.00 [0.91 - 1.00] |
| pcmci_lite (supported only) | 0.87 [0.73 - 1.00] | 0.83 [0.64 - 1.00] | 0.85 [0.70 - 1.00] | 0.85 [0.70 - 1.00] | 3.3 [0.0 - 6.0] | 0.99 [0.90 - 1.00] |
| granger (pairwise baseline) | 0.32 [0.28 - 0.34] | 1.00 [1.00 - 1.00] | 0.49 [0.44 - 0.51] | 0.35 [0.32 - 0.39] | 28.6 [25.0 - 34.0] | 0.68 [0.61 - 0.73] |
| correlation >= 0.6 (baseline) | 0.33 [0.32 - 0.38] | 0.90 [0.82 - 0.91] | 0.48 [0.48 - 0.51] | 0.00 [0.00 - 0.00] | 31.7 [26.0 - 32.0] | - |

#### Root-cause ranking vs baselines

100 fault episodes pooled over 20 runs; 10 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 92% | 100% | 0.96 |
| Baseline: most anomalous sensor | 92% | - | 0.96 |
| Baseline: earliest onset | 85% | - | 0.93 |
| Baseline: correlation hub | 36% | 95% | 0.63 |

Per scenario:

| Scenario | Episodes | Engine top-1 | Engine top-3 | Most-anomalous top-1 | Earliest-onset top-1 | Episodes with no incident |
|---|---|---|---|---|---|---|
| bearing_degradation | 20 | 18/20 | 20/20 | 20/20 | 20/20 | 0 |
| cooling_degradation | 20 | 16/20 | 20/20 | 16/20 | 15/20 | 0 |
| hydraulic_pressure_loss | 20 | 20/20 | 20/20 | 20/20 | 20/20 | 0 |
| multi_fault | 20 | 19/20 | 20/20 | 16/20 | 11/20 | 0 |
| sensor_malfunction | 20 | 19/20 | 20/20 | 20/20 | 19/20 | 0 |

#### Optimizer: Phase 7 vs Phase 5 vs naive actions

Incidents: adaptive n=108, fixed n=108 (pooled over runs).

| Metric | Phase 7 (adaptive offset) | Phase 5 (fixed offset) |
|---|---|---|
| Status optimal / partial / infeasible | 49 / 41 / 18 | 50 / 42 / 16 |
| Target achievement, status optimal (oracle-verified) | 100% | 97% |
| Target achievement, status partial (reachable targets) | 95% | 78% |
| Partial: reduction of the worst true deviation | 91% | 87% |
| False assurance (engine says met, oracle says not) | 0% | 3% |
| Infeasible claims confirmed by the oracle | 67% | 50% |
| True safety-limit violation of the recommendation | 1/90 | 1/92 |
| Raw counts | optimal met 49/49; partial met 39/41; infeasible confirmed (real problems) 2/3; infeasible on incidents where the oracle says the targets were already met 15/18 | optimal met 49/50; partial met 33/42; infeasible confirmed (real problems) 1/2; infeasible on incidents where the oracle says the targets were already met 14/16 |
| Effect sign accuracy | 89% | 89% |
| Effect error, mean abs, % of nominal | 2.63 | 2.63 |
| Forecast MAE at 30 steps, % of nominal (engine) | 3.45 | 3.61 |
| Forecast MAE at 30 steps, % of nominal (persistence baseline) | 3.61 | 3.61 |
| Cost vs restore-all-to-nominal (ratio, both meet target) | 0.34 | 0.34 |
| Restore-all-to-nominal meets target (oracle, real problems) | 37% | 37% |
| Brier score of P(target met), status optimal only | 0.010 (n=49) | 0.027 (n=50) |
| Expected calibration error (5 bins), status optimal only | 0.063 | 0.028 |

#### Does the confidence level mean anything? (oracle-verified outcomes)

Level is the engine's evidence index (not a probability). A useful level should separate outcomes: high should succeed more often than low. Small cells are noisy; read the counts.

| Overall level | Incidents | Recommendation met target (oracle) | Recommendation made (not infeasible) | Root cause top-1 correct |
|---|---|---|---|---|
| high | 1 | 1/1 (100%) | 1/1 | 1/1 (100%) |
| medium | 0 | - | - | - |
| low | 72 | 66/68 (97%) | 68/72 | 66/71 (93%) |
| insufficient | 35 | 21/21 (100%) | 21/35 | 25/28 (89%) |

Run-level reliability (data quality + anomaly + causal + root cause) against root-cause correctness:

| Run level | Incidents | Root cause top-1 correct |
|---|---|---|
| high | 31 | 31/31 (100%) |
| medium | 12 | 8/12 (67%) |
| low | 29 | 28/29 (97%) |
| insufficient | 28 | 25/28 (89%) |



## Performance report

### Performance report

Measured by `python -m app.perf.benchmark --seed 42 --n-steps 10000` on the Linux sandbox (2 CPUs), synthetic data. Before the Phase 8 changes the same optimizer search on a 6,000-row dataset (seed 11) took 10.7-11.2 s per incident; after them 2.2 s with a bit-identical result (SHA-256 of the full serialised result equal; see tests/intervention/test_performance_equivalence.py). The before-numbers were measured earlier in this session on the same machine; the old code is not kept, so they cannot be re-run.

#### Environment

- Python 3.13.18 on Linux-6.18.44-fc-v1252-x86_64-with-glibc2.39, 2 CPU(s)
- numpy 2.5.5, pandas 3.1.2
- Dataset: synthetic, seed 42, 10000 rows; incident benchmarked: incident_1; optimizer status `optimal` after 783 simulations
- Process peak RSS at the end: 225 MB (Linux `ru_maxrss`; None on Windows)

#### Stage timings (single run, wall clock)

| Stage | Seconds (no tracing) | Peak Python allocation (MB, separate traced pass) | RSS after (MB) |
|---|---|---|---|
| data generation + processing (validate, clean, features) | 0.238 | 19.2 | 137.0 |
| anomaly detection: fit baseline | 0.02 | 4.2 | 138.0 |
| anomaly detection: detect (3 methods) | 0.141 | 9.5 | 138.0 |
| causal discovery (20 bootstrap resamples) | 0.533 | 11.9 | 147.0 |
| root-cause ranking | 0.03 | 1.5 | 147.0 |
| structural model fit + anchor (30-member bootstrap) | 0.038 | 0.5 | 147.0 |
| simulation: baseline (point + 30-member ensemble) | 0.011 | 0.7 | 147.0 |
| simulation: one what-if (point + ensemble) | 0.007 | 0.7 | 147.0 |
| optimization (full search) | 2.532 | 17.3 | 151.0 |
| sensor diagnostics | 0.026 | 3.8 | 151.0 |

Timings and memory come from two separate passes of the same code, because tracemalloc slows allocation-heavy stages several-fold.

#### API latency and throughput (in-process TestClient, no network)

| Endpoint | Cold (s) | n | Mean (ms) | P95 (ms) | Max (ms) | Throughput (req/s) |
|---|---|---|---|---|---|---|
| POST /datasets/generate | 0.93 |  |  |  |  |  |
| POST /datasets/{id}/anomaly-runs | 0.23 |  |  |  |  |  |
| POST /datasets/{id}/causal-runs | 1.11 |  |  |  |  |  |
| POST /causal-runs/{id}/optimizations (first call: engine build + search; repeats served from the engine cache) | 2.66 | 3 | 5.9 | 6.5 | 6.5 | 168.6 |
| POST /causal-runs/{id}/comparisons |  | 3 | 18.9 | 19.1 | 19.1 | 53.0 |
| POST /causal-runs/{id}/reliability/recommendation (first call, after the optimization above) | 0.06 | 3 | 31.9 | 33.4 | 33.4 | 31.3 |
| GET /causal-runs/{id}/reliability |  | 30 | 10.3 | 14.3 | 19.4 | 97.0 |
| GET /causal-runs/{id}/sensor-diagnostics |  | 30 | 4.0 | 4.2 | 4.5 | 252.2 |
| GET /causal-runs/{id}/graph |  | 30 | 4.5 | 5.1 | 5.3 | 220.0 |
| GET /causal-runs/{id}/root-causes |  | 30 | 4.5 | 5.0 | 5.0 | 222.0 |
| GET /causal-runs/{id}/simulations (DB query) |  | 30 | 4.6 | 5.5 | 7.0 | 217.2 |
| GET /datasets (DB query) |  | 30 | 3.9 | 5.3 | 5.6 | 253.3 |
| GET /health |  | 30 | 3.0 | 3.4 | 3.4 | 330.5 |
| API failure rate over 30 GETs | | 30 | | | | failures: 0 |



## Phase 7 optimizer comparison (held-out)

### Intervention engine evaluation (heldout_adaptive)

Seeds: [21212, 31313, 41414, 51515, 61616]. Synthetic data; the true equations are used only for scoring.

#### Summary

| Metric | Value |
|---|---|
| Incidents evaluated | 26 (optimal 13, partial 10, infeasible 3) |
| ...with a real physical deviation / measurement-only artefact (oracle) | 21 / 5 |
| Measurement artefacts: engine recommended an unnecessary action / took no action | 2 / 3 |
| Optimization feasibility rate, status optimal (all incidents) | 50% |
| ...real physical problems only | 52% |
| Oracle-feasible rate, real problems (a candidate truly meets every target) | 52% |
| **Target achievement, status optimal (oracle-verified)** | 91% |
| False-assurance rate, status optimal (engine says met, oracle says not) | 9% |
| **Target achievement, status partial (reachable targets, oracle-verified)** | 90% |
| Partial: mean reduction of the worst true deviation | 91% |
| Infeasible claims on real problems confirmed by the oracle | - |
| Baseline forecast MAE, 30 steps, % of nominal (engine) | 2.54 |
| Baseline forecast MAE, 30 steps, % of nominal (persistence) | 2.80 |
| Engine vs oracle baseline error, % of nominal (model error) | 1.52 |
| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | 3.03 |
| Intervention effect error, mean abs, % of nominal | 1.81 |
| Intervention effect error, median abs, residual-sigma units | 0.12 |
| Effect sign accuracy | 91% |
| Cost vs restore-all-to-nominal (ratio, both meet target) | 0.43 |
| Cost vs best-improvement-ignoring-cost (ratio) | 0.54 |
| Restore-all-to-nominal meets target (oracle, real problems) | 47% |
| Stability: same selected variables across ensemble seeds | - |
| Stability: cost range across ensemble seeds, % | - |

#### Per incident

| Incident | Root candidates | Status | Selected | Cost | Pred. met | P(met) | Oracle met | Oracle feasible | Real physical problem | Effect err (%nom) | Sign acc |
|---|---|---|---|---|---|---|---|---|---|---|---|
| seed21212/incident_2 | coolant_flow_lpm | optimal | coolant_flow_lpm | 7.6 | True | 1.00 | True | True | True | 3.37 | 90% |
| seed21212/incident_3 | hydraulic_pressure_bar, power_kw | optimal | hydraulic_pressure_bar | 13.2 | True | 1.00 | True | True | True | 3.35 | 90% |
| seed21212/incident_5 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 7.8 | False | 0.00 | True | False | True | 3.04 | 91% |
| seed21212/incident_6 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 13.7 | True | 1.00 | True | True | False | 2.44 | 91% |
| seed21212/incident_7 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 15.0 | False | 0.00 | True | False | True | 2.77 | 90% |
| seed31313/incident_2 | coolant_flow_lpm | optimal | coolant_flow_lpm | 2.8 | True | 1.00 | True | True | True | 1.33 | 91% |
| seed31313/incident_3 | coolant_flow_lpm | optimal | coolant_flow_lpm | 11.3 | True | 0.97 | True | True | True | 0.68 | 90% |
| seed31313/incident_5 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.4 | True | 1.00 | True | True | True | 0.96 | 90% |
| seed31313/incident_8 | motor_vibration_mm_s | partial | load_setpoint_pct, coolant_flow_lpm | 6.5 | False | 0.00 | True | False | True | 0.87 | 91% |
| seed31313/incident_9 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 0.92 | 91% |
| seed31313/incident_11 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.8 | False | 0.00 | True | False | True | 0.85 | 91% |
| seed41414/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 9.0 | True | 1.00 | True | True | True | 3.72 | 81% |
| seed41414/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.4 | True | 1.00 | True | True | True | 3.94 | 79% |
| seed41414/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, coolant_flow_lpm | 8.7 | False | 0.00 | True | False | True | 2.96 | 82% |
| seed41414/incident_4 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 2.91 | 82% |
| seed41414/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.8 | False | 0.00 | False | False | True | 3.39 | 81% |
| seed51515/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 8.5 | True | 1.00 | True | True | True | 0.09 | 100% |
| seed51515/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.2 | True | 0.87 | True | True | True | 0.13 | 100% |
| seed51515/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 7.7 | False | 0.00 | True | False | True | 0.08 | 100% |
| seed51515/incident_4 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 13.6 | True | 0.83 | True | True | False | 0.10 | 100% |
| seed51515/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 15.2 | False | 0.00 | True | False | True | 0.17 | 100% |
| seed61616/incident_1 | coolant_flow_lpm, coolant_temp_c | optimal | coolant_flow_lpm | 11.8 | True | 0.87 | True | True | True | 2.09 | 90% |
| seed61616/incident_2 | hydraulic_pressure_bar, load_setpoint_pct | optimal | load_setpoint_pct | 3.0 | True | 0.87 | False | True | True | 2.12 | 89% |
| seed61616/incident_4 | motor_vibration_mm_s, power_kw | partial | load_setpoint_pct, coolant_flow_lpm | 9.1 | False | 0.00 | True | False | True | 1.71 | 91% |
| seed61616/incident_5 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 1.71 | 91% |
| seed61616/incident_7 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 12.4 | False | 0.00 | True | False | True | 1.33 | 91% |



## Phase 9 round 1 confidence finding

### Round 1 finding: the recommendation confidence level did not separate outcomes

Round 1 ran the full Phase 9 evaluation (seeds 71717, 72727, 73737, 74747; 5 conditions; 20 runs) with the Phase 6 confidence engine as first built. Oracle-verified outcomes showed the **recommendation-level** confidence was uninformative:

- No incident out of 109 received `high` or `medium`; 77 were `low` and 32 `insufficient` (no recommendation possible).
- Cause: the optimization component scored the margin to the target and the gap to the runner-up. The optimizer returns the *smallest effective* option, so both are near zero by construction, which forced `low` even when the oracle confirmed the recommendation (31 of 37 `optimal` recommendations were `low`). `partial` was capped at `low`, although reachable targets were met in most cases.

Result table (round 1, original code):

| Overall level | Incidents | Recommendation met target (oracle) | Recommendation made (not infeasible) | Root cause top-1 correct |
|---|---|---|---|---|
| high | 0 | - | - | - |
| medium | 0 | - | - | - |
| low | 77 | 64/68 (94%) | 68/77 | 67/77 (87%) |
| insufficient | 32 | 8/8 (100%) | 8/32 | 21/23 (91%) |

Run-level reliability (data quality + anomaly + causal + root cause) against root-cause correctness:

| Run level | Incidents | Root cause top-1 correct |
|---|---|---|
| high | 28 | 26/28 (93%) |
| medium | 9 | 6/9 (67%) |
| low | 40 | 35/40 (88%) |
| insufficient | 23 | 21/23 (91%) |

#### Change made after seeing this

Removed `robust_margin` and `runner_up_objective_gap` from the optimization score and changed the `partial` cap from `low` to `medium` (the recommendation is incomplete by construction, not unreliable). The partial-case warning text no longer quotes the obsolete ~40 % figure.

Because these changes were made after looking at the round 1 seeds, round 1 cannot be used to judge the fixed engine. Round 2 (seeds 75757, 76767, 77777, 78787; no further changes after launch) is the evaluation reported in `benchmark_report.md`, `robustness_report.md` and `comparison_report.md`.



## Anomaly summary (held-out seeds)

### Summary over 5 seeds (1001, 2002, 3003, 4004, 5005)

Mean [min - max] per method. Defaults were tuned on seeds 3, 5, 7, 11, 42, 99, 123 and 2024; use other seeds for an unbiased estimate (see docs/anomaly_detection.md).

| Method | Precision | Recall | F1 | FPR | Mean latency (steps) |
|---|---|---|---|---|---|
| robust_z | 0.989 [0.967 - 1.000] | 0.919 [0.793 - 0.979] | 0.951 [0.885 - 0.981] | 0.0046 [0.0000 - 0.0143] | 20.0 [6.6 - 45.0] |
| cusum | 0.995 [0.979 - 1.000] | 0.916 [0.786 - 0.977] | 0.952 [0.880 - 0.986] | 0.0022 [0.0000 - 0.0090] | 20.8 [3.8 - 47.2] |
| mahalanobis | 0.997 [0.994 - 1.000] | 0.918 [0.790 - 0.976] | 0.955 [0.881 - 0.988] | 0.0012 [0.0002 - 0.0023] | 20.3 [8.8 - 45.8] |
| iforest | 0.978 [0.916 - 1.000] | 0.176 [0.049 - 0.345] | 0.286 [0.093 - 0.501] | 0.0031 [0.0000 - 0.0136] | 244.0 [70.4 - 407.5] |
| ensemble | 0.995 [0.981 - 1.000] | 0.921 [0.791 - 0.977] | 0.955 [0.883 - 0.987] | 0.0020 [0.0000 - 0.0083] | 18.9 [3.6 - 45.6] |



## Causal summary (fresh seeds)

### Causal summary over 5 seeds (8008, 9009, 1111, 12121, 13131)

Seeds never inspected during development: the least biased estimate available (still synthetic data from the same generator).

Mean [min - max].

| Graph method | Edges | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction acc | Lag acc | Lag +-1 |
|---|---|---|---|---|---|---|---|---|---|
| pcmci_lite | 11.8 [11.0 - 14.0] | 0.85 [0.79 - 0.92] | 0.91 [0.82 - 1.00] | 0.88 [0.82 - 0.96] | 0.88 [0.82 - 0.96] | 2.8 [1.0 - 4.0] | 1.00 [1.00 - 1.00] | 0.98 [0.89 - 1.00] | 1.00 [1.00 - 1.00] |
| pcmci_lite (supported only) | 11.0 [10.0 - 13.0] | 0.91 [0.85 - 1.00] | 0.91 [0.82 - 1.00] | 0.91 [0.86 - 1.00] | 0.91 [0.86 - 1.00] | 2.0 [0.0 - 3.0] | 1.00 [1.00 - 1.00] | 0.98 [0.89 - 1.00] | 1.00 [1.00 - 1.00] |
| granger (pairwise baseline) | 51.8 [47.0 - 55.0] | 0.33 [0.28 - 0.34] | 1.00 [1.00 - 1.00] | 0.49 [0.44 - 0.51] | 0.35 [0.33 - 0.38] | 28.2 [25.0 - 32.0] | 0.68 [0.61 - 0.73] | 0.84 [0.82 - 0.91] | 0.91 [0.91 - 0.91] |
| correlation >= 0.6 (baseline) | 31.0 [31.0 - 31.0] | 0.32 [0.32 - 0.32] | 0.91 [0.91 - 0.91] | 0.48 [0.48 - 0.48] | 0.00 [0.00 - 0.00] | 32.0 [32.0 - 32.0] | - | - | - |

| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |
|---|---|---|---|---|
| This engine | 1.00 [1.00 - 1.00] | 1.00 [1.00 - 1.00] | 1.00 [1.00 - 1.00] | 0.96 [0.88 - 1.00] |
| Most anomalous sensor | 0.96 [0.80 - 1.00] | - | 0.98 [0.90 - 1.00] | 0.56 [0.55 - 0.57] |
| Earliest onset | 0.88 [0.80 - 1.00] | - | 0.94 [0.90 - 1.00] | 0.56 [0.55 - 0.57] |

Fault-group recall@3: 1.00 [1.00 - 1.00]. False failure incidents per dataset: 0.0 [0.0 - 0.0].



## Intervention summary (fresh seeds)

### Intervention engine evaluation (intervention_fresh)

Seeds: [2002, 3003, 7007, 8008, 9009]. No Phase 5 setting was tuned on these seeds. Caveat: the Phase 4 graph discovery was developed while inspecting 2002 and 7007 (3003 was a smoke test); 8008 and 9009 were Phase 4 held-out seeds.

#### Summary

| Metric | Value |
|---|---|
| Incidents evaluated | 25 (optimal 12, partial 10, infeasible 3) |
| ...with a real physical deviation / measurement-only artefact (oracle) | 20 / 5 |
| Measurement artefacts: engine recommended an unnecessary action / took no action | 2 / 3 |
| Optimization feasibility rate, status optimal (all incidents) | 48% |
| ...real physical problems only | 50% |
| Oracle-feasible rate, real problems (a candidate truly meets every target) | 50% |
| **Target achievement, status optimal (oracle-verified)** | 100% |
| False-assurance rate, status optimal (engine says met, oracle says not) | 0% |
| **Target achievement, status partial (reachable targets, oracle-verified)** | 40% |
| Partial: mean reduction of the worst true deviation | 79% |
| Infeasible claims on real problems confirmed by the oracle | - |
| Baseline forecast MAE, 30 steps, % of nominal (engine) | 3.20 |
| Baseline forecast MAE, 30 steps, % of nominal (persistence) | 3.31 |
| Engine vs oracle baseline error, % of nominal (model error) | 1.85 |
| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | 3.65 |
| Intervention effect error, mean abs, % of nominal | 1.68 |
| Intervention effect error, median abs, residual-sigma units | 0.08 |
| Effect sign accuracy | 91% |
| Cost vs restore-all-to-nominal (ratio, both meet target) | 0.42 |
| Cost vs best-improvement-ignoring-cost (ratio) | 0.53 |
| Restore-all-to-nominal meets target (oracle, real problems) | 35% |
| Stability: same selected variables across ensemble seeds | 100% |
| Stability: cost range across ensemble seeds, % | 0.4 |

#### Per incident

| Incident | Root candidates | Status | Selected | Cost | Pred. met | P(met) | Oracle met | Oracle feasible | Real physical problem | Effect err (%nom) | Sign acc |
|---|---|---|---|---|---|---|---|---|---|---|---|
| seed2002/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 7.6 | True | 1.00 | True | True | True | 0.71 | 100% |
| seed2002/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.4 | True | 1.00 | True | True | True | 0.12 | 100% |
| seed2002/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 6.6 | False | 0.00 | True | False | True | 0.12 | 100% |
| seed2002/incident_4 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 13.0 | True | 0.80 | True | True | False | 0.13 | 100% |
| seed2002/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 13.1 | False | 0.00 | True | False | True | 0.12 | 100% |
| seed3003/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 8.5 | True | 1.00 | True | True | True | 4.23 | 90% |
| seed3003/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.2 | True | 1.00 | True | True | True | 3.45 | 89% |
| seed3003/incident_4 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 8.8 | False | 0.00 | True | False | True | 2.45 | 91% |
| seed3003/incident_6 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 13.8 | True | 1.00 | True | True | False | 2.39 | 92% |
| seed3003/incident_8 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 15.3 | False | 0.00 | True | False | True | 2.53 | 91% |
| seed7007/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 11.0 | True | 0.93 | True | True | True | 3.83 | 80% |
| seed7007/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.2 | True | 0.90 | True | True | True | 4.02 | 79% |
| seed7007/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 4.3 | False | 0.00 | False | False | True | 3.00 | 82% |
| seed7007/incident_4 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 3.06 | 82% |
| seed7007/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.7 | False | 0.00 | False | False | True | 3.49 | 83% |
| seed8008/incident_1 | coolant_flow_lpm, motor_temp_c | optimal | coolant_flow_lpm | 7.6 | True | 0.80 | True | True | True | 1.15 | 90% |
| seed8008/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.0 | True | 0.90 | True | True | True | 0.94 | 90% |
| seed8008/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 3.8 | False | 0.00 | False | False | True | 0.92 | 91% |
| seed8008/incident_5 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 0.76 | 91% |
| seed8008/incident_7 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.7 | False | 0.00 | False | False | True | 0.87 | 91% |
| seed9009/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 11.7 | True | 1.00 | True | True | True | 0.81 | 90% |
| seed9009/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.0 | True | 0.93 | True | True | True | 0.79 | 90% |
| seed9009/incident_3 | motor_vibration_mm_s, power_kw | partial | load_setpoint_pct, coolant_flow_lpm | 4.3 | False | 0.00 | False | False | True | 0.62 | 91% |
| seed9009/incident_4 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 0.68 | 91% |
| seed9009/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.8 | False | 0.00 | False | False | True | 0.72 | 91% |



# Part 6 - Source code (backend/app)

Every Python module of the application, in path order. Tests (399) are in `backend/tests/` in the zip and are not reproduced here.


## `backend/app/anomaly/config.py`

```python
"""Configuration for the anomaly detection engine. Every threshold is a parameter."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Method = Literal["robust_z", "cusum", "mahalanobis", "iforest"]
ALL_METHODS: tuple[str, ...] = ("robust_z", "cusum", "mahalanobis", "iforest")
DEFAULT_METHODS: tuple[str, ...] = ("robust_z", "cusum", "mahalanobis")  # numpy-only


class SeverityThresholds(BaseModel):
    """Severity from how far the evidence exceeds the alarm threshold.

    ratio = peak score / alarm threshold (1.0 = just alarming). Severity measures
    how unusual the behaviour is - it is NOT a probability of failure.
    """

    medium: float = Field(2.0, gt=1.0)
    high: float = Field(4.0, gt=1.0)
    critical: float = Field(8.0, gt=1.0)
    persistence_steps: int = Field(60, ge=1, description="Episodes at least this long are escalated one level.")

    @model_validator(mode="after")
    def _ordered(self) -> "SeverityThresholds":
        if not self.medium < self.high < self.critical:
            raise ValueError("Severity thresholds must satisfy medium < high < critical.")
        return self


class AnomalyConfig(BaseModel):
    # --- training (baseline) window -------------------------------------------------
    train_steps: int | None = Field(
        None, ge=50, description="Rows used to fit baselines (from the start). Default: max(100, 5% of rows).")
    methods: list[Method] = Field(default_factory=lambda: list(DEFAULT_METHODS), min_length=1)
    seed: int = Field(42, ge=0)

    # --- operating-context baseline -------------------------------------------------
    context_variables: list[str] = Field(
        default_factory=lambda: ["load_setpoint_pct", "ambient_temp_c"],
        description="Plant inputs that define the operating context (commanded load, weather). "
                    "Columns not present in the data are ignored. Never include sensors that can fail.")
    baseline_window: int = Field(60, ge=5, description="Rolling baseline length for the context variables themselves.")
    context_windows: list[int] = [1, 5, 20]
    ridge_alpha: float = Field(10.0, ge=0.0)
    calibration_fraction: float = Field(0.4, ge=0.0, lt=0.8, description="Share of the training window held out to measure "
                                        "out-of-sample residual spread (in-sample residuals are too optimistic).")
    context_margin: float = Field(0.0, ge=0.0, description="Allowed excursion beyond the training range of a context variable, "
                                  "as a fraction of that range ...")
    context_margin_std: float = Field(6.0, ge=0.0, description="... plus this many training standard deviations. The baseline "
                                      "is only trusted near the operating conditions it was fitted on; a planned shutdown "
                                      "(load -> 0) falls far outside, ordinary load changes inside.")
    context_settle_steps: int = Field(60, ge=0, description="Alarms stay suppressed this long after the context returns to the baseline range (baselines need to refill).")

    # --- robust z-score -------------------------------------------------------------
    point_z: float = Field(8.0, gt=0, description="A single reading this many robust sigmas away is an alarm.")
    sustained_z: float = Field(4.0, gt=0, description="Deviation level that must persist ...")
    sustained_steps: int = Field(3, ge=1, description="... for this many consecutive readings.")
    clear_ratio: float = Field(0.5, gt=0, le=1.0, description="Hysteresis: a sustained alarm ends only when |z| falls below "
                                                              "clear_ratio x sustained_z (stops marginal shifts fragmenting).")

    # --- CUSUM ----------------------------------------------------------------------
    cusum_k: float = Field(1.5, ge=0, description="Slack (reference value) in whitened sigmas; tuned for shifts >= ~3 sigma.")
    cusum_h: float = Field(20.0, gt=0, description="Decision threshold.")
    cusum_clip: float = Field(5.0, gt=0, description="Per-step z is clipped so one spike cannot trigger CUSUM alone.")
    cusum_cap_factor: float = Field(3.0, ge=1.0, description="Statistic is capped at cap*h so alarms end soon after recovery.")

    # --- multivariate ---------------------------------------------------------------
    multivariate_window: int = Field(5, ge=1)
    multivariate_factor: float = Field(2.0, gt=0, description="Threshold = factor x 99.9th training percentile of the score.")
    multivariate_steps: int = Field(3, ge=1)
    iforest_trees: int = Field(100, ge=10)
    iforest_factor: float = Field(1.1, gt=0, description="Isolation-forest scores are bounded, so the margin is small.")

    # --- events ---------------------------------------------------------------------
    merge_gap: int = Field(5, ge=0, description="Alarms separated by <= this many steps form one anomaly.")
    max_point_steps: int = Field(2, ge=1, description="Episodes this short are classified as spikes/drops.")
    onset_z: float = Field(2.0, gt=0, description="Onset is traced back while |z| stays above this.")
    max_onset_lookback: int = Field(120, ge=1)
    severity: SeverityThresholds = Field(default_factory=SeverityThresholds)

    @model_validator(mode="after")
    def _checks(self) -> "AnomalyConfig":
        if len(set(self.methods)) != len(self.methods):
            raise ValueError("Duplicate methods.")
        if any(w < 1 for w in self.context_windows):
            raise ValueError("context_windows must be >= 1.")
        if self.sustained_z > self.point_z:
            raise ValueError("sustained_z must not exceed point_z.")
        return self
```


## `backend/app/anomaly/context.py`

```python
"""Operating-context baseline.

Normal behaviour is not constant: motor speed, temperatures and power follow the
commanded load and the ambient temperature. A global z-score would flag every
load change. Instead each sensor gets an *expected value given the operating
context*, from a ridge regression on trailing means of the context variables
(roles 'controllable' and 'exogenous') fitted on the training window only.

This is not causal discovery: only the declared inputs of the plant (what the
operator sets and what the weather does) are used as context, never the other
sensors, so a fault in one sensor cannot be "explained away" by another.
Context variables themselves are compared with their training median.

Everything here is causal: the value at t uses observations at times <= t.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MAD_TO_SIGMA = 1.4826


def robust_scale(values: np.ndarray) -> tuple[float, float]:
    """Median and MAD-based sigma, ignoring NaN."""
    clean = values[np.isfinite(values)]
    if clean.size == 0:
        return 0.0, 1.0
    med = float(np.median(clean))
    mad = float(np.median(np.abs(clean - med))) * MAD_TO_SIGMA
    if mad <= 1e-12:  # constant column: fall back to std, then to a tiny scale
        mad = float(np.std(clean)) or 1e-6
    return med, max(mad, 1e-9)


@dataclass
class ContextModel:
    context_cols: list[str]
    windows: list[int]
    alpha: float = 1.0
    margin: float = 0.5
    margin_std: float = 3.0
    settle_steps: int = 15
    baseline_window: int = 60
    calibration_fraction: float = 0.4
    columns_: list[str] = field(default_factory=list)
    median_: dict[str, float] = field(default_factory=dict)
    scale_: dict[str, float] = field(default_factory=dict)       # residual sigma
    raw_scale_: dict[str, float] = field(default_factory=dict)   # sigma of raw values
    range_: dict[str, tuple[float, float]] = field(default_factory=dict)
    coef_: dict[str, np.ndarray] = field(default_factory=dict)
    design_mean_: np.ndarray | None = None
    design_std_: np.ndarray | None = None
    ctx_bounds_: dict[str, tuple[float, float]] = field(default_factory=dict)
    phi_: dict[str, float] = field(default_factory=dict)  # lag-1 autocorrelation of training residuals
    precision_: np.ndarray | None = None   # inverse covariance of the standardised context design (training)
    n_eff_: float = 1e9                    # effective number of independent training samples of the context

    # ------------------------------------------------------------------ helpers
    def _design(self, frame: pd.DataFrame) -> np.ndarray:
        cols = []
        for c in self.context_cols:
            for w in self.windows:
                cols.append(frame[c].rolling(w, min_periods=1).mean().to_numpy(dtype=float))
        return np.column_stack(cols) if cols else np.empty((len(frame), 0))

    # --------------------------------------------------------------------- fit
    def fit(self, frame: pd.DataFrame, train_steps: int) -> "ContextModel":
        """Fit on frame.iloc[:train_steps] only (the rest of `frame` is never inspected)."""
        train = frame.iloc[:train_steps]
        self.columns_ = list(train.columns)
        self.context_cols = [c for c in self.context_cols if c in train.columns]
        x = self._design(train)
        self.design_mean_ = np.nanmean(x, axis=0) if x.size else np.empty(0)
        std = np.nanstd(x, axis=0) if x.size else np.empty(0)
        self.design_std_ = np.where(std > 1e-12, std, 1.0)
        xs = (x - self.design_mean_) / self.design_std_ if x.size else x

        for c in self.columns_:
            y = train[c].to_numpy(dtype=float)
            med, _ = robust_scale(y)
            self.median_[c] = med
            self.raw_scale_[c] = robust_scale(y)[1]
            finite = y[np.isfinite(y)]
            self.range_[c] = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 0.0)
            if c in self.context_cols:  # inputs: judged against their own recent history
                self.coef_[c] = np.empty(0)
                prev = train[c].shift(1).rolling(self.baseline_window, min_periods=self.baseline_window).mean()
                self.scale_[c] = robust_scale((train[c] - prev).to_numpy(dtype=float))[1]
                continue
            if xs.shape[1] == 0:
                self.coef_[c] = np.empty(0)
                self.scale_[c] = self.raw_scale_[c]
                continue
            ok = np.isfinite(y) & np.isfinite(xs).all(axis=1)
            a_all = np.column_stack([np.ones(len(y)), xs])
            cut = int(len(y) * (1.0 - self.calibration_fraction))

            def solve(mask: np.ndarray) -> np.ndarray:
                a = a_all[mask]
                penalty = self.alpha * np.eye(a.shape[1])
                penalty[0, 0] = 0.0  # intercept is not penalised
                return np.linalg.solve(a.T @ a + penalty, a.T @ y[mask])

            beta = solve(ok)
            in_sample = robust_scale((y - a_all @ beta)[ok])[1]
            scale = in_sample
            fit_part = ok.copy()
            fit_part[cut:] = False
            calib = ok.copy()
            calib[:cut] = False
            if self.calibration_fraction > 0 and fit_part.sum() > 30 and calib.sum() > 30:
                held_out = robust_scale((y - a_all @ solve(fit_part))[calib])[1]  # honest, out-of-sample spread
                scale = max(in_sample, held_out)
            self.coef_[c] = beta
            self.scale_[c] = scale

        for c in self.context_cols:
            lo, hi = self.range_[c]
            pad = self.margin * (hi - lo) + self.margin_std * float(np.nanstd(train[c].to_numpy(dtype=float)))
            self.ctx_bounds_[c] = (lo - pad, hi + pad)

        if xs.shape[1]:
            cov = np.nan_to_num(xs.T @ xs / max(len(xs), 1)) + 0.1 * np.eye(xs.shape[1])
            self.precision_ = np.linalg.inv(cov)
            rho = 0.0
            for c in self.context_cols:
                v = train[c].to_numpy(dtype=float)
                ok = np.isfinite(v[1:]) & np.isfinite(v[:-1])
                if ok.sum() > 10:
                    rho = max(rho, float(np.nan_to_num(np.corrcoef(v[1:][ok], v[:-1][ok])[0, 1])))
            rho = float(np.clip(rho, 0.0, 0.995))
            self.n_eff_ = max(5.0, len(train) * (1.0 - rho) / (1.0 + rho))  # slow inputs = few independent samples

        _, z_train = self.residual_z(train)
        for c in z_train.columns:
            v = z_train[c].to_numpy(dtype=float)
            ok = np.isfinite(v[1:]) & np.isfinite(v[:-1])
            phi = float(np.corrcoef(v[1:][ok], v[:-1][ok])[0, 1]) if ok.sum() > 10 else 0.0
            self.phi_[c] = float(np.clip(np.nan_to_num(phi), 0.0, 0.98))
        return self

    def whiten(self, z: pd.DataFrame) -> pd.DataFrame:
        """AR(1) innovations of the residuals, rescaled to unit variance (causal: uses z[t-1]).

        Plant noise is serially correlated, which makes cumulative-sum statistics wander; CUSUM is run
        on these innovations instead. A level shift d in z becomes a persistent shift d*sqrt((1-phi)/(1+phi))."""
        out = {}
        for c in z.columns:
            phi = self.phi_.get(c, 0.0)
            out[c] = (z[c] - phi * z[c].shift(1)) / np.sqrt(1.0 - phi ** 2)
        return pd.DataFrame(out, index=z.index)

    # ----------------------------------------------------------------- predict
    def expected(self, frame: pd.DataFrame) -> pd.DataFrame:
        x = self._design(frame)
        xs = (x - self.design_mean_) / self.design_std_ if x.size else x
        out = {}
        for c in self.columns_:
            if c not in frame.columns:
                continue
            beta = self.coef_[c]
            if c in self.context_cols:
                out[c] = frame[c].shift(1).rolling(self.baseline_window, min_periods=self.baseline_window).mean()
            elif beta.size == 0:
                out[c] = np.full(len(frame), self.median_[c])
            else:
                out[c] = beta[0] + xs @ beta[1:]
        return pd.DataFrame(out, index=frame.index)

    def uncertainty_inflation(self, frame: pd.DataFrame) -> np.ndarray:
        """sqrt(1 + d^2 / n_eff): prediction-interval widening for contexts far from the training data.

        The context regression is fitted on slowly varying inputs, so it has few effectively independent
        samples; its error grows with the distance d (Mahalanobis, in standardised units) from the
        training conditions. Using it, a deviation must be larger to count when the context is unfamiliar."""
        if self.precision_ is None or not self.context_cols:
            return np.ones(len(frame))
        x = self._design(frame)
        xs = np.nan_to_num((x - self.design_mean_) / self.design_std_)
        d2 = np.einsum("ij,jk,ik->i", xs, self.precision_, xs) / xs.shape[1]
        return np.sqrt(1.0 + np.maximum(d2, 0.0) / self.n_eff_)

    def residual_z(self, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        exp = self.expected(frame)
        z = (frame[exp.columns] - exp) / pd.Series(self.scale_)[exp.columns]
        infl = self.uncertainty_inflation(frame)
        for c in exp.columns:
            if c not in self.context_cols:  # context inputs use their own rolling baseline
                z[c] = z[c] / infl
        return exp, z

    def out_of_context(self, frame: pd.DataFrame) -> pd.Series:
        """True where the operating context is outside what the baseline has seen
        (e.g. a planned shutdown) plus a settling period afterwards. Alarms are
        suppressed there because the baseline cannot be trusted."""
        out = np.zeros(len(frame), dtype=bool)
        for c, (lo, hi) in self.ctx_bounds_.items():
            v = frame[c].to_numpy(dtype=float)
            out |= (v < lo) | (v > hi)
        flag = pd.Series(out.astype(float), index=frame.index)
        if self.settle_steps > 0:
            flag = flag.rolling(self.settle_steps + 1, min_periods=1).max()
        return flag.astype(bool)
```


## `backend/app/anomaly/detectors.py`

```python
"""Detectors. Each consumes standardised residuals and returns alarms per row.

All detectors are causal (state or windows only look backwards) and are fitted on
the training window only. Univariate detectors return one column per sensor; the
multivariate detectors return a single 'multivariate' column.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig


@dataclass
class DetectorOutput:
    method: str
    alarms: pd.DataFrame      # bool, same index, one column per sensor (or 'multivariate')
    scores: pd.DataFrame      # float score used for severity/peak
    threshold: float
    direction: pd.DataFrame | None = None  # +1 / -1 / 0 per alarm, univariate only


def run_length(mask: np.ndarray) -> np.ndarray:
    """Number of consecutive True values ending at each position (causal)."""
    out = np.zeros(len(mask), dtype=int)
    count = 0
    for i, m in enumerate(mask):
        count = count + 1 if m else 0
        out[i] = count
    return out


# ------------------------------------------------------------------- robust z
def robust_z_detector(z: pd.DataFrame, guard: pd.Series, cfg: AnomalyConfig,
                      point_only: frozenset[str] = frozenset()) -> DetectorOutput:
    """Point rule (single extreme reading) + sustained rule (moderate deviation that persists).

    Detects spikes/drops, level shifts and persistent abnormal conditions, relative to the
    context-aware expected value (so it also finds *contextual* anomalies). Columns in `point_only`
    (plant inputs such as the commanded load) only use the point rule: a setpoint change is a normal
    operating event, a single wild reading is not."""
    alarms, scores, direction = {}, {}, {}
    g = guard.to_numpy()
    for c in z.columns:
        v = z[c].to_numpy(dtype=float)
        a = np.abs(v)
        valid = np.isfinite(a)
        a0 = np.where(valid, a, 0.0)
        sustained = np.zeros(len(a0), dtype=bool)
        if c not in point_only:
            run, on, clear = 0, False, cfg.sustained_z * cfg.clear_ratio
            for i in range(len(a0)):
                if not valid[i] or g[i]:           # no evidence / baseline invalid: alarm ends
                    run, on = 0, False
                    continue
                run = run + 1 if a0[i] >= cfg.sustained_z else 0
                on = a0[i] >= clear if on else run >= cfg.sustained_steps
                sustained[i] = on
        point = (a0 >= cfg.point_z) & valid & ~g
        alarms[c] = sustained | point
        scores[c] = np.where(valid, a, np.nan)
        direction[c] = np.sign(np.nan_to_num(v))
    idx = z.index
    return DetectorOutput("robust_z", pd.DataFrame(alarms, index=idx), pd.DataFrame(scores, index=idx),
                          cfg.sustained_z, pd.DataFrame(direction, index=idx))


# ---------------------------------------------------------------------- CUSUM
def cusum_detector(z: pd.DataFrame, guard: pd.Series, cfg: AnomalyConfig) -> DetectorOutput:
    # `z` must already be whitened (ContextModel.whiten)
    """Two-sided tabular CUSUM on clipped residuals: accumulates small persistent deviations,
    so it detects gradual drifts and small shifts that never reach the point threshold."""
    cap = cfg.cusum_cap_factor * cfg.cusum_h
    alarms, scores, direction = {}, {}, {}
    g = guard.to_numpy()
    for c in z.columns:
        v = np.clip(z[c].to_numpy(dtype=float), -cfg.cusum_clip, cfg.cusum_clip)
        n = len(v)
        hi = lo = 0.0
        s_hi = np.zeros(n)
        s_lo = np.zeros(n)
        for i in range(n):
            if g[i]:
                hi = lo = 0.0                      # baseline not valid: restart evidence
            elif np.isfinite(v[i]):                # missing reading: state is carried, not updated
                hi = min(max(0.0, hi + v[i] - cfg.cusum_k), cap)
                lo = min(max(0.0, lo - v[i] - cfg.cusum_k), cap)
            s_hi[i], s_lo[i] = hi, lo
        score = np.maximum(s_hi, s_lo)
        alarms[c] = score >= cfg.cusum_h
        scores[c] = score
        direction[c] = np.where(s_hi >= s_lo, 1.0, -1.0)
    idx = z.index
    return DetectorOutput("cusum", pd.DataFrame(alarms, index=idx), pd.DataFrame(scores, index=idx),
                          cfg.cusum_h, pd.DataFrame(direction, index=idx))


# ------------------------------------------------------------ multivariate base
def multivariate_features(z: pd.DataFrame, cfg: AnomalyConfig, clip: float = 20.0) -> pd.DataFrame:
    """Trailing-mean of clipped residuals across all sensors (causal)."""
    return z.clip(-clip, clip).rolling(cfg.multivariate_window, min_periods=1).mean()


@dataclass
class MahalanobisModel:
    mean_: np.ndarray
    precision_: np.ndarray
    threshold_: float

    @classmethod
    def fit(cls, u_train: pd.DataFrame, cfg: AnomalyConfig) -> "MahalanobisModel":
        x = u_train.dropna().to_numpy(dtype=float)
        mean = x.mean(axis=0)
        cov = np.cov(x, rowvar=False) + 1e-3 * np.eye(x.shape[1])  # ridge: stable inverse
        model = cls(mean, np.linalg.inv(cov), 0.0)
        d = model.distance(u_train)
        model.threshold_ = float(cfg.multivariate_factor * np.nanquantile(d, 0.999))
        return model

    def distance(self, u: pd.DataFrame) -> np.ndarray:
        x = u.to_numpy(dtype=float) - self.mean_
        d2 = np.einsum("ij,jk,ik->i", x, self.precision_, x)
        d = np.sqrt(np.maximum(d2, 0.0))
        d[~np.isfinite(x).all(axis=1)] = np.nan
        return d


def _multivariate_output(method: str, score: np.ndarray, threshold: float, index: pd.Index,
                         guard: pd.Series, cfg: AnomalyConfig) -> DetectorOutput:
    valid = np.isfinite(score) & ~guard.to_numpy()
    above = (np.nan_to_num(score) >= threshold) & valid
    alarm = run_length(above) >= cfg.multivariate_steps
    return DetectorOutput(method, pd.DataFrame({"multivariate": alarm}, index=index),
                          pd.DataFrame({"multivariate": score}, index=index), threshold)


def mahalanobis_detector(model: MahalanobisModel, u: pd.DataFrame, guard: pd.Series,
                         cfg: AnomalyConfig) -> DetectorOutput:
    """Joint abnormality: flags when sensors together leave their normal correlation structure."""
    return _multivariate_output("mahalanobis", model.distance(u), model.threshold_, u.index, guard, cfg)


def sklearn_available() -> bool:
    try:
        import sklearn  # noqa: F401
        return True
    except Exception:  # ImportError or a blocked native module
        return False


@dataclass
class IForestModel:
    forest: object
    threshold_: float

    @classmethod
    def fit(cls, u_train: pd.DataFrame, cfg: AnomalyConfig) -> "IForestModel":
        from sklearn.ensemble import IsolationForest  # optional dependency

        x = u_train.dropna().to_numpy(dtype=float)
        forest = IsolationForest(n_estimators=cfg.iforest_trees, random_state=cfg.seed, n_jobs=1).fit(x)
        scores = -forest.score_samples(x)
        return cls(forest, float(cfg.iforest_factor * np.quantile(scores, 0.999)))

    def score(self, u: pd.DataFrame) -> np.ndarray:
        x = u.to_numpy(dtype=float)
        ok = np.isfinite(x).all(axis=1)
        out = np.full(len(x), np.nan)
        if ok.any():
            out[ok] = -self.forest.score_samples(x[ok])  # type: ignore[attr-defined]
        return out


def iforest_detector(model: IForestModel, u: pd.DataFrame, guard: pd.Series, cfg: AnomalyConfig) -> DetectorOutput:
    """Isolation Forest on the multivariate residual vector (non-linear joint abnormality)."""
    return _multivariate_output("iforest", model.score(u), model.threshold_, u.index, guard, cfg)
```


## `backend/app/anomaly/engine.py`

```python
"""Anomaly detection engine: fit on a baseline window, then detect causally.

Flow:  frame (cleaned metrics, Phase 2) --fit(train window)--> baselines
       frame --run()--> residual z-scores --> detectors --> alarms --> anomaly episodes
Labels are never an input: the engine has no parameter that could receive them.
"""

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig
from app.anomaly.context import ContextModel
from app.anomaly.detectors import (
    DetectorOutput,
    IForestModel,
    MahalanobisModel,
    cusum_detector,
    iforest_detector,
    mahalanobis_detector,
    multivariate_features,
    robust_z_detector,
    sklearn_available,
)
from app.anomaly.explain import explain_multivariate, explain_univariate
from app.anomaly.results import Anomaly, AnomalyReport, AnomalyType
from app.anomaly.severity import severity_from_ratio
from app.data.variables import VARIABLE_BY_NAME

logger = logging.getLogger(__name__)

ENSEMBLE = "ensemble"
MULTIVARIATE = "multivariate"
FEATURE_SUFFIXES = ("roll_mean_10", "roc_1")


class EngineError(ValueError):
    """Invalid input or unavailable method (mapped to HTTP 400 by the service layer)."""


@dataclass
class DetectionRun:
    report: AnomalyReport
    outputs: dict[str, DetectorOutput]
    guard: pd.Series
    z: pd.DataFrame
    train_end: int
    row_alarms: dict[str, pd.Series] = field(default_factory=dict)  # per method + 'ensemble'


class AnomalyEngine:
    def __init__(self, config: AnomalyConfig | None = None) -> None:
        self.config = config or AnomalyConfig()
        self.context: ContextModel | None = None
        self.maha: MahalanobisModel | None = None
        self.iforest: IForestModel | None = None
        self.train_steps: int = 0
        self.columns: list[str] = []
        self._fitted = False

    # ------------------------------------------------------------------------ fit
    def fit(self, frame: pd.DataFrame) -> "AnomalyEngine":
        frame = self._validate(frame)
        cfg = self.config
        n = len(frame)
        self.train_steps = cfg.train_steps or max(100, round(0.05 * n))
        if self.train_steps >= n:
            raise EngineError(f"Training window ({self.train_steps} rows) must be shorter than the data ({n} rows).")
        train = frame.iloc[: self.train_steps]
        if train.notna().all(axis=1).sum() < 50:
            raise EngineError("The training window has fewer than 50 complete rows.")
        self.columns = list(frame.columns)
        ctx_cols = [c for c in cfg.context_variables if c in frame.columns]
        self.context = ContextModel(ctx_cols, list(cfg.context_windows), cfg.ridge_alpha, cfg.context_margin,
                                    cfg.context_margin_std, cfg.context_settle_steps, cfg.baseline_window,
                                    cfg.calibration_fraction).fit(frame, self.train_steps)
        _, z = self.context.residual_z(frame)
        u = multivariate_features(z, cfg)
        u_train = u.iloc[self.train_steps - 300 if self.train_steps > 300 else 0: self.train_steps]
        if "mahalanobis" in cfg.methods:
            self.maha = MahalanobisModel.fit(u_train, cfg)
        if "iforest" in cfg.methods:
            if not sklearn_available():
                raise EngineError("Method 'iforest' needs scikit-learn, which is not available in this environment.")
            self.iforest = IForestModel.fit(u_train, cfg)
        self._fitted = True
        return self

    # ------------------------------------------------------------------------ run
    def detect(self, frame: pd.DataFrame, features: pd.DataFrame | None = None) -> AnomalyReport:
        return self.run(frame, features).report

    def run(self, frame: pd.DataFrame, features: pd.DataFrame | None = None) -> DetectionRun:
        if not self._fitted or self.context is None:
            raise EngineError("The engine must be fitted before detection.")
        frame = self._validate(frame)
        missing = set(self.columns) - set(frame.columns)
        if missing:
            raise EngineError(f"Missing columns: {sorted(missing)}")
        frame = frame[self.columns]
        cfg = self.config
        expected, z = self.context.residual_z(frame)
        guard = self.context.out_of_context(frame)
        u = multivariate_features(z, cfg)

        outputs: dict[str, DetectorOutput] = {}
        for method in cfg.methods:
            if method == "robust_z":
                outputs[method] = robust_z_detector(z, guard, cfg, frozenset(self.context.context_cols))
            elif method == "cusum":
                outputs[method] = cusum_detector(self.context.whiten(z), guard, cfg)
            elif method == "mahalanobis" and self.maha is not None:
                outputs[method] = mahalanobis_detector(self.maha, u, guard, cfg)
            elif method == "iforest" and self.iforest is not None:
                outputs[method] = iforest_detector(self.iforest, u, guard, cfg)

        monitor = np.arange(len(frame)) >= self.train_steps  # alarms only after the baseline window
        for out in outputs.values():
            out.alarms = out.alarms.where(pd.Series(monitor, index=out.alarms.index), False)

        anomalies = self._build_anomalies(frame, expected, z, u, outputs, features)
        row_alarms = {m: o.alarms.any(axis=1) for m, o in outputs.items()}
        if len(row_alarms) >= 2:  # ensemble = at least two methods agree on the same row
            row_alarms[ENSEMBLE] = pd.concat(list(row_alarms.values()), axis=1).sum(axis=1) >= 2

        ts = frame.index
        suppressed = int((guard.to_numpy() & monitor).sum())
        notes = [
            "Severity measures how unusual the behaviour is relative to the baseline; it is not a failure probability.",
            "Anomalies describe deviations only. They are not root causes (causal analysis is a later phase).",
            f"Baselines were fitted on the first {self.train_steps} rows; the monitored period starts afterwards.",
            "Rows where the operating context left the range the baseline was fitted on (e.g. planned shutdown) raise no alarms.",
        ]
        if self.train_steps < 300:
            notes.append(f"WARNING: the training window is short ({self.train_steps} rows); the multivariate detectors "
                         "estimate an 11-dimensional covariance and are unreliable below ~300 rows.")
        if monitor.sum() and suppressed / monitor.sum() > 0.25:
            notes.append(f"WARNING: alarms were suppressed on {suppressed / monitor.sum():.0%} of monitored rows because the "
                         "operating context left the training range. Use a longer, more representative training window.")
        report = AnomalyReport(
            methods=list(outputs), n_rows=len(frame), n_variables=frame.shape[1],
            train_steps=self.train_steps, train_start=ts[0].to_pydatetime(),
            train_end=ts[self.train_steps - 1].to_pydatetime(),
            monitored_rows=int(monitor.sum()),
            skipped_missing_rows=int((frame.isna().any(axis=1).to_numpy() & monitor).sum()),
            out_of_context_rows=suppressed,
            thresholds={m: round(float(o.threshold), 4) for m, o in outputs.items()},
            anomalies=anomalies,
            notes=notes,
        )
        return DetectionRun(report, outputs, guard, z, self.train_steps, row_alarms)

    # ------------------------------------------------------------------- helpers
    @staticmethod
    def _validate(frame: pd.DataFrame) -> pd.DataFrame:
        if frame.empty:
            raise EngineError("No data to analyse.")
        if not isinstance(frame.index, pd.DatetimeIndex):
            raise EngineError("The data must be indexed by timestamp.")
        numeric = frame.select_dtypes(include=[np.number])
        if numeric.shape[1] == 0:
            raise EngineError("No numeric columns to analyse.")
        return numeric.astype(float)

    @staticmethod
    def _episodes(alarm: np.ndarray, gap: int) -> list[tuple[int, int]]:
        idx = np.flatnonzero(alarm)
        if idx.size == 0:
            return []
        out, start, prev = [], idx[0], idx[0]
        for i in idx[1:]:
            if i - prev > gap + 1:
                out.append((int(start), int(prev)))
                start = i
            prev = i
        out.append((int(start), int(prev)))
        return out

    def _onset(self, method: str, col: str, start: int, z: pd.DataFrame, out: DetectorOutput) -> int:
        cfg, i = self.config, start
        floor = max(0, start - cfg.max_onset_lookback)
        if method == "cusum":
            s = out.scores[col].to_numpy()
            while i > floor and np.isfinite(s[i - 1]) and s[i - 1] > 0:
                i -= 1
        elif method == "robust_z":
            v = np.abs(z[col].to_numpy())
            while i > floor and np.isfinite(v[i - 1]) and v[i - 1] >= cfg.onset_z:
                i -= 1
        else:
            s = out.scores[col].to_numpy()
            while i > floor and np.isfinite(s[i - 1]) and s[i - 1] >= 0.5 * out.threshold:
                i -= 1
        return i

    def _classify(self, zseg: np.ndarray, duration: int, sign: float) -> AnomalyType:
        cfg = self.config
        if duration <= cfg.max_point_steps:
            return AnomalyType.SPIKE if sign > 0 else AnomalyType.DROP
        seg = np.abs(np.nan_to_num(zseg))
        if seg.size >= 20:
            smooth = pd.Series(seg).rolling(5, min_periods=1).mean().to_numpy()
            reach = int(np.argmax(smooth >= 0.8 * smooth.max()))  # steps until ~the plateau is reached
            if reach >= 0.25 * seg.size:
                return AnomalyType.DRIFT
        return AnomalyType.PERSISTENT if duration >= cfg.severity.persistence_steps else AnomalyType.LEVEL_SHIFT

    def _build_anomalies(self, frame: pd.DataFrame, expected: pd.DataFrame, z: pd.DataFrame, u: pd.DataFrame,
                         outputs: dict[str, DetectorOutput], features: pd.DataFrame | None) -> list[Anomaly]:
        cfg, ctx = self.config, self.context
        assert ctx is not None
        ts = frame.index
        step = float(np.median(np.diff(ts.to_numpy())) / np.timedelta64(1, "s")) if len(ts) > 1 else None
        records: list[dict] = []
        for method, out in outputs.items():
            for col in out.alarms.columns:
                alarm = out.alarms[col].to_numpy()
                for s, e in self._episodes(alarm, cfg.merge_gap):
                    records.append(self._episode(method, col, s, e, frame, expected, z, u, out, features, step))
        # co-occurring variables (same method, overlapping time) - descriptive only
        for rec in records:
            if rec["variable"] == MULTIVARIATE:
                continue
            rec["related_variables"] = sorted({
                o["variable"] for o in records
                if o["method"] == rec["method"] and o["variable"] not in (rec["variable"], MULTIVARIATE)
                and o["_onset"] <= rec["_end"] and rec["_onset"] <= o["_end"]})
        records.sort(key=lambda r: (r["_start"], r["method"], r["variable"]))
        anomalies = []
        for i, rec in enumerate(records, 1):
            explanation = self._explain(rec, ctx, step)
            payload = {k: v for k, v in rec.items() if not k.startswith("_")}
            payload.pop("z_peak", None), payload.pop("z_first", None), payload.pop("top", None)
            payload.pop("train_range", None), payload.pop("rolling_baseline", None)
            anomalies.append(Anomaly(id=i, explanation=explanation, **payload))
        return anomalies

    def _episode(self, method: str, col: str, s: int, e: int, frame: pd.DataFrame, expected: pd.DataFrame,
                 z: pd.DataFrame, u: pd.DataFrame, out: DetectorOutput, features: pd.DataFrame | None,
                 step: float | None) -> dict:
        cfg, ctx = self.config, self.context
        assert ctx is not None
        ts = frame.index
        scores = out.scores[col].to_numpy()
        seg = np.nan_to_num(scores[s:e + 1], nan=-np.inf)
        peak = s + int(np.argmax(seg))
        onset = self._onset(method, col, s, z, out)
        duration = e - onset + 1
        rec: dict = {"method": method, "variable": col, "detected_at": ts[s].to_pydatetime(),
                     "onset_at": ts[onset].to_pydatetime(), "end_at": ts[e].to_pydatetime(),
                     "peak_at": ts[peak].to_pydatetime(), "duration_steps": int(duration),
                     "score": round(float(scores[peak]), 4), "threshold": round(float(out.threshold), 4),
                     "_start": s, "_onset": onset, "_end": e, "related_features": {}}
        feats = self._related_features(features, col, peak, onset)
        if col == MULTIVARIATE:
            zrow = z.iloc[peak].dropna()
            top = zrow.reindex(zrow.abs().sort_values(ascending=False).index)[:3]
            ratio = float(scores[peak] / out.threshold)
            sev, basis = severity_from_ratio(ratio, duration, cfg.severity)
            rec.update(anomaly_type=AnomalyType.COLLECTIVE, direction="mixed", contextual=False, severity=sev,
                       severity_basis=f"{basis} ({method} distance vs threshold)", unit="",
                       observed_value=None, expected_value=None, related_variables=list(top.index),
                       related_features={f"z:{k}": round(float(v), 3) for k, v in top.items()},
                       top=[(k, float(v)) for k, v in top.items()])
            return rec
        spec = VARIABLE_BY_NAME.get(col)
        zseg = z[col].to_numpy()[onset:e + 1]
        zpeak = float(z[col].iloc[peak])
        ratio = abs(zpeak) / cfg.sustained_z
        sev, basis = severity_from_ratio(ratio, duration, cfg.severity)
        observed, exp_v = float(frame[col].iloc[peak]), float(expected[col].iloc[peak])
        global_z = (observed - ctx.median_[col]) / ctx.raw_scale_[col]
        contextual = col not in ctx.context_cols and abs(global_z) < cfg.sustained_z
        rec.update(
            anomaly_type=self._classify(zseg, duration, zpeak), direction="above" if zpeak > 0 else "below",
            contextual=bool(contextual), severity=sev,
            severity_basis=f"{basis} (|residual z| {abs(zpeak):.1f} vs {cfg.sustained_z:g})",
            observed_value=round(observed, 4), expected_value=round(exp_v, 4), unit=spec.unit if spec else "",
            related_features=feats[0], rolling_baseline=feats[1], z_peak=zpeak,
            z_first=float(np.nan_to_num(zseg[0])) if zseg.size else 0.0, train_range=ctx.range_.get(col))
        return rec

    @staticmethod
    def _related_features(features: pd.DataFrame | None, col: str, peak: int, onset: int
                          ) -> tuple[dict[str, float | None], float | None]:
        """Phase 2 engineered features at the peak (rolling mean / rate of change, health indicators)."""
        if features is None or len(features) == 0:
            return {}, None

        def get(name: str, i: int) -> float | None:
            if name not in features.columns or not 0 <= i < len(features):
                return None
            v = features[name].iloc[i]
            return None if not np.isfinite(v) else round(float(v), 4)

        out: dict[str, float | None] = {}
        if col != MULTIVARIATE:
            for suffix in FEATURE_SUFFIXES:
                out[f"{col}__{suffix}"] = get(f"{col}__{suffix}", peak)
        for h in (c for c in features.columns if c.startswith("health__")):
            out[h] = get(h, peak)
        baseline = get(f"{col}__ma_60", onset - 1) if col != MULTIVARIATE else None
        return out, baseline

    def _explain(self, rec: dict, ctx: ContextModel, step: float | None) -> str:
        if rec["variable"] == MULTIVARIATE:
            return explain_multivariate(method=rec["method"], score=rec["score"], threshold=rec["threshold"],
                                        steps=rec["duration_steps"], top=rec["top"])
        return explain_univariate(
            variable=rec["variable"], kind=rec["anomaly_type"], direction=rec["direction"], z_peak=rec["z_peak"],
            observed=rec["observed_value"], expected=rec["expected_value"], unit=rec["unit"],
            steps=rec["duration_steps"], step_seconds=step, contextual=rec["contextual"],
            train_range=rec["train_range"], z_start=rec["z_first"], rolling_baseline=rec["rolling_baseline"],
            related=rec["related_variables"])
```


## `backend/app/anomaly/evaluation.py`

```python
"""Evaluation against ground-truth labels. Labels are used HERE ONLY, never by the engine.

Positives are rows with `is_abnormal`; negatives are rows of normal operation. Planned maintenance
and the transition rows around faults are excluded from the confusion matrix (their right answer is
ambiguous) but their alarm rates are reported. Rows inside the training window are excluded.
"""

from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel

LIMITATIONS = [
    "Data are synthetic, generated by a linear Gaussian model that this engine's assumptions resemble; "
    "real plants have non-linear, non-stationary behaviour, so real-world scores will be lower.",
    "Fault episodes are long, strong and few (5 episodes per dataset); episode-level statistics are therefore noisy. "
    "Evaluate several seeds before comparing methods.",
    "Defaults were tuned on generator seeds 3, 5, 7, 11, 42, 99, 123 and 2024; results on those seeds are optimistic. "
    "Use other seeds (e.g. 1001+) for an unbiased estimate.",
    "Row-level recall counts every abnormal row; alarms that persist briefly after recovery are counted as true "
    "positives only while the label is still abnormal.",
    "Injected measurement spikes are labelled 'normal' in the ground truth, so correctly flagged data glitches "
    "appear as false positives.",
    "Detection latency is measured from the first row whose fault severity crosses the labelling threshold, "
    "not from the physical onset, which is earlier and unobservable.",
]


class ScenarioMetrics(BaseModel):
    scenario: str
    abnormal_rows: int
    detected_rows: int
    recall: float
    episodes: int
    episodes_detected: int
    mean_latency_steps: float | None
    mean_latency_seconds: float | None


class MethodMetrics(BaseModel):
    method: str
    tp: int
    fp: int
    fn: int
    tn: int
    precision: float | None
    recall: float | None
    f1: float | None
    false_positive_rate: float | None
    episodes: int
    episodes_detected: int
    episode_recall: float | None
    mean_latency_steps: float | None
    median_latency_steps: float | None
    false_alarm_episodes: int
    alarm_rate_maintenance: float | None
    alarm_rate_transition: float | None
    per_scenario: list[ScenarioMetrics]


class EvaluationReport(BaseModel):
    evaluated_rows: int
    abnormal_rows: int
    normal_rows: int
    train_steps: int
    step_seconds: float | None
    methods: dict[str, MethodMetrics]
    limitations: list[str]


def _div(a: float, b: float) -> float | None:
    return None if b == 0 else float(a / b)


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    breaks = np.flatnonzero(np.diff(idx) > 1)
    starts = np.r_[idx[0], idx[breaks + 1]]
    ends = np.r_[idx[breaks], idx[-1]]
    return list(zip(starts.tolist(), ends.tolist()))


def evaluate(row_alarms: dict[str, pd.Series], labels: pd.DataFrame, train_steps: int,
             step_seconds: float | None = None, merge_gap: int = 5) -> EvaluationReport:
    if len(labels) != len(next(iter(row_alarms.values()))):
        raise ValueError("Labels and alarms must have the same length.")
    scenario = labels["scenario"].astype(str).to_numpy()
    abnormal = labels["is_abnormal"].astype(bool).to_numpy()
    monitored = np.arange(len(labels)) >= train_steps
    normal = (scenario == "normal") & ~abnormal & monitored
    maint = (scenario == "maintenance") & ~abnormal & monitored
    trans = ~normal & ~maint & ~abnormal & monitored
    pos = abnormal & monitored
    # abnormal episodes = contiguous abnormal runs of one scenario, fully after the training window
    episodes: list[tuple[int, int, str]] = []
    for s, e in _runs(abnormal):
        if s < train_steps:
            continue
        for ss, ee in _runs(np.isin(np.arange(len(labels)), np.arange(s, e + 1)) & (scenario == scenario[s])):
            episodes.append((ss, ee, str(scenario[ss])))

    methods: dict[str, MethodMetrics] = {}
    for name, alarms in row_alarms.items():
        a = alarms.to_numpy(dtype=bool) & monitored
        tp, fn = int((a & pos).sum()), int((~a & pos).sum())
        fp, tn = int((a & normal).sum()), int((~a & normal).sum())
        precision, recall = _div(tp, tp + fp), _div(tp, tp + fn)
        f1 = None if precision is None or recall is None or precision + recall == 0 \
            else 2 * precision * recall / (precision + recall)
        lat_all: list[int] = []
        per: dict[str, dict[str, Any]] = {}
        for s, e, sc in episodes:
            hit = np.flatnonzero(a[s:e + 1])
            d = per.setdefault(sc, {"rows": 0, "det": 0, "eps": 0, "eps_det": 0, "lat": []})
            d["rows"] += e - s + 1
            d["det"] += int(a[s:e + 1].sum())
            d["eps"] += 1
            if hit.size:
                d["eps_det"] += 1
                d["lat"].append(int(hit[0]))
                lat_all.append(int(hit[0]))
        # false-alarm episodes: alarm runs (gaps merged) that never touch an abnormal row
        merged = np.convolve(a.astype(int), np.ones(merge_gap + 1, dtype=int), mode="same") > 0
        fa = 0
        for s, e in _runs(a):
            lo, hi = max(0, s - merge_gap), min(len(a), e + merge_gap + 1)
            if not abnormal[lo:hi].any() and normal[s:e + 1].any():
                fa += 1
        del merged
        scen = []
        for sc, d in sorted(per.items()):
            lat = float(np.mean(d["lat"])) if d["lat"] else None
            scen.append(ScenarioMetrics(
                scenario=sc, abnormal_rows=d["rows"], detected_rows=d["det"], recall=d["det"] / d["rows"],
                episodes=d["eps"], episodes_detected=d["eps_det"], mean_latency_steps=lat,
                mean_latency_seconds=None if lat is None or not step_seconds else lat * step_seconds))
        methods[name] = MethodMetrics(
            method=name, tp=tp, fp=fp, fn=fn, tn=tn, precision=precision, recall=recall, f1=f1,
            false_positive_rate=_div(fp, fp + tn), episodes=len(episodes),
            episodes_detected=sum(1 for x in scen for _ in range(x.episodes_detected)),
            episode_recall=_div(sum(x.episodes_detected for x in scen), len(episodes)),
            mean_latency_steps=float(np.mean(lat_all)) if lat_all else None,
            median_latency_steps=float(np.median(lat_all)) if lat_all else None,
            false_alarm_episodes=fa,
            alarm_rate_maintenance=_div(int((a & maint).sum()), int(maint.sum())),
            alarm_rate_transition=_div(int((a & trans).sum()), int(trans.sum())),
            per_scenario=scen)
    return EvaluationReport(
        evaluated_rows=int(monitored.sum()), abnormal_rows=int(pos.sum()), normal_rows=int(normal.sum()),
        train_steps=train_steps, step_seconds=step_seconds, methods=methods, limitations=list(LIMITATIONS))


def _f(v: float | None, digits: int = 3) -> str:
    return "-" if v is None else f"{v:.{digits}f}"


def to_markdown(report: EvaluationReport, title: str = "Anomaly detection evaluation") -> str:
    lines = [f"# {title}", "",
             f"Evaluated rows: {report.evaluated_rows} (abnormal {report.abnormal_rows}, normal {report.normal_rows}); "
             f"training window: first {report.train_steps} rows (excluded).", "",
             "| Method | Precision | Recall | F1 | FPR | Episodes detected | Mean latency (steps) | False-alarm episodes |",
             "|---|---|---|---|---|---|---|---|"]
    for m in report.methods.values():
        lines.append(f"| {m.method} | {_f(m.precision)} | {_f(m.recall)} | {_f(m.f1)} | {_f(m.false_positive_rate, 4)} | "
                     f"{m.episodes_detected}/{m.episodes} | {_f(m.mean_latency_steps, 1)} | {m.false_alarm_episodes} |")
    lines += ["", "## Recall and latency by failure scenario", ""]
    scenarios = sorted({s.scenario for m in report.methods.values() for s in m.per_scenario})
    lines += ["| Scenario | " + " | ".join(f"{m} recall / latency" for m in report.methods) + " |",
              "|---|" + "---|" * len(report.methods)]
    for sc in scenarios:
        cells = []
        for m in report.methods.values():
            s = next((x for x in m.per_scenario if x.scenario == sc), None)
            cells.append("-" if s is None else f"{s.recall:.2f} / {_f(s.mean_latency_steps, 0)}")
        lines.append(f"| {sc} | " + " | ".join(cells) + " |")
    lines += ["", "## Alarm rate outside the confusion matrix", "",
              "| Method | During planned maintenance | In transition rows |", "|---|---|---|"]
    for m in report.methods.values():
        lines.append(f"| {m.method} | {_f(m.alarm_rate_maintenance)} | {_f(m.alarm_rate_transition)} |")
    lines += ["", "## Limitations of evaluating on synthetic data", ""] + [f"- {t}" for t in report.limitations]
    return "\n".join(lines) + "\n"
```


## `backend/app/anomaly/explain.py`

```python
"""Human-readable explanations. They describe *what* deviated, never *why* (no causal claims)."""

from app.anomaly.results import AnomalyType
from app.data.variables import VARIABLE_BY_NAME


def _fmt(v: float | None, unit: str) -> str:
    return "n/a" if v is None else f"{v:.1f}{(' ' + unit) if unit else ''}"


def _label(name: str) -> str:
    spec = VARIABLE_BY_NAME.get(name)
    return spec.description.lower() if spec else name.replace("_", " ")


def explain_univariate(*, variable: str, kind: AnomalyType, direction: str, z_peak: float,
                       observed: float | None, expected: float | None, unit: str, steps: int,
                       step_seconds: float | None, contextual: bool, train_range: tuple[float, float] | None,
                       z_start: float, rolling_baseline: float | None, related: list[str]) -> str:
    name = _label(variable)
    span = f"{steps} step{'s' if steps != 1 else ''}"
    if step_seconds:
        mins = steps * step_seconds / 60
        span += f" (~{mins:.0f} min)"
    sigma = f"{abs(z_peak):.1f} robust standard deviations {direction}"
    exp_txt = f"its expected value of {_fmt(expected, unit)} under the current operating conditions"
    if kind in (AnomalyType.SPIKE, AnomalyType.DROP):
        word = "spiked" if kind is AnomalyType.SPIKE else "dropped"
        text = f"{name.capitalize()} {word} to {_fmt(observed, unit)}, {sigma} {exp_txt}, for {span}."
    elif kind is AnomalyType.DRIFT:
        text = (f"{name.capitalize()} showed a gradual drift {direction} {exp_txt}: the deviation grew from "
                f"{abs(z_start):.1f} to {abs(z_peak):.1f} robust standard deviations over {span}.")
    elif kind is AnomalyType.PERSISTENT:
        text = (f"{name.capitalize()} stayed {sigma} {exp_txt} for {span}, "
                f"a persistent abnormal operating condition (peak {_fmt(observed, unit)}).")
    else:
        text = (f"{name.capitalize()} moved abruptly to {_fmt(observed, unit)}, {sigma} {exp_txt}, "
                f"and stayed there for {span}.")
    if train_range and observed is not None and not (train_range[0] <= observed <= train_range[1]):
        text += (f" The value is outside the range seen during baseline operation "
                 f"({_fmt(train_range[0], unit)} to {_fmt(train_range[1], unit)}).")
    if contextual:
        text += " The value is still within its normal range, but inconsistent with the load and ambient conditions."
    if rolling_baseline is not None and observed is not None:
        text += f" The 60-step rolling baseline was {_fmt(rolling_baseline, unit)}."
    if related:
        text += (f" Abnormal at the same time: {', '.join(_label(r) for r in related)} "
                 "(co-occurrence only; this is not a causal statement).")
    return text


def explain_multivariate(*, method: str, score: float, threshold: float, steps: int,
                         top: list[tuple[str, float]]) -> str:
    parts = ", ".join(f"{_label(v)} ({z:+.1f})" for v, z in top)
    label = "Isolation Forest" if method == "iforest" else "Mahalanobis distance"
    return (f"Multiple sensor variables became abnormal together: the joint pattern deviated from normal "
            f"behaviour ({label} {score:.1f} vs alarm threshold {threshold:.1f}) for {steps} steps. "
            f"Largest deviations (robust z): {parts}. Co-occurrence only; this is not a causal statement.")
```


## `backend/app/anomaly/results.py`

```python
"""Standardised anomaly result format (consumed by the API and, later, Phase 4)."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @property
    def rank(self) -> int:
        return list(Severity).index(self)


class AnomalyType(str, Enum):
    SPIKE = "spike"
    DROP = "drop"
    LEVEL_SHIFT = "level_shift"
    DRIFT = "drift"
    PERSISTENT = "persistent_deviation"
    COLLECTIVE = "collective"


class Anomaly(BaseModel):
    id: int
    method: str
    variable: str = Field(description="Sensor name, or 'multivariate' for joint detectors.")
    anomaly_type: AnomalyType
    direction: str = Field(description="'above' | 'below' | 'mixed' relative to the expected value.")
    contextual: bool = Field(False, description="Deviation is relative to the operating context, "
                                                "while the raw value is still inside its normal range.")
    detected_at: datetime = Field(description="Timestamp of the first alarm (when the system could know).")
    onset_at: datetime = Field(description="Estimated start of the deviation (traced back from detection).")
    end_at: datetime
    peak_at: datetime
    duration_steps: int
    observed_value: float | None = None
    expected_value: float | None = None
    unit: str = ""
    score: float = Field(description="Peak method score (robust |z|, CUSUM statistic, or Mahalanobis distance).")
    threshold: float
    severity: Severity
    severity_basis: str
    explanation: str
    related_variables: list[str] = []
    related_features: dict[str, float | None] = {}


class AnomalyReport(BaseModel):
    methods: list[str]
    n_rows: int
    n_variables: int
    train_steps: int
    train_start: datetime
    train_end: datetime
    monitored_rows: int
    skipped_missing_rows: int
    out_of_context_rows: int
    thresholds: dict[str, float]
    anomalies: list[Anomaly]
    notes: list[str] = []

    def by_method(self) -> dict[str, list[Anomaly]]:
        out: dict[str, list[Anomaly]] = {m: [] for m in self.methods}
        for a in self.anomalies:
            out.setdefault(a.method, []).append(a)
        return out


def as_dict(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
```


## `backend/app/anomaly/run.py`

```python
"""Command line: generate synthetic data, run the engine, print/write the evaluation report.

    python -m app.anomaly.run --seed 42 --methods robust_z cusum mahalanobis iforest --out-dir ../evaluation

Runs fully in memory (no database, no API). Several seeds may be given to see variability.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

from app.anomaly.config import ALL_METHODS, DEFAULT_METHODS, AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.anomaly.evaluation import EvaluationReport, evaluate, to_markdown
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import run_pipeline


def summarise(reports: dict[int, EvaluationReport]) -> str:
    """Mean [min - max] of the headline metrics over several seeds."""
    names = list(next(iter(reports.values())).methods)

    def cell(name: str, attr: str, digits: int = 3) -> str:
        vals = [getattr(r.methods[name], attr) for r in reports.values()]
        vals = [v for v in vals if v is not None]
        if not vals:
            return "-"
        return f"{np.mean(vals):.{digits}f} [{np.min(vals):.{digits}f} - {np.max(vals):.{digits}f}]"

    lines = [f"# Summary over {len(reports)} seeds ({', '.join(map(str, reports))})", "",
             "Mean [min - max] per method. Defaults were tuned on seeds 3, 5, 7, 11, 42, 99, 123 and 2024; "
             "use other seeds for an unbiased estimate (see docs/anomaly_detection.md).", "",
             "| Method | Precision | Recall | F1 | FPR | Mean latency (steps) |", "|---|---|---|---|---|---|"]
    for n in names:
        lines.append(f"| {n} | {cell(n, 'precision')} | {cell(n, 'recall')} | {cell(n, 'f1')} | "
                     f"{cell(n, 'false_positive_rate', 4)} | {cell(n, 'mean_latency_steps', 1)} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run and evaluate the anomaly detection engine on synthetic data.")
    ap.add_argument("--seed", type=int, nargs="+", default=[42])
    ap.add_argument("--n-steps", type=int, default=10_000)
    ap.add_argument("--methods", nargs="+", choices=ALL_METHODS, default=list(DEFAULT_METHODS))
    ap.add_argument("--train-steps", type=int, default=None)
    ap.add_argument("--out-dir", type=Path, default=None, help="Write anomaly_report_seed<N>.md here.")
    args = ap.parse_args(argv)

    reports: dict[int, EvaluationReport] = {}
    for seed in args.seed:
        data = generate(GeneratorConfig(seed=seed, n_steps=args.n_steps))
        result = run_pipeline(data.metrics_raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS)
        engine = AnomalyEngine(AnomalyConfig(methods=args.methods, train_steps=args.train_steps, seed=seed))
        try:
            engine.fit(result.clean)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        run = engine.run(result.clean, result.features)
        report = evaluate(run.row_alarms, data.labels, run.train_end, 60.0, engine.config.merge_gap)
        reports[seed] = report
        text = to_markdown(report, f"Anomaly detection evaluation (seed {seed}, {args.n_steps} steps)")
        print(text)
        print(f"{len(run.report.anomalies)} anomalies reported; thresholds: {run.report.thresholds}\n")
        if args.out_dir:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            (args.out_dir / f"anomaly_report_seed{seed}.md").write_text(text, encoding="utf-8")
    if len(reports) > 1:
        summary = summarise(reports)
        print(summary)
        if args.out_dir:
            (args.out_dir / f"anomaly_summary_{len(reports)}seeds_{min(reports)}-{max(reports)}.md").write_text(summary, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```


## `backend/app/anomaly/severity.py`

```python
"""Severity assignment (configurable; see SeverityThresholds)."""

from app.anomaly.config import SeverityThresholds
from app.anomaly.results import Severity


def severity_from_ratio(ratio: float, duration_steps: int, th: SeverityThresholds) -> tuple[Severity, str]:
    """ratio = peak evidence / alarm threshold.

    LOW    ratio <  medium
    MEDIUM ratio >= medium, HIGH ratio >= high, CRITICAL ratio >= critical
    An episode lasting >= persistence_steps is escalated by one level (persistent
    abnormal operation matters more than a brief one).
    Severity describes how unusual the behaviour is; it is not a failure probability.
    """
    if ratio >= th.critical:
        level = Severity.CRITICAL
    elif ratio >= th.high:
        level = Severity.HIGH
    elif ratio >= th.medium:
        level = Severity.MEDIUM
    else:
        level = Severity.LOW
    basis = f"peak evidence is {ratio:.1f}x the alarm threshold"
    if duration_steps >= th.persistence_steps and level is not Severity.CRITICAL:
        level = list(Severity)[level.rank + 1]
        basis += f"; escalated one level because it lasted {duration_steps} steps (>= {th.persistence_steps})"
    return level, basis
```


## `backend/app/api/deps.py`

```python
"""FastAPI dependencies."""

from functools import lru_cache

from app.core.config import get_settings
from app.data.storage.files import DatasetStorage
from app.database.session import make_engine, make_session_factory
from app.services.anomaly_service import AnomalyService
from app.services.causal_service import CausalService
from app.services.dashboard_service import DashboardService
from app.services.dataset_service import DatasetService
from app.services.intervention_service import InterventionService
from app.services.reliability_service import ReliabilityService


@lru_cache
def get_dataset_service() -> DatasetService:
    settings = get_settings()
    storage = DatasetStorage(settings.data_dir)
    engine = make_engine(settings.resolved_database_url)
    return DatasetService(storage, make_session_factory(engine))


@lru_cache
def get_anomaly_service() -> AnomalyService:
    return AnomalyService(get_dataset_service())


@lru_cache
def get_causal_service() -> CausalService:
    return CausalService(get_anomaly_service())


@lru_cache
def get_intervention_service() -> InterventionService:
    return InterventionService(get_causal_service())


@lru_cache
def get_reliability_service() -> ReliabilityService:
    return ReliabilityService(get_intervention_service())


@lru_cache
def get_dashboard_service() -> DashboardService:
    return DashboardService(get_reliability_service())
```


## `backend/app/api/routes/anomalies.py`

```python
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.anomaly.evaluation import EvaluationReport
from app.anomaly.results import Severity
from app.api.deps import get_anomaly_service
from app.schemas.anomaly import (
    AnomalyPage,
    AnomalyRunDetail,
    AnomalyRunList,
    AnomalyStatistics,
    DetectRequest,
)
from app.services.anomaly_service import AnomalyService

router = APIRouter(tags=["anomalies"])
Service = Annotated[AnomalyService, Depends(get_anomaly_service)]


@router.post("/datasets/{dataset_id}/anomaly-runs", response_model=AnomalyRunDetail, status_code=201)
def run_detection(dataset_id: str, service: Service, request: DetectRequest | None = None) -> AnomalyRunDetail:
    """Fit baselines on the training window, detect anomalies, (optionally) evaluate against labels."""
    return service.detect(dataset_id, request or DetectRequest())


@router.get("/datasets/{dataset_id}/anomaly-runs", response_model=AnomalyRunList)
def list_runs(dataset_id: str, service: Service) -> AnomalyRunList:
    return service.list_runs(dataset_id)


@router.get("/anomaly-runs/{run_id}", response_model=AnomalyRunDetail)
def get_run(run_id: str, service: Service) -> AnomalyRunDetail:
    return service.get_run(run_id)


@router.get("/anomaly-runs/{run_id}/anomalies", response_model=AnomalyPage)
def list_anomalies(
    run_id: str, service: Service,
    severity: Annotated[list[Severity] | None, Query(description="Repeat to allow several levels.")] = None,
    min_severity: Annotated[Severity | None, Query()] = None,
    variable: Annotated[str | None, Query(max_length=100)] = None,
    method: Annotated[str | None, Query(max_length=30)] = None,
    anomaly_type: Annotated[str | None, Query(max_length=30)] = None,
    start: Annotated[datetime | None, Query(description="Anomaly must end at or after this time.")] = None,
    end: Annotated[datetime | None, Query(description="Anomaly must start at or before this time.")] = None,
    sort: Annotated[str, Query(description="time | severity | score")] = "time",
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AnomalyPage:
    return service.anomalies(run_id, severity=severity, min_severity=min_severity, variable=variable,
                             method=method, anomaly_type=anomaly_type, start=start, end=end, sort=sort,
                             limit=limit, offset=offset)


@router.get("/anomaly-runs/{run_id}/statistics", response_model=AnomalyStatistics)
def anomaly_statistics(run_id: str, service: Service) -> AnomalyStatistics:
    return service.statistics(run_id)


@router.get("/anomaly-runs/{run_id}/evaluation", response_model=EvaluationReport)
def anomaly_evaluation(run_id: str, service: Service) -> EvaluationReport:
    """Per-method precision/recall/F1/FPR/latency and per-scenario recall (labels used for scoring only)."""
    return service.evaluation(run_id)
```


## `backend/app/api/routes/causal.py`

```python
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_causal_service
from app.causal.evaluation import CausalEvaluation
from app.causal.viz import GraphView
from app.schemas.causal import (
    CausalRunDetail,
    CausalRunList,
    CausalRunRequest,
    EdgeEvidence,
    EdgePage,
    RootCausePage,
    VariableRelations,
)
from app.services.causal_service import CausalService

router = APIRouter(tags=["causal"])
Service = Annotated[CausalService, Depends(get_causal_service)]


@router.post("/datasets/{dataset_id}/causal-runs", response_model=CausalRunDetail, status_code=201)
def run_causal(dataset_id: str, service: Service, request: CausalRunRequest | None = None) -> CausalRunDetail:
    """Discover the lagged causal graph on the clean baseline, rank root causes, optionally evaluate."""
    return service.run(dataset_id, request or CausalRunRequest())


@router.get("/datasets/{dataset_id}/causal-runs", response_model=CausalRunList)
def list_causal_runs(dataset_id: str, service: Service) -> CausalRunList:
    return service.list_runs(dataset_id)


@router.get("/causal-runs/{run_id}", response_model=CausalRunDetail)
def get_causal_run(run_id: str, service: Service) -> CausalRunDetail:
    return service.get_run(run_id)


@router.get("/causal-runs/{run_id}/graph", response_model=GraphView)
def causal_graph(
    run_id: str, service: Service,
    min_confidence: Annotated[float, Query(ge=0, le=1)] = 0.0,
    status: Annotated[str | None, Query(description="supported | tentative")] = None,
    variable: Annotated[list[str] | None, Query(description="Repeat to keep only these variables.")] = None,
    only_anomalous: Annotated[bool, Query()] = False,
    include_contemporaneous: Annotated[bool, Query()] = True,
    incident_id: Annotated[str | None, Query(max_length=40, description="Highlight this incident's root cause.")] = None,
    max_lag: Annotated[int | None, Query(ge=0, le=50)] = None,
) -> GraphView:
    """Frontend-ready graph JSON with root-cause / downstream highlighting and anomaly overlays."""
    return service.graph_view(run_id, min_confidence=min_confidence, status=status, variables=variable,
                              only_anomalous=only_anomalous, include_contemporaneous=include_contemporaneous,
                              incident_id=incident_id, max_lag=max_lag)


@router.get("/causal-runs/{run_id}/edges", response_model=EdgePage)
def causal_edges(
    run_id: str, service: Service,
    source: Annotated[str | None, Query(max_length=100)] = None,
    target: Annotated[str | None, Query(max_length=100)] = None,
    status: Annotated[str | None, Query(description="supported | tentative")] = None,
    min_confidence: Annotated[float, Query(ge=0, le=1)] = 0.0,
    lag: Annotated[int | None, Query(ge=0, le=50)] = None,
    contemporaneous: Annotated[bool | None, Query()] = None,
    sort: Annotated[str, Query(description="confidence | strength | lag")] = "confidence",
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EdgePage:
    return service.edges(run_id, source=source, target=target, status=status, min_confidence=min_confidence, lag=lag,
                         contemporaneous=contemporaneous, sort=sort, limit=limit, offset=offset)


@router.get("/causal-runs/{run_id}/edges/{source}/{target}", response_model=EdgeEvidence)
def causal_edge_evidence(run_id: str, source: str, target: str, service: Service) -> EdgeEvidence:
    """Evidence and confidence behind one edge, and the root-cause hypotheses that rely on it."""
    return service.edge_evidence(run_id, source, target)


@router.get("/causal-runs/{run_id}/root-causes", response_model=RootCausePage)
def root_causes(
    run_id: str, service: Service,
    incident_id: Annotated[str | None, Query(max_length=40)] = None,
    kind: Annotated[str | None, Query(description="failure | operating_condition_change | unexplained")] = None,
    min_confidence: Annotated[float, Query(ge=0, le=1)] = 0.0,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RootCausePage:
    return service.root_causes(run_id, incident_id=incident_id, kind=kind, min_confidence=min_confidence,
                               limit=limit, offset=offset)


@router.get("/causal-runs/{run_id}/variables/{variable}", response_model=VariableRelations)
def variable_relations(run_id: str, variable: str, service: Service) -> VariableRelations:
    """Parents, children, ancestors, descendants and root-cause involvement of one variable."""
    return service.variable(run_id, variable)


@router.get("/causal-runs/{run_id}/evaluation", response_model=CausalEvaluation)
def causal_evaluation(run_id: str, service: Service) -> CausalEvaluation:
    """Discovered graph and root-cause ranking vs the Phase 2 ground truth (scoring only)."""
    return service.evaluation(run_id)
```


## `backend/app/api/routes/dashboard.py`

```python
"""Dashboard summary endpoint: everything a dashboard needs for one run in one response."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_dashboard_service
from app.schemas.dashboard import Dashboard
from app.services.dashboard_service import DashboardService

router = APIRouter(tags=["dashboard"])
Service = Annotated[DashboardService, Depends(get_dashboard_service)]


@router.get("/causal-runs/{run_id}/dashboard", response_model=Dashboard)
def dashboard(run_id: str, service: Service, incident_id: Annotated[str | None, Query()] = None,
              include_optimization: Annotated[bool, Query()] = False,
              top_anomalies: Annotated[int, Query(ge=1, le=100)] = 10) -> Dashboard:
    """Overview, causal graph, anomaly monitoring, what-if inputs, optimization, explanation, and the pipeline status."""
    return service.build(run_id, incident_id, include_optimization, top_anomalies)
```


## `backend/app/api/routes/datasets.py`

```python
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from app.api.deps import get_dataset_service
from app.core.config import get_settings
from app.core.errors import BadRequestError, PayloadTooLargeError
from app.schemas.dataset import (
    DatasetDetail,
    DatasetList,
    GenerateRequest,
    GroundTruthOut,
    PreviewOut,
    StatisticsOut,
)
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/datasets", tags=["datasets"])
Service = Annotated[DatasetService, Depends(get_dataset_service)]


async def _read_limited(file: UploadFile, what: str) -> bytes:
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLargeError(f"The {what} file exceeds {get_settings().max_upload_mb} MB.")
    return data


@router.post("/generate", response_model=DatasetDetail, status_code=201)
def generate_dataset(request: GenerateRequest, service: Service) -> DatasetDetail:
    """Generate the synthetic industrial dataset (with ground truth) and process it."""
    return service.generate(request)


@router.post("/upload", response_model=DatasetDetail, status_code=201)
async def upload_dataset(
    service: Service,
    metrics_file: Annotated[UploadFile, File(description="CSV with a 'timestamp' column")],
    events_file: Annotated[UploadFile | None, File(description="Optional events CSV")] = None,
    name: Annotated[str, Form(max_length=200)] = "",
) -> DatasetDetail:
    metrics = await _read_limited(metrics_file, "metrics")
    events = await _read_limited(events_file, "events") if events_file is not None else None
    dataset_name = name.strip() or (metrics_file.filename or "").strip() or "Uploaded dataset"
    if not metrics:
        raise BadRequestError("The metrics file is empty.")
    return service.ingest_upload(dataset_name, metrics, events or None)


@router.get("", response_model=DatasetList)
def list_datasets(service: Service) -> DatasetList:
    return service.list_datasets()


@router.get("/{dataset_id}", response_model=DatasetDetail)
def get_dataset(dataset_id: str, service: Service) -> DatasetDetail:
    return service.get(dataset_id)


@router.get("/{dataset_id}/preview", response_model=PreviewOut)
def preview_dataset(
    dataset_id: str, service: Service,
    source: Annotated[str, Query(description="raw | processed | events | labels")] = "raw",
    rows: Annotated[int, Query(ge=1, le=500)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PreviewOut:
    return service.preview(dataset_id, source, rows, offset)


@router.get("/{dataset_id}/statistics", response_model=StatisticsOut)
def dataset_statistics(dataset_id: str, service: Service) -> StatisticsOut:
    return service.statistics(dataset_id)


@router.get("/{dataset_id}/ground-truth", response_model=GroundTruthOut)
def dataset_ground_truth(dataset_id: str, service: Service) -> GroundTruthOut:
    """Known causal graph and failure episodes (synthetic datasets only; for evaluation)."""
    return service.ground_truth(dataset_id)
```


## `backend/app/api/routes/health.py`

```python
from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
    )
```


## `backend/app/api/routes/interventions.py`

```python
"""Intervention engine & what-if simulation endpoints (Phase 5). All simulated values are model estimates."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_intervention_service
from app.schemas.intervention import (
    CompareRequest, ComparisonResult, ExplanationOut, OptimizationOut, OptimizeRequest, ScenarioCreate, ScenarioDetail,
    ScenarioList, SimulationDetail, SimulationList, WhatIfRequest, WhatIfResult)
from app.services.intervention_service import InterventionService

router = APIRouter(tags=["interventions"])
Service = Annotated[InterventionService, Depends(get_intervention_service)]


@router.post("/causal-runs/{run_id}/scenarios", response_model=ScenarioDetail, status_code=201)
def create_scenario(run_id: str, request: ScenarioCreate, service: Service) -> ScenarioDetail:
    """Define and validate a scenario (do-interventions on actuators) for a causal run."""
    return service.create_scenario(run_id, request)


@router.get("/causal-runs/{run_id}/scenarios", response_model=ScenarioList)
def list_scenarios(run_id: str, service: Service) -> ScenarioList:
    return service.list_scenarios(run_id)


@router.get("/scenarios/{scenario_id}", response_model=ScenarioDetail)
def get_scenario(scenario_id: str, service: Service) -> ScenarioDetail:
    return service.get_scenario(scenario_id)


@router.post("/scenarios/{scenario_id}/simulations", response_model=WhatIfResult, status_code=201)
def run_what_if(scenario_id: str, service: Service, request: WhatIfRequest | None = None) -> WhatIfResult:
    """What-if: simulate the scenario with the do-operator and compare with the no-intervention forecast."""
    return service.what_if(scenario_id, request or WhatIfRequest())


@router.post("/causal-runs/{run_id}/comparisons", response_model=ComparisonResult, status_code=201)
def compare(run_id: str, request: CompareRequest, service: Service) -> ComparisonResult:
    """Compare no intervention, scenarios A/B, their combination and the optimized option."""
    return service.compare(run_id, request)


@router.post("/causal-runs/{run_id}/optimizations", response_model=OptimizationOut, status_code=201)
def run_optimization(run_id: str, service: Service, request: OptimizeRequest | None = None) -> OptimizationOut:
    """Find the smallest effective, safe, low-cost intervention (or explain why none exists)."""
    return service.optimize(run_id, request or OptimizeRequest())


@router.get("/causal-runs/{run_id}/simulations", response_model=SimulationList)
def simulation_history(run_id: str, service: Service, kind: str | None = Query(None, description="whatif | comparison | optimization"),
                       limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)) -> SimulationList:
    return service.history(run_id, kind=kind, limit=limit, offset=offset)


@router.get("/simulations/{simulation_id}", response_model=SimulationDetail)
def get_simulation(simulation_id: str, service: Service) -> SimulationDetail:
    return service.get_simulation(simulation_id)


@router.get("/simulations/{simulation_id}/explanation", response_model=ExplanationOut)
def get_explanation(simulation_id: str, service: Service) -> ExplanationOut:
    return service.explanation(simulation_id)
```


## `backend/app/api/routes/reliability.py`

```python
"""Reliability endpoints (Phase 6): sensor diagnostics and confidence assessments. Scores are evidence indices, not probabilities."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_reliability_service
from app.reliability.confidence import RunReliability
from app.reliability.recommendation import RecommendationReliability
from app.reliability.sensors import SensorDiagnostics
from app.schemas.reliability import RecommendationAssessRequest
from app.services.reliability_service import ReliabilityService

router = APIRouter(tags=["reliability"])
Service = Annotated[ReliabilityService, Depends(get_reliability_service)]


@router.get("/causal-runs/{run_id}/sensor-diagnostics", response_model=SensorDiagnostics)
def sensor_diagnostics(run_id: str, service: Service) -> SensorDiagnostics:
    """Frozen/missing/spike/drift/shift findings and the propagation check (physical change vs sensor fault)."""
    return service.sensor_diagnostics(run_id)


@router.get("/causal-runs/{run_id}/reliability", response_model=RunReliability)
def run_reliability(run_id: str, service: Service, incident_id: Annotated[str | None, Query()] = None) -> RunReliability:
    """Separate confidence for data quality, anomaly detection, causal structure and the root-cause hypothesis."""
    return service.run_reliability(run_id, incident_id)


@router.post("/causal-runs/{run_id}/reliability/recommendation", response_model=RecommendationReliability)
def recommendation_reliability(run_id: str, request: RecommendationAssessRequest, service: Service) -> RecommendationReliability:
    """Confidence in intervention predictions and in the optimizer's recommendation (or a given scenario)."""
    return service.recommendation(run_id, request)
```


## `backend/app/causal/baseline.py`

```python
"""Selection of the clean baseline rows used to fit causal models (label-free)."""

import numpy as np
import pandas as pd

from app.anomaly.results import Anomaly


def baseline_mask(index: pd.DatetimeIndex, anomalies: list[Anomaly], out_of_context: np.ndarray | None,
                  pad_steps: int) -> np.ndarray:
    """True for rows that are neither inside (padded) Phase 3 anomaly episodes nor out of operating context.

    Uses only Phase 3 outputs, never labels or ground truth.
    """
    mask = np.ones(len(index), dtype=bool)
    for a in anomalies:
        lo = int(index.searchsorted(pd.Timestamp(a.onset_at)))
        hi = int(index.searchsorted(pd.Timestamp(a.end_at)))
        mask[max(0, lo - pad_steps): hi + pad_steps + 1] = False
    if out_of_context is not None:
        mask &= ~np.asarray(out_of_context, dtype=bool)
    return mask
```


## `backend/app/causal/baselines.py`

```python
"""Naive comparison methods (not used for root-cause ranking): correlation threshold and pairwise Granger.

They exist to show *why* conditioning matters: both over-connect chains and shared drivers.
"""

import math

import numpy as np
import pandas as pd

from app.causal.config import CausalConfig
from app.causal.graph import CausalEdge


def _edge(src: str, tgt: str, lag: int, strength: float, p: float, method: str, direction: str = "directed") -> dict:
    return {"source": src, "target": tgt, "lag": lag, "strength": round(strength, 4), "p_value": p,
            "method": method, "direction": direction}


def correlation_baseline(frame: pd.DataFrame, baseline: np.ndarray, threshold: float = 0.6) -> list[dict]:
    """Undirected edge for every pair with |Pearson r| >= threshold (the classic 'correlation = link' view)."""
    sub = frame[baseline].dropna()
    corr = sub.corr().to_numpy()
    names = list(sub.columns)
    return [_edge(names[i], names[j], 0, abs(corr[i, j]), 0.0, "correlation", "undirected")
            for i in range(len(names)) for j in range(i + 1, len(names)) if abs(corr[i, j]) >= threshold]


def _chi2_sf(x: float, k: int) -> float:
    """Wilson-Hilferty approximation of the chi-square survival function (adequate for large samples)."""
    if x <= 0:
        return 1.0
    z = ((x / k) ** (1 / 3) - (1 - 2 / (9 * k))) / math.sqrt(2 / (9 * k))
    return 0.5 * math.erfc(z / math.sqrt(2))


def granger_baseline(frame: pd.DataFrame, baseline: np.ndarray, cfg: CausalConfig | None = None) -> list[dict]:
    """Pairwise Granger test: does adding lags of X reduce the error of predicting Y from its own lags?"""
    cfg = cfg or CausalConfig()
    L = cfg.max_lag
    names = list(frame.columns)
    data = frame.to_numpy(dtype=float)
    ok_row = baseline & ~np.isnan(data).any(axis=1)
    n = len(data)
    rows = np.arange(L, n)
    rows = rows[np.all([ok_row[rows - l] for l in range(L + 1)], axis=0)]
    exo = set(cfg.exogenous)
    edges = []
    for j, y_name in enumerate(names):
        if y_name in exo:
            continue
        y = data[rows, j]
        own = np.column_stack([data[rows - l, j] for l in range(1, L + 1)] + [np.ones(len(rows))])
        rss0 = float(np.sum((y - own @ np.linalg.lstsq(own, y, rcond=None)[0]) ** 2))
        for i, x_name in enumerate(names):
            if i == j:
                continue
            full = np.column_stack([own] + [data[rows - l, i] for l in range(1, L + 1)])
            beta = np.linalg.lstsq(full, y, rcond=None)[0]
            rss1 = float(np.sum((y - full @ beta) ** 2))
            chi = len(rows) * (rss0 - rss1) / max(rss1, 1e-12)
            p = _chi2_sf(chi, L)
            if p < cfg.alpha_mci:
                coefs = beta[-L:]
                lag = int(np.argmax(np.abs(coefs)) + 1)
                edges.append(_edge(x_name, y_name, lag, float(np.max(np.abs(coefs))), p, "granger"))
    return edges


def edges_to_dicts(edges: list[CausalEdge]) -> list[dict]:
    return [{"source": e.source, "target": e.target, "lag": e.lag, "strength": e.strength, "p_value": e.p_value,
             "method": e.method, "direction": e.direction} for e in edges]
```


## `backend/app/causal/config.py`

```python
"""Configuration for causal discovery and root-cause ranking (all knobs validated, all defaults documented)."""

from pydantic import BaseModel, Field, field_validator, model_validator


class RootCauseWeights(BaseModel):
    """Weights of the transparent root-cause score; they are normalised to sum to 1."""

    mechanism_shift: float = Field(0.5, ge=0)
    onset_precedence: float = Field(0.2, ge=0)
    downstream_coverage: float = Field(0.3, ge=0)

    @model_validator(mode="after")
    def _positive_total(self) -> "RootCauseWeights":
        if self.mechanism_shift + self.onset_precedence + self.downstream_coverage <= 0:
            raise ValueError("At least one root-cause weight must be positive.")
        return self

    def normalised(self) -> tuple[float, float, float]:
        t = self.mechanism_shift + self.onset_precedence + self.downstream_coverage
        return self.mechanism_shift / t, self.onset_precedence / t, self.downstream_coverage / t


class CausalConfig(BaseModel):
    # --- data selection -------------------------------------------------------------------
    variables: list[str] | None = Field(None, description="Subset of metric columns; default: all.")
    baseline_pad_steps: int = Field(120, ge=0, description="Rows around each Phase 3 anomaly excluded from fitting.")
    min_baseline_rows: int = Field(400, ge=100, description="Minimum clean rows needed to attempt discovery.")
    max_baseline_rows: int | None = Field(None, ge=100, description="Optional cap (earliest rows are kept).")
    # --- domain knowledge (separate from learned structure; never the ground truth) ----------
    exogenous: list[str] = Field(default_factory=lambda: ["load_setpoint_pct", "ambient_temp_c"],
                                 description="Plant inputs: may cause others, may not be caused by sensors.")
    forbidden_edges: list[tuple[str, str]] = Field(default_factory=list, description="(source, target) pairs to exclude.")
    # --- discovery -----------------------------------------------------------------------------
    max_lag: int = Field(3, ge=1, le=10)
    include_contemporaneous: bool = True
    alpha_screen: float = Field(0.2, gt=0, lt=1, description="Liberal significance level for PC1 screening.")
    alpha_mci: float = Field(0.001, gt=0, lt=1, description="Significance level for the final conditional test.")
    screen_strength: float = Field(0.03, ge=0, lt=1, description="PC1 also drops candidates whose |partial correlation| is below this.")
    min_strength: float = Field(0.05, ge=0, lt=1, description="Minimum |partial correlation| to keep an edge.")
    max_conditioning: int = Field(4, ge=0, le=8)
    ridge: float = Field(1e-6, gt=0)
    # --- confidence ----------------------------------------------------------------------------
    n_bootstrap: int = Field(30, ge=0, le=300)
    block_length: int = Field(100, ge=5)
    supported_confidence: float = Field(0.7, gt=0, le=1)
    tentative_confidence: float = Field(0.4, ge=0, le=1)
    seed: int = 42
    # --- root cause ----------------------------------------------------------------------------
    incident_gap_steps: int = Field(120, ge=1, description="Anomalies closer than this are merged into one incident.")
    min_incident_steps: int = Field(5, ge=1, description="Incidents spanning fewer rows are treated as transient glitches, not failures.")
    min_incident_severity: str = Field("MEDIUM", description="Anomalies below this severity are ignored.")
    min_shift_z: float = Field(1.5, ge=0, description="A candidate root cause must deviate at least this many robust SD from what its discovered causes predict (75th percentile over its anomaly window).")
    shift_saturation: float = Field(8.0, gt=0, description="Residual |z| at which the mechanism-shift score reaches 1.")
    onset_tolerance_steps: int = Field(10, ge=0)
    weights: RootCauseWeights = Field(default_factory=RootCauseWeights)
    min_candidate_score: float = Field(0.15, ge=0, le=1)
    top_k: int = Field(5, ge=1, le=20)

    @field_validator("min_incident_severity")
    @classmethod
    def _sev(cls, v: str) -> str:
        v = v.upper()
        if v not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
            raise ValueError("min_incident_severity must be LOW, MEDIUM, HIGH or CRITICAL.")
        return v

    @model_validator(mode="after")
    def _check(self) -> "CausalConfig":
        if self.tentative_confidence > self.supported_confidence:
            raise ValueError("tentative_confidence must not exceed supported_confidence.")
        if self.variables is not None and len(set(self.variables)) < 3:
            raise ValueError("At least 3 distinct variables are needed for causal discovery.")
        return self
```


## `backend/app/causal/discovery.py`

```python
"""Observational causal discovery for lagged industrial time series: PCMCI-lite.

Plain-language idea: for every sensor, find which *earlier* values of other sensors still help predict it
after the other candidates are accounted for. Time order gives the direction, conditioning removes links that
are only caused by a shared driver, and a block bootstrap says how stable each link is.

Steps (numpy only):
1. Lag-expand the data: columns are (variable, lag) for lags 0..2L, using trailing values only.
2. PC1 screening: per target, start with all lagged candidates and drop those conditionally independent of the
   target given the strongest remaining candidates (Fisher-z test on partial correlation).
3. MCI: re-test each surviving link given the target's other parents AND the source's own parents (shifted back
   by the lag). This removes spurious links caused by autocorrelation and shared drivers.
4. Lag-0 links cannot be oriented from time, so they are reported as undirected and never 'supported'.
5. Block bootstrap (blocks of whole rows keep autocorrelation) gives edge confidence.
"""

import logging
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.causal.config import CausalConfig
from app.causal.graph import ASSUMPTIONS, CausalEdge, CausalGraph, CausalNode, LagEvidence
from app.data.variables import VARIABLE_BY_NAME

logger = logging.getLogger(__name__)
METHOD = "pcmci_lite"


class DiscoveryError(ValueError):
    """Raised for requests that cannot be satisfied (too little clean data, unknown variables, ...)."""


@dataclass(frozen=True)
class _Link:
    source: int
    target: int
    lag: int
    r: float
    p: float


def fisher_p(r: float, n: int, k: int) -> float:
    """Two-sided p-value of a partial correlation r given k conditioning variables."""
    dof = n - k - 3
    if dof < 1:
        return 1.0
    r = max(min(r, 0.999999), -0.999999)
    z = 0.5 * math.log((1 + r) / (1 - r)) * math.sqrt(dof)
    return math.erfc(abs(z) / math.sqrt(2))


class _Expanded:
    """Correlation matrix of the lag-expanded data. Column index = lag * p + variable."""

    def __init__(self, data: np.ndarray, valid_rows: np.ndarray, max_lag: int, ridge: float) -> None:
        self.p = data.shape[1]
        self.span = 2 * max_lag
        self.ridge = ridge
        cols = [data[self.span - lag: len(data) - lag] for lag in range(self.span + 1)]
        self.matrix = np.hstack(cols)  # row t' <-> time t = t' + span
        ok = np.all(np.stack([valid_rows[self.span - lag: len(data) - lag] for lag in range(self.span + 1)]), axis=0)
        self.matrix = self.matrix[ok]
        self.n = len(self.matrix)

    def idx(self, var: int, lag: int) -> int:
        return lag * self.p + var

    def corr(self, rows: np.ndarray | None = None) -> np.ndarray:
        m = self.matrix if rows is None else self.matrix[rows]
        c = np.corrcoef(m, rowvar=False)
        return np.nan_to_num(c)


def _pcorr(R: np.ndarray, a: int, b: int, cond: list[int], ridge: float) -> float:
    idx = [a, b] + cond
    sub = R[np.ix_(idx, idx)] + ridge * np.eye(len(idx))
    try:
        P = np.linalg.inv(sub)
    except np.linalg.LinAlgError:
        P = np.linalg.pinv(sub)
    d = P[0, 0] * P[1, 1]
    return float(-P[0, 1] / math.sqrt(d)) if d > 0 else 0.0


def _allowed_sources(j: int, names: list[str], cfg: CausalConfig, exo: set[int]) -> bool:
    return j not in exo  # plant inputs have no learned parents


def _run(R: np.ndarray, ex: _Expanded, names: list[str], exo: set[int], forbidden: set[tuple[int, int]],
         cfg: CausalConfig) -> tuple[list[_Link], dict[int, list[tuple[int, int]]]]:
    p, L, n = ex.p, cfg.max_lag, ex.n
    # ---- step 2: PC1 parent screening (self lags are always candidates: they absorb autocorrelation)
    parents: dict[int, list[tuple[int, int]]] = {}
    for j in range(p):
        target = ex.idx(j, 0)
        if j in exo:
            cands = [(j, lag) for lag in range(1, L + 1)]  # exogenous: own memory only, never reported
        else:
            cands = [(i, lag) for lag in range(1, L + 1) for i in range(p) if (i, j) not in forbidden or i == j]
        pa = list(cands)
        s = 0
        while s <= cfg.max_conditioning and len(pa) > s:
            strength = {c: abs(R[target, ex.idx(*c)]) for c in pa}
            for c in sorted(pa, key=lambda c: strength[c]):
                others = sorted((o for o in pa if o != c), key=lambda o: -strength[o])[:s]
                r = _pcorr(R, target, ex.idx(*c), [ex.idx(*o) for o in others], cfg.ridge)
                if fisher_p(r, n, s) > cfg.alpha_screen or abs(r) < cfg.screen_strength:
                    pa.remove(c)
            s += 1
        parents[j] = pa
    # ---- step 3: MCI test of every surviving link
    links: list[_Link] = []
    for j in range(p):
        if j in exo:
            continue
        target = ex.idx(j, 0)
        for (i, lag) in parents[j]:
            if i == j:
                continue  # autoregressive memory, not a graph edge
            cond = {ex.idx(*o) for o in parents[j] if o != (i, lag)}
            for (k, l2) in parents[i]:
                if l2 + lag <= ex.span:
                    cond.add(ex.idx(k, l2 + lag))
            cond.discard(ex.idx(i, lag))
            cond.discard(target)
            cl = sorted(cond)
            r = _pcorr(R, target, ex.idx(i, lag), cl, cfg.ridge)
            links.append(_Link(i, j, lag, r, fisher_p(r, n, len(cl))))
    # ---- lag 0: only candidates that survive after conditioning on both ends' lagged parents
    if cfg.include_contemporaneous:
        for j in range(p):
            if j in exo:
                continue
            for i in range(p):
                if i == j or (i, j) in forbidden:
                    continue
                cond = {ex.idx(*o) for o in parents[j]} | {ex.idx(*o) for o in parents[i]}
                cond.discard(ex.idx(i, 0))
                cond.discard(ex.idx(j, 0))
                cl = sorted(cond)
                r = _pcorr(R, ex.idx(j, 0), ex.idx(i, 0), cl, cfg.ridge)
                links.append(_Link(i, j, 0, r, fisher_p(r, n, len(cl))))
    keep = [lk for lk in links if lk.p < cfg.alpha_mci and abs(lk.r) >= cfg.min_strength]
    return keep, parents


def _pair_edges(links: list[_Link]) -> dict[tuple[int, int], list[_Link]]:
    """Group links per (source, target). Lag-0 links are folded to an unordered pair."""
    out: dict[tuple[int, int], list[_Link]] = {}
    for lk in links:
        key = (lk.source, lk.target) if lk.lag > 0 else tuple(sorted((lk.source, lk.target)))
        out.setdefault(key, []).append(lk)
    return out


def _block_rows(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    block = min(block, n)
    starts = rng.integers(0, n - block + 1, size=math.ceil(n / block))
    return np.concatenate([np.arange(s, s + block) for s in starts])[:n]


def discover(frame: pd.DataFrame, baseline: np.ndarray | pd.Series, cfg: CausalConfig | None = None) -> CausalGraph:
    """Discover a lagged causal graph on the baseline rows of `frame`. Labels and ground truth are not inputs."""
    cfg = cfg or CausalConfig()
    names = list(cfg.variables) if cfg.variables else list(frame.columns)
    missing = [v for v in names if v not in frame.columns]
    if missing:
        raise DiscoveryError(f"Unknown variables: {missing}. Available: {list(frame.columns)}.")
    unknown_exo = [v for v in cfg.exogenous if v not in names]
    exo = {names.index(v) for v in cfg.exogenous if v in names}
    for a, b in cfg.forbidden_edges:
        if a not in names or b not in names:
            raise DiscoveryError(f"forbidden_edges refers to unknown variables: ({a}, {b}).")
    forbidden = {(names.index(a), names.index(b)) for a, b in cfg.forbidden_edges}

    data = frame[names].to_numpy(dtype=float)
    mask = np.asarray(baseline, dtype=bool)
    if len(mask) != len(data):
        raise DiscoveryError("Baseline mask must have one entry per row.")
    if cfg.max_baseline_rows:
        keep_idx = np.flatnonzero(mask)[: cfg.max_baseline_rows]
        mask = np.zeros_like(mask)
        mask[keep_idx] = True
    valid = mask & ~np.isnan(data).any(axis=1)
    n_clean = int(valid.sum())
    if n_clean < cfg.min_baseline_rows:
        raise DiscoveryError(
            f"Only {n_clean} clean baseline rows are available (minimum {cfg.min_baseline_rows}). "
            "Use a longer dataset or relax baseline_pad_steps.")
    # standardise with baseline statistics only
    mu, sd = np.nanmean(data[valid], axis=0), np.nanstd(data[valid], axis=0)
    if np.any(sd < 1e-12):
        raise DiscoveryError(f"Constant (zero-variance) variables in the baseline: "
                             f"{[names[i] for i in np.flatnonzero(sd < 1e-12)]}.")
    z = np.where(np.isnan(data), 0.0, (data - mu) / sd)
    ex = _Expanded(z, valid, cfg.max_lag, cfg.ridge)
    if ex.n < cfg.min_baseline_rows:
        raise DiscoveryError(f"Only {ex.n} usable lag-expanded rows (minimum {cfg.min_baseline_rows}); "
                             "the clean baseline is too fragmented.")
    R = ex.corr()
    links, parents = _run(R, ex, names, exo, forbidden, cfg)
    pairs = _pair_edges(links)

    # ---- block bootstrap -> confidence
    presence: dict[tuple[int, int], int] = {k: 0 for k in pairs}
    lag_hits: dict[tuple[int, int], int] = {k: 0 for k in pairs}
    dominant = {k: max(v, key=lambda lk: abs(lk.r)).lag for k, v in pairs.items()}
    if cfg.n_bootstrap > 0:
        rng = np.random.default_rng(cfg.seed)
        for _ in range(cfg.n_bootstrap):
            rows = _block_rows(ex.n, cfg.block_length, rng)
            b_links, _ = _run(ex.corr(rows), _with_n(ex, len(rows)), names, exo, forbidden, cfg)
            b_pairs = _pair_edges(b_links)
            for k in pairs:
                if k in b_pairs:
                    presence[k] += 1
                    if max(b_pairs[k], key=lambda lk: abs(lk.r)).lag == dominant[k]:
                        lag_hits[k] += 1

    edges: list[CausalEdge] = []
    for key, lks in pairs.items():
        best = max(lks, key=lambda lk: abs(lk.r))
        contemporaneous = best.lag == 0
        conf = presence[key] / cfg.n_bootstrap if cfg.n_bootstrap else 0.0
        lag_conf = lag_hits[key] / presence[key] if presence[key] else 0.0
        if cfg.n_bootstrap and conf < cfg.tentative_confidence:
            continue  # unstable link: not reported as an edge at all
        src, tgt = (best.source, best.target)
        status = "supported" if (conf >= cfg.supported_confidence and not contemporaneous) else "tentative"
        if not cfg.n_bootstrap:
            status = "tentative"  # without resampling nothing can be called supported
        evidence = [
            f"Partial correlation {best.r:+.2f} at lag {best.lag} (p={best.p:.2g}) after conditioning on the "
            f"target's other parents and the source's own parents.",
            (f"Appeared in {presence[key]} of {cfg.n_bootstrap} block-bootstrap resamples."
             if cfg.n_bootstrap else "Bootstrap disabled: no stability evidence."),
        ]
        if contemporaneous:
            evidence.append("Same-time link: time order cannot orient it, so it is reported as undirected and tentative.")
        else:
            evidence.append(f"The source value {best.lag} step(s) earlier helps predict the target: temporal precedence.")
        if names[src] in cfg.exogenous:
            evidence.append("Domain knowledge: the source is a plant input, consistent with it being a cause.")
        edges.append(CausalEdge(
            id=f"{names[src]}->{names[tgt]}" if not contemporaneous else f"{names[min(src, tgt)]}--{names[max(src, tgt)]}",
            source=names[src], target=names[tgt], direction="undirected" if contemporaneous else "directed",
            lag=best.lag, contemporaneous=contemporaneous, sign="+" if best.r >= 0 else "-",
            strength=round(abs(best.r), 4), partial_correlation=round(best.r, 4), p_value=float(best.p),
            confidence=round(conf, 3), lag_confidence=round(lag_conf, 3), status=status, method=METHOD,
            other_lags=[LagEvidence(lag=lk.lag, partial_correlation=round(lk.r, 4), p_value=float(lk.p))
                        for lk in sorted(lks, key=lambda lk: -abs(lk.r)) if lk is not best],
            evidence=evidence))
    edges.sort(key=lambda e: (-e.confidence, -e.strength, e.id))

    ac = {v: float(np.corrcoef(z[valid][1:, i], z[valid][:-1, i])[0, 1]) for i, v in enumerate(names)}
    n_par, n_ch = {v: 0 for v in names}, {v: 0 for v in names}
    for e in edges:
        n_ch[e.source] += 1
        n_par[e.target] += 1
    nodes = []
    for v in names:
        spec = VARIABLE_BY_NAME.get(v)
        nodes.append(CausalNode(id=v, label=spec.description if spec else v, unit=spec.unit if spec else "",
                                role=spec.role if spec else "", component=spec.component if spec else "",
                                exogenous=v in cfg.exogenous, autocorrelation=round(ac[v], 3),
                                n_parents=n_par[v], n_children=n_ch[v]))
    warnings: list[str] = []
    if unknown_exo:
        warnings.append(f"Exogenous variables not in the analysed set were ignored: {unknown_exo}.")
    if ex.n < 1500:
        warnings.append(f"Only {ex.n} baseline rows: edges are less reliable and weak links may be missed.")
    if any(e.contemporaneous for e in edges):
        warnings.append("Some same-time (lag 0) links were found; they are undirected and need domain review.")
    return CausalGraph(method=METHOD, nodes=nodes, edges=edges, n_baseline_rows=ex.n,
                       parameters={k: v for k, v in cfg.model_dump().items()
                                   if k in {"max_lag", "alpha_screen", "alpha_mci", "min_strength", "max_conditioning",
                                            "n_bootstrap", "block_length", "include_contemporaneous", "seed",
                                            "supported_confidence", "tentative_confidence", "exogenous"}},
                       assumptions=ASSUMPTIONS, warnings=warnings)


def _with_n(ex: _Expanded, n: int) -> _Expanded:
    """Shallow copy of the expanded design carrying the resample size (same size as the original)."""
    clone = object.__new__(_Expanded)
    clone.__dict__.update(ex.__dict__)
    clone.n = n
    return clone
```


## `backend/app/causal/evaluation.py`

```python
"""Evaluation of the discovered graph and root-cause ranking against the Phase 2 ground truth.

This module is the only place the ground truth is read. It runs after inference, takes plain dicts, and nothing
in `discovery.py` / `rootcause.py` imports it, so the truth cannot leak into inference.
"""

from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.causal import baselines
from app.causal.config import CausalConfig
from app.causal.graph import CausalGraph
from app.causal.rootcause import RootCauseReport

LIMITATIONS = [
    "The data is synthetic, linear and Gaussian, which is close to the assumptions of the discovery method; "
    "real plants will score lower.",
    "Truth edges with small effects relative to noise (e.g. motor_rpm -> sensors that are mostly driven by the same "
    "slow load) cannot be separated from the load -> rpm chain in normal operation; some are missed.",
    "Edges via a slowly varying input are lag-ambiguous: several lags carry nearly the same information, so lag "
    "accuracy is lower than skeleton accuracy.",
    "Only 5 fault episodes per dataset: root-cause metrics are noisy; use several seeds.",
    "Defaults (min_strength, screening) were tuned on seeds 42, 7 and 2024; use held-out seeds for unbiased numbers.",
    "Observational data cannot rule out hidden common causes. A latent fault that shifts two sensors looks like "
    "two independent root causes.",
    "Ground-truth root causes are latent fault nodes; they are scored through the observed sensors they act on "
    "(their direct effects), because latent nodes are never observed.",
]


class GraphMetrics(BaseModel):
    method: str
    n_edges: int
    n_true_edges: int
    skeleton_precision: float
    skeleton_recall: float
    skeleton_f1: float
    directed_precision: float
    directed_recall: float
    directed_f1: float
    shd: int
    direction_accuracy: float | None = None
    lag_accuracy: float | None = None
    lag_within_one: float | None = None
    false_edges: list[str]
    missed_edges: list[str]
    wrong_direction: list[str]


class RankedEpisode(BaseModel):
    episode_id: int | str
    name: str
    true_roots: list[str]
    incident_id: str | None
    ranked: list[str]
    reciprocal_rank: float
    top1_hit: bool
    top3_hit: bool
    fault_recall_at_3: float
    baseline_most_anomalous_rank: int | None
    baseline_earliest_onset_rank: int | None


class RootCauseMetrics(BaseModel):
    n_episodes: int
    episodes_with_incident: int
    top1_accuracy: float
    top3_accuracy: float
    mean_reciprocal_rank: float
    mean_fault_recall_at_3: float
    baseline_most_anomalous_top1: float
    baseline_earliest_onset_top1: float
    baseline_most_anomalous_mrr: float
    baseline_earliest_onset_mrr: float
    hypothesis_precision: float
    baseline_list_precision: float
    false_incidents: int
    per_episode: list[RankedEpisode]


class CausalEvaluation(BaseModel):
    graphs: list[GraphMetrics]
    root_cause: RootCauseMetrics | None
    limitations: list[str] = LIMITATIONS


def truth_edges(ground_truth: dict[str, Any], variables: list[str]) -> list[dict[str, Any]]:
    """Observed-to-observed physical edges only (fault and measurement edges involve latent nodes)."""
    vs = set(variables)
    return [e for e in ground_truth["edges"]
            if e["type"] == "physical" and e["source"] in vs and e["target"] in vs]


def graph_metrics(found: list[dict], truth: list[dict], method: str) -> GraphMetrics:
    t_dir = {(e["source"], e["target"]): e["lag"] for e in truth}
    t_skel = {frozenset(k) for k in t_dir}
    f_skel: dict[frozenset, list[dict]] = {}
    for e in found:
        f_skel.setdefault(frozenset((e["source"], e["target"])), []).append(e)
    tp_skel = [k for k in f_skel if k in t_skel]
    directed_hits, wrong_dir, lag_pairs = [], [], []
    for k in tp_skel:
        for e in f_skel[k]:
            if e["direction"] == "undirected":
                continue
            if (e["source"], e["target"]) in t_dir:
                directed_hits.append(e)
                lag_pairs.append((e["lag"], t_dir[(e["source"], e["target"])]))
            else:
                wrong_dir.append(f"{e['source']}->{e['target']}")
    n_f, n_t = len(f_skel), len(t_skel)
    sp = len(tp_skel) / n_f if n_f else 0.0
    sr = len(tp_skel) / n_t if n_t else 0.0
    dh = {(e["source"], e["target"]) for e in directed_hits}
    n_f_dir = sum(1 for e in found if e["direction"] != "undirected")
    dp = len(dh) / n_f_dir if n_f_dir else 0.0
    dr = len(dh) / len(t_dir) if t_dir else 0.0
    f1 = lambda p, r: 2 * p * r / (p + r) if p + r else 0.0
    extra = n_f - len(tp_skel)
    missing = n_t - len(tp_skel)
    # undirected matched skeleton edges count as half-wrong in SHD (orientation unresolved)
    und = sum(1 for k in tp_skel if all(e["direction"] == "undirected" for e in f_skel[k]))
    shd = extra + missing + len({frozenset((a.split("->")[0], a.split("->")[1])) for a in wrong_dir}) + und
    pairs = len(directed_hits) + len(wrong_dir)
    return GraphMetrics(
        method=method, n_edges=len(found), n_true_edges=len(t_dir), skeleton_precision=round(sp, 3),
        skeleton_recall=round(sr, 3), skeleton_f1=round(f1(sp, sr), 3), directed_precision=round(dp, 3),
        directed_recall=round(dr, 3), directed_f1=round(f1(dp, dr), 3), shd=int(shd),
        direction_accuracy=round(len(directed_hits) / pairs, 3) if pairs else None,
        lag_accuracy=round(float(np.mean([a == b for a, b in lag_pairs])), 3) if lag_pairs else None,
        lag_within_one=round(float(np.mean([abs(a - b) <= 1 for a, b in lag_pairs])), 3) if lag_pairs else None,
        false_edges=sorted("--".join(sorted(k)) for k in f_skel if k not in t_skel),
        missed_edges=sorted(f"{a}->{b}" for (a, b) in t_dir if frozenset((a, b)) not in f_skel),
        wrong_direction=sorted(wrong_dir))


def root_cause_metrics(report: RootCauseReport, ground_truth: dict[str, Any], anomalies_by_incident: dict[str, dict],
                       observed: list[str]) -> RootCauseMetrics:
    """Match incidents to ground-truth episodes by time overlap, then score the ranking."""
    obs = set(observed)
    per: list[RankedEpisode] = []
    used: set[str] = set()
    for ep in ground_truth["episodes"]:
        if not ep["faults"]:
            continue  # fault-free episodes (maintenance only) are checked through `false_incidents`
        e_start, e_end = pd.Timestamp(ep["start"]), pd.Timestamp(ep["maintenance_start"])
        faults = [{x for x in f["direct_effects"] if x in obs} for f in ep["faults"]]
        roots = sorted(set().union(*faults)) if faults else []
        best, best_ov = None, pd.Timedelta(0)
        for inc in report.incidents:
            ov = min(pd.Timestamp(inc.end), e_end) - max(pd.Timestamp(inc.start), e_start)
            if ov > best_ov:
                best, best_ov = inc, ov
        if best is None:
            per.append(RankedEpisode(episode_id=ep["episode_id"], name=ep["name"], true_roots=roots, incident_id=None,
                                     ranked=[], reciprocal_rank=0.0, top1_hit=False, top3_hit=False,
                                     fault_recall_at_3=0.0, baseline_most_anomalous_rank=None,
                                     baseline_earliest_onset_rank=None))
            continue
        used.add(best.id)
        ranked = [h.root_variable for h in best.hypotheses]
        rr = next((1.0 / (i + 1) for i, v in enumerate(ranked) if v in roots), 0.0)
        top3 = set(ranked[:3])
        rec3 = float(np.mean([bool(f & top3) for f in faults])) if faults else 0.0
        info = anomalies_by_incident.get(best.id, {})
        per.append(RankedEpisode(
            episode_id=ep["episode_id"], name=ep["name"], true_roots=roots, incident_id=best.id, ranked=ranked,
            reciprocal_rank=round(rr, 3), top1_hit=bool(ranked and ranked[0] in roots),
            top3_hit=bool(top3 & set(roots)), fault_recall_at_3=round(rec3, 3),
            baseline_most_anomalous_rank=_rank(info.get("by_peak", []), roots),
            baseline_earliest_onset_rank=_rank(info.get("by_onset", []), roots)))
    hit = [p for p in per if p.incident_id]
    n = len(per) or 1

    def mrr(key: str) -> float:
        return float(np.mean([1.0 / getattr(p, key) if getattr(p, key) else 0.0 for p in per])) if per else 0.0

    return RootCauseMetrics(
        n_episodes=len(per), episodes_with_incident=len(hit),
        top1_accuracy=round(sum(p.top1_hit for p in per) / n, 3), top3_accuracy=round(sum(p.top3_hit for p in per) / n, 3),
        mean_reciprocal_rank=round(float(np.mean([p.reciprocal_rank for p in per])) if per else 0.0, 3),
        mean_fault_recall_at_3=round(float(np.mean([p.fault_recall_at_3 for p in per])) if per else 0.0, 3),
        baseline_most_anomalous_top1=round(sum(p.baseline_most_anomalous_rank == 1 for p in per) / n, 3),
        baseline_earliest_onset_top1=round(sum(p.baseline_earliest_onset_rank == 1 for p in per) / n, 3),
        baseline_most_anomalous_mrr=round(mrr("baseline_most_anomalous_rank"), 3),
        baseline_earliest_onset_mrr=round(mrr("baseline_earliest_onset_rank"), 3),
        hypothesis_precision=round(_precision(per, report, "hyp"), 3),
        baseline_list_precision=round(_precision(per, report, "base"), 3),
        false_incidents=len([i for i in report.incidents if i.id not in used and i.kind == "failure"]), per_episode=per)


def _precision(per: list[RankedEpisode], report: RootCauseReport, which: str) -> float:
    """Share of listed candidates that are true roots: our hypotheses vs 'every anomalous sensor is a candidate'."""
    by_id = {i.id: i for i in report.incidents}
    vals = []
    for p in per:
        inc = by_id.get(p.incident_id or "")
        if not inc:
            continue
        listed = [h.root_variable for h in inc.hypotheses] if which == "hyp" else list(inc.anomalous_variables)
        if listed:
            vals.append(sum(v in p.true_roots for v in listed) / len(listed))
    return float(np.mean(vals)) if vals else 0.0


def _rank(ordered: list[str], roots: list[str]) -> int | None:
    for i, v in enumerate(ordered):
        if v in roots:
            return i + 1
    return None


def naive_rankings(anomalies, index: pd.DatetimeIndex, report: RootCauseReport) -> dict[str, dict]:
    """Baseline rankings computed from the same anomalies: 'most anomalous sensor' and 'earliest onset'."""
    out: dict[str, dict] = {}
    for inc in report.incidents:
        lo, hi = pd.Timestamp(inc.start), pd.Timestamp(inc.end)
        mine = [a for a in anomalies if a.variable in inc.anomalous_variables
                and pd.Timestamp(a.end_at) >= lo and pd.Timestamp(a.onset_at) <= hi]
        peak: dict[str, float] = {}
        first: dict[str, pd.Timestamp] = {}
        for a in mine:
            peak[a.variable] = max(peak.get(a.variable, 0.0), a.score / a.threshold if a.threshold else a.score)
            t = pd.Timestamp(a.onset_at)
            first[a.variable] = min(first.get(a.variable, t), t)
        out[inc.id] = {"by_peak": sorted(peak, key=lambda v: -peak[v]), "by_onset": sorted(first, key=lambda v: first[v])}
    return out


def evaluate_all(frame: pd.DataFrame, mask: np.ndarray, graph: CausalGraph, roots: RootCauseReport, anomalies: list,
                 truth: dict[str, Any], cfg: CausalConfig) -> CausalEvaluation:
    """Score the graph (vs two naive baselines) and the root-cause ranking against the ground truth."""
    names = [n.id for n in graph.nodes]
    te = truth_edges(truth, names)
    supported = [e for e in graph.edges if e.status == "supported"]
    graphs = [graph_metrics(baselines.edges_to_dicts(graph.edges), te, "pcmci_lite"),
              graph_metrics(baselines.edges_to_dicts(supported), te, "pcmci_lite (supported only)"),
              graph_metrics(baselines.granger_baseline(frame, mask, cfg), te, "granger (pairwise baseline)"),
              graph_metrics(baselines.correlation_baseline(frame, mask), te, "correlation >= 0.6 (baseline)")]
    naive = naive_rankings(anomalies, pd.DatetimeIndex(frame.index), roots)
    return CausalEvaluation(graphs=graphs, root_cause=root_cause_metrics(roots, truth, naive, names))


def to_markdown(ev: CausalEvaluation) -> str:
    lines = ["| Method | Edges | Skel P | Skel R | Skel F1 | Dir F1 | SHD | Dir acc | Lag acc | Lag ±1 |", "|---|---|---|---|---|---|---|---|---|---|"]
    fmt = lambda x: "-" if x is None else f"{x:.2f}"
    for g in ev.graphs:
        lines.append(f"| {g.method} | {g.n_edges} | {g.skeleton_precision:.2f} | {g.skeleton_recall:.2f} | {g.skeleton_f1:.2f} | "
                     f"{g.directed_f1:.2f} | {g.shd} | {fmt(g.direction_accuracy)} | {fmt(g.lag_accuracy)} | {fmt(g.lag_within_one)} |")
    if ev.root_cause:
        r = ev.root_cause
        lines += ["", "| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |", "|---|---|---|---|---|",
                  f"| This engine | {r.top1_accuracy:.2f} | {r.top3_accuracy:.2f} | {r.mean_reciprocal_rank:.2f} | {r.hypothesis_precision:.2f} |",
                  f"| Most anomalous sensor | {r.baseline_most_anomalous_top1:.2f} | - | {r.baseline_most_anomalous_mrr:.2f} | {r.baseline_list_precision:.2f} |",
                  f"| Earliest onset | {r.baseline_earliest_onset_top1:.2f} | - | {r.baseline_earliest_onset_mrr:.2f} | {r.baseline_list_precision:.2f} |",
                  "", f"Episodes with a matching incident: {r.episodes_with_incident}/{r.n_episodes}; false incidents: {r.false_incidents}.", "",
                  "| Episode | True roots | Ranked | RR |", "|---|---|---|---|"]
        for p in r.per_episode:
            lines.append(f"| {p.name} | {', '.join(p.true_roots)} | {', '.join(p.ranked[:4]) or '-'} | {p.reciprocal_rank:.2f} |")
    return "\n".join(lines)
```


## `backend/app/causal/graph.py`

```python
"""Causal graph representation (learned structure only; domain knowledge and ground truth live elsewhere)."""

from typing import Any

from pydantic import BaseModel, Field

CAUSAL_CLAIM = ("Hypothesis under the stated assumptions (no hidden confounders, approximate linearity, "
                "stable mechanisms); not a proven causal effect.")


class LagEvidence(BaseModel):
    lag: int
    partial_correlation: float
    p_value: float


class CausalEdge(BaseModel):
    id: str
    source: str
    target: str
    direction: str = Field("directed", description="'directed' (cause precedes effect) or 'undirected' (lag 0, unresolved).")
    lag: int = Field(description="Dominant lag in sampling steps (0 = contemporaneous).")
    contemporaneous: bool
    sign: str = Field(description="'+' or '-' (sign of the partial correlation).")
    strength: float = Field(description="|partial correlation| at the dominant lag, given the other parents.")
    partial_correlation: float
    p_value: float
    confidence: float = Field(description="Block-bootstrap frequency of the edge (0-1). 0 if bootstrap was disabled.")
    lag_confidence: float = Field(description="Bootstrap frequency of the same dominant lag, among resamples with the edge.")
    status: str = Field(description="'supported' | 'tentative'. Neither means proven; see causal_claim.")
    method: str = "pcmci_lite"
    other_lags: list[LagEvidence] = []
    evidence: list[str]
    causal_claim: str = CAUSAL_CLAIM


class CausalNode(BaseModel):
    id: str
    label: str
    unit: str = ""
    role: str = ""
    component: str = ""
    exogenous: bool = False
    autocorrelation: float | None = None
    n_parents: int = 0
    n_children: int = 0


class CausalGraph(BaseModel):
    method: str
    nodes: list[CausalNode]
    edges: list[CausalEdge]
    n_baseline_rows: int
    parameters: dict[str, Any]
    assumptions: list[str]
    warnings: list[str] = []


ASSUMPTIONS = [
    "Causal sufficiency: no important unobserved common causes of the observed sensors.",
    "Causal Markov and faithfulness hold approximately (no exact cancellation of effects).",
    "Mechanisms are stable and approximately linear during the clean baseline period.",
    "The lag window covers the true delays and the sampling rate resolves them.",
    "Sensor noise is independent across sensors; noisy sensors blur lag estimates and may add weak links.",
    "Plant inputs (exogenous list) are not caused by the sensors. This is domain knowledge, not learned.",
]
```


## `backend/app/causal/rootcause.py`

```python
"""Root-cause hypothesis ranking from the discovered graph and Phase 3 anomalies.

Plain-language idea: the root cause is not the sensor that moved most; it is the sensor whose *behaviour given
its causes* changed. A downstream effect moves a lot, but its value is still what its (anomalous) parents predict.

Score of a candidate variable v in one incident (all components in 0..1, weights configurable):
  mechanism_shift     how far v is from what its discovered parents predict (robust residual z, with an
                      extrapolation penalty, saturating at `shift_saturation`)
  onset_precedence    v started deviating no later than the anomalous variables it is said to drive, and no
                      anomalous ancestor started clearly earlier
  downstream_coverage share of the other anomalous variables reachable from v along discovered edges
Confidence = score x (0.6 + 0.4 x stability) x (0.7 + 0.3 x margin): stability is the mean bootstrap
confidence of the edges from v to the anomalies it explains; margin is the lead over the next candidate.
It is a ranking confidence, NOT a probability. The ground-truth graph and labels are never inputs.
"""

import logging
import math
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.anomaly.results import Anomaly, Severity
from app.causal.config import CausalConfig
from app.causal.graph import CausalEdge, CausalGraph
from app.data.variables import VARIABLE_BY_NAME

logger = logging.getLogger(__name__)


class SupportingAnomaly(BaseModel):
    id: int
    method: str
    variable: str
    anomaly_type: str
    severity: str
    onset_at: datetime
    end_at: datetime


class DownstreamEffect(BaseModel):
    variable: str
    path: list[str]
    total_lag_steps: int
    path_confidence: float
    onset_at: datetime | None = None
    onset_lag_steps: int | None = None
    temporally_consistent: bool | None = None


class Alternative(BaseModel):
    variable: str
    score: float
    note: str


class RootCauseHypothesis(BaseModel):
    rank: int
    root_variable: str
    label: str
    score: float
    confidence: float
    components: dict[str, float]
    mechanism_shift_z: float | None = None
    onset_at: datetime | None = None
    supporting_anomalies: list[SupportingAnomaly]
    downstream: list[DownstreamEffect]
    temporal_evidence: list[str]
    graph_evidence: list[str]
    explanation: str
    alternatives: list[Alternative]
    uncertainty: list[str]


class Incident(BaseModel):
    id: str
    start: datetime
    end: datetime
    anomalous_variables: list[str]
    n_anomalies: int
    max_severity: str
    multivariate_anomaly_ids: list[int] = []
    kind: str = "failure"  # 'failure' | 'operating_condition_change' | 'unexplained' | 'transient'
    explained_variables: list[str] = []
    hypotheses: list[RootCauseHypothesis]
    note: str | None = None


class RootCauseReport(BaseModel):
    incidents: list[Incident]
    weights: dict[str, float]
    method_note: str
    skipped_anomalies: int = 0


METHOD_NOTE = ("Hypotheses are ranked by a transparent score (mechanism shift, onset precedence, downstream "
               "coverage). They are consistent-with-the-evidence explanations under the graph's assumptions, "
               "not proven causes; Phase 5 (interventions) is where they could be verified.")


# ----------------------------------------------------------------------------------------- mechanism models
@dataclass
class _Mechanism:
    variable: str
    parents: list[tuple[str, int]]
    cols: list[tuple[str, int]] = field(default_factory=list)
    mean: np.ndarray | None = None
    scale: np.ndarray | None = None
    coef: np.ndarray | None = None
    intercept: float = 0.0
    sigma: float = 1.0
    precision: np.ndarray | None = None
    n_eff: float = 5.0

    def _design(self, frame: pd.DataFrame) -> np.ndarray:
        if not self.cols:
            return np.zeros((len(frame), 0))
        return np.column_stack([frame[name].shift(lag).to_numpy(dtype=float) for name, lag in self.cols])

    def fit(self, frame: pd.DataFrame, baseline: np.ndarray, ridge: float = 1.0) -> "_Mechanism":
        cols: list[tuple[str, int]] = []
        for name, lag in self.parents:
            for l in ({0} if lag == 0 else {max(1, lag - 1), lag, lag + 1}):
                if (name, l) not in cols:
                    cols.append((name, l))
        self.cols = cols
        X, y = self._design(frame), frame[self.variable].to_numpy(dtype=float)
        ok = baseline & ~np.isnan(y) & ~np.isnan(X).any(axis=1)
        if ok.sum() < 50:
            raise ValueError(f"Too few clean baseline rows to fit the mechanism of {self.variable}.")
        idx = np.flatnonzero(ok)
        if cols:
            self.mean, self.scale = X[idx].mean(0), X[idx].std(0) + 1e-9
            Z = (X[idx] - self.mean) / self.scale
            A = Z.T @ Z + ridge * len(idx) * 1e-3 * np.eye(Z.shape[1])
            self.intercept = float(y[idx].mean())
            self.coef = np.linalg.solve(A, Z.T @ (y[idx] - self.intercept))
            res = y[idx] - self.intercept - Z @ self.coef
            cov = np.cov(Z, rowvar=False).reshape(Z.shape[1], Z.shape[1]) + 1e-6 * np.eye(Z.shape[1])
            self.precision = np.linalg.inv(cov)
            lag1 = [abs(np.corrcoef(Z[1:, k], Z[:-1, k])[0, 1]) for k in range(Z.shape[1])]
            rho = float(np.clip(np.nan_to_num(max(lag1)), 0, 0.995))
        else:
            self.intercept = float(y[idx].mean())
            res = y[idx] - self.intercept
            rho = float(np.clip(np.nan_to_num(abs(np.corrcoef(y[idx][1:], y[idx][:-1])[0, 1])), 0, 0.995))
        self.n_eff = max(5.0, len(idx) * (1 - rho) / (1 + rho))
        sig = lambda r: 1.4826 * float(np.median(np.abs(r - np.median(r)))) + 1e-12
        cut = int(len(res) * 0.6)
        self.sigma = max(sig(res), sig(res[cut:]) if len(res) - cut >= 30 else 0.0)
        return self

    def residual_z(self, frame: pd.DataFrame) -> np.ndarray:
        y = frame[self.variable].to_numpy(dtype=float)
        X = self._design(frame)
        if self.cols:
            Z = (X - self.mean) / self.scale
            pred = self.intercept + Z @ self.coef
            d2 = np.einsum("ij,jk,ik->i", Z, self.precision, Z)
            infl = np.sqrt(1.0 + d2 / self.n_eff)
        else:
            pred, infl = np.full(len(y), self.intercept), np.ones(len(y))
        return (y - pred) / self.sigma / infl


# ---------------------------------------------------------------------------------------------- incidents
@dataclass
class _VarEpisode:
    variable: str
    onset: int
    end: int
    peak_ratio: float
    anomalies: list[Anomaly]


def _episodes(anoms: list[Anomaly], index: pd.DatetimeIndex, merge_gap: int = 5) -> list[_VarEpisode]:
    def row(ts: datetime) -> int:
        return int(min(max(index.searchsorted(pd.Timestamp(ts)), 0), len(index) - 1))

    by_var: dict[str, list[Anomaly]] = {}
    for a in anoms:
        by_var.setdefault(a.variable, []).append(a)
    out: list[_VarEpisode] = []
    for var, items in by_var.items():
        items = sorted(items, key=lambda a: a.onset_at)
        cur: _VarEpisode | None = None
        for a in items:
            o, e = row(a.onset_at), row(a.end_at)
            ratio = a.score / a.threshold if a.threshold else a.score
            if cur and o <= cur.end + merge_gap:
                cur.end, cur.peak_ratio = max(cur.end, e), max(cur.peak_ratio, ratio)
                cur.onset = min(cur.onset, o)
                cur.anomalies.append(a)
            else:
                if cur:
                    out.append(cur)
                cur = _VarEpisode(var, o, e, ratio, [a])
        if cur:
            out.append(cur)
    return out


def _cluster(eps: list[_VarEpisode], gap: int) -> list[list[_VarEpisode]]:
    clusters: list[list[_VarEpisode]] = []
    end = -10**9
    for ep in sorted(eps, key=lambda e: e.onset):
        if clusters and ep.onset <= end + gap:
            clusters[-1].append(ep)
            end = max(end, ep.end)
        else:
            clusters.append([ep])
            end = ep.end
    return clusters


# ------------------------------------------------------------------------------------------------ graph
def _adjacency(graph: CausalGraph, min_conf: float) -> dict[str, list[CausalEdge]]:
    adj: dict[str, list[CausalEdge]] = {}
    for e in graph.edges:
        if e.direction == "directed" and e.confidence >= min_conf:
            adj.setdefault(e.source, []).append(e)
    return adj


def _paths(adj: dict[str, list[CausalEdge]], start: str) -> dict[str, list[CausalEdge]]:
    """Shortest directed path (list of edges) from start to every reachable node."""
    found: dict[str, list[CausalEdge]] = {}
    q = deque([(start, [])])
    seen = {start}
    while q:
        node, path = q.popleft()
        for e in adj.get(node, []):
            if e.target not in seen:
                seen.add(e.target)
                found[e.target] = path + [e]
                q.append((e.target, path + [e]))
    return found


def _label(v: str) -> str:
    spec = VARIABLE_BY_NAME.get(v)
    return spec.description if spec else v


# ----------------------------------------------------------------------------------------------- ranking
def rank_root_causes(frame: pd.DataFrame, graph: CausalGraph, anomalies: list[Anomaly], baseline: np.ndarray,
                     cfg: CausalConfig | None = None) -> RootCauseReport:
    """Rank root-cause hypotheses per incident. No labels or ground truth are accepted."""
    cfg = cfg or CausalConfig()
    index = pd.DatetimeIndex(frame.index)
    min_rank = Severity(cfg.min_incident_severity).rank
    usable = [a for a in anomalies if a.variable in graph_nodes(graph) and a.severity.rank >= min_rank]
    multivariate = [a for a in anomalies if a.variable == "multivariate" and a.severity.rank >= min_rank]
    skipped = len(anomalies) - len(usable) - len(multivariate)
    w_s, w_p, w_g = cfg.weights.normalised()
    adj = _adjacency(graph, cfg.tentative_confidence)
    parents: dict[str, list[tuple[str, int]]] = {}
    for e in graph.edges:
        if e.direction == "directed" and e.confidence >= cfg.tentative_confidence:
            parents.setdefault(e.target, []).append((e.source, e.lag))
    models: dict[str, _Mechanism] = {}
    incidents: list[Incident] = []

    def model(v: str) -> _Mechanism:
        if v not in models:
            models[v] = _Mechanism(v, parents.get(v, [])).fit(frame, baseline)
        return models[v]

    for n, cluster in enumerate(_cluster(_episodes(usable, index), cfg.incident_gap_steps), start=1):
        start, end = min(e.onset for e in cluster), max(e.end for e in cluster)
        transient = (end - start + 1) < cfg.min_incident_steps
        variables = sorted({e.variable for e in cluster})
        onset = {v: min(e.onset for e in cluster if e.variable == v) for v in variables}
        ep_of = {v: [e for e in cluster if e.variable == v] for v in variables}
        mv_ids = [a.id for a in multivariate
                  if index.searchsorted(pd.Timestamp(a.onset_at)) <= end and index.searchsorted(pd.Timestamp(a.end_at)) >= start]
        scored: list[dict] = []
        for v in variables:
            try:
                z = model(v).residual_z(frame)
            except ValueError as exc:
                logger.warning("Skipping %s: %s", v, exc)
                continue
            seg = np.concatenate([z[e.onset: e.end + 1] for e in ep_of[v]])
            seg = seg[~np.isnan(seg)]
            shift = float(np.percentile(np.abs(seg), 75)) if len(seg) else 0.0
            signed = float(np.median(seg)) if len(seg) else 0.0
            S = min(1.0, shift / cfg.shift_saturation)
            paths = _paths(adj, v)
            desc = {d: p for d, p in paths.items() if d in variables}
            anc = [a for a in variables if a != v and v in _paths(adj, a)]
            early_anc = [a for a in anc if onset[a] < onset[v] - cfg.onset_tolerance_steps]
            consistent = [d for d in desc if onset[d] >= onset[v] - cfg.onset_tolerance_steps]
            P = (len(consistent) / len(desc)) if desc else 0.5
            if early_anc:
                P = min(P, 0.2)
            G = (len(desc) / (len(variables) - 1)) if len(variables) > 1 else 0.5
            stab = float(np.mean([np.prod([e.confidence for e in p]) for p in desc.values()])) if desc else 1.0
            score = w_s * S + w_p * P + w_g * G
            scored.append(dict(v=v, S=S, P=P, G=G, shift=shift, signed=signed, score=score, stab=stab, desc=desc,
                               early_anc=early_anc, consistent=consistent))
        exo = set(cfg.exogenous)
        if transient:
            scored = []  # isolated spikes are measurement glitches, not failures
        eligible = [s for s in scored if s["shift"] >= cfg.min_shift_z and not (s["v"] in exo and not s["desc"])]
        explained = sorted(s["v"] for s in scored if s not in eligible)
        scored = sorted(eligible, key=lambda d: (-d["score"], -d["shift"], d["v"]))
        scored = [s for s in scored if s["score"] >= cfg.min_candidate_score]
        hyps: list[RootCauseHypothesis] = []
        for rank, s in enumerate(scored[: cfg.top_k], start=1):
            nxt = scored[rank]["score"] if rank < len(scored) else 0.0
            margin = min(1.0, max(0.0, (s["score"] - nxt) / 0.2))
            conf = float(np.clip(s["score"] * (0.6 + 0.4 * s["stab"]) * (0.7 + 0.3 * margin), 0, 1))
            hyps.append(_hypothesis(rank, s, scored, ep_of, onset, index, cfg, conf, graph, adj, variables))
        incidents.append(Incident(
            id=f"incident_{n}", start=index[start].to_pydatetime(), end=index[end].to_pydatetime(),
            anomalous_variables=variables, n_anomalies=sum(len(e.anomalies) for e in cluster),
            max_severity=max((a.severity for e in cluster for a in e.anomalies), key=lambda s: s.rank).value,
            multivariate_anomaly_ids=mv_ids, hypotheses=hyps, explained_variables=explained,
            kind="failure" if hyps else ("transient" if transient else "operating_condition_change" if all(v in exo for v in variables) else "unexplained"),
            note=None if hyps else ("Spike lasting fewer than min_incident_steps rows: treated as a transient glitch, not a failure." if transient else "Only plant inputs deviated and nothing downstream responded: treated as an operating-condition "
                                    "change (e.g. planned shutdown), not a failure." if all(v in exo for v in variables) else
                                    "No variable deviates from what its discovered causes predict by more than min_shift_z; "
                                    "the anomalies look fully explained by upstream variables or by graph gaps. No hypothesis is offered.")))
    return RootCauseReport(incidents=incidents, weights={"mechanism_shift": w_s, "onset_precedence": w_p,
                                                         "downstream_coverage": w_g},
                           method_note=METHOD_NOTE, skipped_anomalies=skipped)


def graph_nodes(graph: CausalGraph) -> set[str]:
    return {n.id for n in graph.nodes}


def _hypothesis(rank: int, s: dict, scored: list[dict], ep_of: dict, onset: dict, index: pd.DatetimeIndex,
                cfg: CausalConfig, conf: float, graph: CausalGraph, adj: dict, variables: list[str]) -> RootCauseHypothesis:
    v = s["v"]
    ts = lambda r: index[r].to_pydatetime()
    supporting = [SupportingAnomaly(id=a.id, method=a.method, variable=a.variable, anomaly_type=a.anomaly_type.value,
                                    severity=a.severity.value, onset_at=a.onset_at, end_at=a.end_at)
                  for e in ep_of[v] for a in e.anomalies]
    downstream = []
    for d, path in sorted(s["desc"].items(), key=lambda kv: onset[kv[0]]):
        lag = sum(e.lag for e in path)
        delta = onset[d] - onset[v]
        downstream.append(DownstreamEffect(
            variable=d, path=[v] + [e.target for e in path], total_lag_steps=lag,
            path_confidence=round(float(np.prod([e.confidence for e in path])), 3), onset_at=ts(onset[d]),
            onset_lag_steps=int(delta), temporally_consistent=bool(delta >= -cfg.onset_tolerance_steps)))
    temporal = [f"{v} began deviating at {ts(onset[v]).isoformat()}."]
    for d in downstream:
        temporal.append(f"{d.variable} began {d.onset_lag_steps:+d} steps relative to {v} "
                        f"(graph path implies about +{d.total_lag_steps} steps): "
                        f"{'consistent' if d.temporally_consistent else 'INCONSISTENT'} with {v} acting first.")
    for a in s["early_anc"]:
        temporal.append(f"Upstream variable {a} started {onset[v] - onset[a]} steps earlier, so {v} may be an effect of it.")
    graph_ev = [f"{e.source} -> {e.target} (lag {e.lag}, confidence {e.confidence:.2f}, {e.status})"
                for d in s["desc"].values() for e in d]
    if not graph_ev:
        graph_ev = ["No discovered outgoing edge reaches another anomalous variable in this incident."]
    shift_txt = (f"{abs(s['signed']):.1f} robust SD {'above' if s['signed'] > 0 else 'below'} what its discovered causes predict"
                 if s["shift"] >= 3 else "close to what its discovered causes predict")
    expl = (f"{_label(v)} is hypothesised as a root cause (score {s['score']:.2f}, confidence {conf:.2f}). "
            f"During the incident it was {shift_txt}; "
            + (f"{len(s['desc'])} of the other {len(variables) - 1} anomalous variables are downstream of it in the discovered graph. "
               if len(variables) > 1 else "it was the only anomalous variable. ")
            + "This is consistent with, not proof of, a causal role.")
    alts = []
    for o in scored:
        if o["v"] == v or o["score"] < s["score"] - 0.15:
            continue
        note = ("also shows an unexplained mechanism shift" if o["S"] >= 0.5 else "scores similarly")
        if o["v"] not in s["desc"] and v not in o["desc"]:
            note += "; no discovered path links it to this candidate, so both may share an unobserved cause"
        alts.append(Alternative(variable=o["v"], score=round(o["score"], 3), note=note))
    unc: list[str] = []
    if not s["desc"] and len(variables) > 1:
        unc.append("It explains no other anomaly through the graph; it could be a leaf effect or a sensor/measurement issue.")
    if not s["desc"] and len(variables) == 1:
        unc.append("Only one variable deviated and no physical knock-on effects were seen: a sensor fault is as likely as a process fault.")
    if s["S"] < 0.4:
        unc.append("Its own mechanism shift is small; it ranks high mainly through its position in the graph.")
    if any(a["note"].find("share an unobserved cause") >= 0 for a in [x.model_dump() for x in alts]):
        unc.append("Several candidates deviate independently; a hidden common cause cannot be excluded.")
    if s["stab"] < 0.7:
        unc.append("Some graph edges supporting this hypothesis were unstable under resampling.")
    return RootCauseHypothesis(
        rank=rank, root_variable=v, label=_label(v), score=round(s["score"], 3), confidence=round(conf, 3),
        components={"mechanism_shift": round(s["S"], 3), "onset_precedence": round(s["P"], 3),
                    "downstream_coverage": round(s["G"], 3)},
        mechanism_shift_z=round(s["signed"], 2), onset_at=ts(onset[v]), supporting_anomalies=supporting,
        downstream=downstream, temporal_evidence=temporal, graph_evidence=graph_ev, explanation=expl,
        alternatives=alts, uncertainty=unc)
```


## `backend/app/causal/run.py`

```python
"""Command line: generate synthetic data, run Phase 3 + causal discovery + root-cause ranking, evaluate.

    python -m app.causal.run --seed 1001 2002 3003 --out-dir ../evaluation

Runs fully in memory. The ground truth is used only for the final scoring.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import DiscoveryError, discover
from app.causal.evaluation import CausalEvaluation, evaluate_all, to_markdown
from app.causal.rootcause import rank_root_causes
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import run_pipeline

GRAPH_METHODS = ["pcmci_lite", "pcmci_lite (supported only)", "granger (pairwise baseline)", "correlation >= 0.6 (baseline)"]


def evaluate_seed(seed: int, n_steps: int, cfg: CausalConfig) -> CausalEvaluation:
    data = generate(GeneratorConfig(seed=seed, n_steps=n_steps))
    clean = run_pipeline(data.metrics_raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS).clean
    engine = AnomalyEngine(AnomalyConfig(seed=seed))
    engine.fit(clean)
    run = engine.run(clean, None)
    mask = baseline_mask(pd.DatetimeIndex(clean.index), run.report.anomalies, np.asarray(run.guard), cfg.baseline_pad_steps)
    graph = discover(clean, mask, cfg)
    roots = rank_root_causes(clean, graph, run.report.anomalies, mask, cfg)
    return evaluate_all(clean, mask, graph, roots, run.report.anomalies, data.ground_truth, cfg)


def summarise(evals: dict[int, CausalEvaluation], note: str) -> str:
    def stat(vals: list[float], d: int = 2) -> str:
        vals = [v for v in vals if v is not None]
        return "-" if not vals else f"{np.mean(vals):.{d}f} [{np.min(vals):.{d}f} - {np.max(vals):.{d}f}]"

    lines = [f"# Causal summary over {len(evals)} seeds ({', '.join(map(str, evals))})", "", note, "",
             "Mean [min - max].", "", "| Graph method | Edges | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction acc | Lag acc | Lag +-1 |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for m in GRAPH_METHODS:
        g = [next(x for x in e.graphs if x.method == m) for e in evals.values()]
        lines.append(f"| {m} | {stat([x.n_edges for x in g], 1)} | {stat([x.skeleton_precision for x in g])} | "
                     f"{stat([x.skeleton_recall for x in g])} | {stat([x.skeleton_f1 for x in g])} | {stat([x.directed_f1 for x in g])} | "
                     f"{stat([x.shd for x in g], 1)} | {stat([x.direction_accuracy for x in g])} | {stat([x.lag_accuracy for x in g])} | "
                     f"{stat([x.lag_within_one for x in g])} |")
    r = [e.root_cause for e in evals.values() if e.root_cause]
    lines += ["", "| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |", "|---|---|---|---|---|",
              f"| This engine | {stat([x.top1_accuracy for x in r])} | {stat([x.top3_accuracy for x in r])} | "
              f"{stat([x.mean_reciprocal_rank for x in r])} | {stat([x.hypothesis_precision for x in r])} |",
              f"| Most anomalous sensor | {stat([x.baseline_most_anomalous_top1 for x in r])} | - | "
              f"{stat([x.baseline_most_anomalous_mrr for x in r])} | {stat([x.baseline_list_precision for x in r])} |",
              f"| Earliest onset | {stat([x.baseline_earliest_onset_top1 for x in r])} | - | "
              f"{stat([x.baseline_earliest_onset_mrr for x in r])} | {stat([x.baseline_list_precision for x in r])} |",
              "", f"Fault-group recall@3: {stat([x.mean_fault_recall_at_3 for x in r])}. "
              f"False failure incidents per dataset: {stat([x.false_incidents for x in r], 1)}."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate causal discovery and root-cause ranking on synthetic data.")
    ap.add_argument("--seed", type=int, nargs="+", default=[42])
    ap.add_argument("--n-steps", type=int, default=10_000)
    ap.add_argument("--bootstrap", type=int, default=30)
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--note", default="", help="Text shown under the summary title (e.g. which seeds were tuned on).")
    args = ap.parse_args(argv)
    cfg = CausalConfig(n_bootstrap=args.bootstrap)
    evals: dict[int, CausalEvaluation] = {}
    for seed in args.seed:
        try:
            ev = evaluate_seed(seed, args.n_steps, cfg)
        except (DiscoveryError, ValueError) as exc:
            print(f"error (seed {seed}): {exc}", file=sys.stderr)
            return 2
        evals[seed] = ev
        text = f"# Causal discovery evaluation (seed {seed}, {args.n_steps} steps)\n\n" + to_markdown(ev) + "\n"
        print(text)
        if args.out_dir:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            (args.out_dir / f"causal_report_seed{seed}.md").write_text(text, encoding="utf-8")
    if len(evals) > 1:
        summary = summarise(evals, args.note)
        print(summary)
        if args.out_dir:
            (args.out_dir / f"causal_summary_{len(evals)}seeds_{min(evals)}-{max(evals)}.md").write_text(summary, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```


## `backend/app/causal/viz.py`

```python
"""Frontend-ready graph JSON: nodes, edges, root-cause highlighting, downstream impact, anomaly overlays, filters."""

from typing import Any

from pydantic import BaseModel

from app.causal.graph import CausalEdge, CausalNode
from app.causal.rootcause import Incident


class NodeView(BaseModel):
    id: str
    label: str
    unit: str
    role: str
    component: str
    exogenous: bool
    anomaly: dict[str, Any]
    root_cause: dict[str, Any] | None
    downstream_impact: bool
    explained_effect: bool


class EdgeView(BaseModel):
    id: str
    source: str
    target: str
    direction: str
    lag: int
    contemporaneous: bool
    sign: str
    weight: float
    confidence: float
    status: str
    style: str  # 'solid' | 'dashed' (tentative) | 'dotted' (undirected)
    on_root_path: bool
    evidence: list[str]


class GraphView(BaseModel):
    run_id: str
    nodes: list[NodeView]
    edges: list[EdgeView]
    filters: dict[str, Any]
    selected_incident: str | None
    legend: dict[str, str]
    n_edges_total: int
    n_edges_shown: int


LEGEND = {
    "solid": "supported edge (stable under resampling)",
    "dashed": "tentative edge (less stable; treat with caution)",
    "dotted": "undirected same-time link (cannot be oriented from time order)",
    "root_cause": "hypothesised root cause (ranked, not proven)",
    "downstream_impact": "downstream of a hypothesised root cause in the discovered graph",
    "explained_effect": "anomalous, but consistent with what its discovered causes predict",
}


def build_view(run_id: str, nodes: list[CausalNode], edges: list[CausalEdge], incidents: list[Incident],
               overlay: dict[str, dict[str, Any]], *, min_confidence: float, status: str | None,
               variables: list[str] | None, only_anomalous: bool, include_contemporaneous: bool,
               incident_id: str | None, max_lag: int | None) -> GraphView:
    chosen = [i for i in incidents if incident_id is None or i.id == incident_id]
    roots: dict[str, dict[str, Any]] = {}
    impacted: set[str] = set()
    root_edges: set[tuple[str, str]] = set()
    explained: set[str] = set()
    for inc in chosen:
        explained |= set(inc.explained_variables)
        for h in inc.hypotheses[:1]:  # highlight the leading hypothesis of each incident
            roots.setdefault(h.root_variable, {"incident_id": inc.id, "rank": h.rank, "confidence": h.confidence,
                                              "score": h.score})
            for d in h.downstream:
                impacted.add(d.variable)
                root_edges |= {(a, b) for a, b in zip(d.path, d.path[1:])}
    anomalous = {v for v, o in overlay.items() if o.get("count", 0) > 0}
    shown: list[CausalEdge] = []
    for e in edges:
        if e.confidence < min_confidence or (status and e.status != status):
            continue
        if e.contemporaneous and not include_contemporaneous:
            continue
        if max_lag is not None and e.lag > max_lag:
            continue
        if variables and not (e.source in variables and e.target in variables):
            continue
        if only_anomalous and not (e.source in anomalous and e.target in anomalous):
            continue
        shown.append(e)
    keep = set(variables) if variables else {n.id for n in nodes}
    if only_anomalous:
        keep &= anomalous
    node_views = [
        NodeView(id=n.id, label=n.label, unit=n.unit, role=n.role, component=n.component, exogenous=n.exogenous,
                 anomaly=overlay.get(n.id, {"status": "normal", "count": 0, "max_severity": None, "incident_ids": []}),
                 root_cause=roots.get(n.id), downstream_impact=n.id in impacted and n.id not in roots,
                 explained_effect=n.id in explained and n.id not in roots)
        for n in nodes if n.id in keep]
    edge_views = [
        EdgeView(id=e.id, source=e.source, target=e.target, direction=e.direction, lag=e.lag,
                 contemporaneous=e.contemporaneous, sign=e.sign, weight=e.strength, confidence=e.confidence,
                 status=e.status, style="dotted" if e.contemporaneous else ("solid" if e.status == "supported" else "dashed"),
                 on_root_path=(e.source, e.target) in root_edges, evidence=e.evidence)
        for e in shown]
    return GraphView(
        run_id=run_id, nodes=node_views, edges=edge_views, selected_incident=incident_id, legend=LEGEND,
        filters={"min_confidence": min_confidence, "status": status, "variables": variables,
                 "only_anomalous": only_anomalous, "include_contemporaneous": include_contemporaneous,
                 "max_lag": max_lag},
        n_edges_total=len(edges), n_edges_shown=len(edge_views))
```


## `backend/app/core/config.py`

```python
"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed settings. Values come from the environment or backend/.env."""

    app_name: str = "NeuroRoute"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    # Comma-separated list of allowed origins; parsed by `cors_origins_list`.
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Phase 2: data layer
    data_dir: Path = BACKEND_DIR / "datasets"
    database_url: str = ""  # empty -> SQLite file under <data_dir>/metadata
    max_upload_mb: int = 25

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'metadata' / 'neuroroute.db').as_posix()}"

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```


## `backend/app/core/errors.py`

```python
"""Application errors mapped to the shared ErrorResponse envelope."""

from typing import Any


class AppError(Exception):
    status_code = 500
    error = "app_error"

    def __init__(self, message: str, *, detail: str | None = None,
                 issues: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail
        self.issues = issues


class BadRequestError(AppError):
    status_code = 400
    error = "bad_request"


class NotFoundError(AppError):
    status_code = 404
    error = "not_found"


class PayloadTooLargeError(AppError):
    status_code = 413
    error = "payload_too_large"


class ValidationFailedError(AppError):
    status_code = 422
    error = "validation_failed"
```


## `backend/app/core/logging_config.py`

```python
"""Standard-library logging setup."""

import logging

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def configure_logging(debug: bool = False) -> None:
    """Configure root logging: timestamp, level, logger name, message."""
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format=LOG_FORMAT,
        force=True,
    )
```


## `backend/app/data/generate.py`

```python
"""One-command dataset generation.

    python -m app.data.generate --seed 42 --n-steps 10000

Generates the synthetic industrial dataset, runs the preprocessing pipeline,
stores raw/processed/metadata files and registers it in the database.
"""

import argparse
import json

from app.api.deps import get_dataset_service
from app.core.logging_config import configure_logging
from app.data.generators.faults import SCENARIO_NAMES
from app.schemas.dataset import GenerateRequest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the NeuroRoute synthetic industrial dataset.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-steps", type=int, default=10_000)
    parser.add_argument("--step-seconds", type=int, default=60)
    parser.add_argument("--name", default=None)
    parser.add_argument("--scenarios", nargs="*", default=None, choices=SCENARIO_NAMES,
                        help="Subset of scenarios (default: all).")
    parser.add_argument("--clean-data", action="store_true",
                        help="Do not inject missing values, duplicates or spikes.")
    args = parser.parse_args(argv)

    configure_logging()
    service = get_dataset_service()
    dataset = service.generate(GenerateRequest(
        name=args.name, seed=args.seed, n_steps=args.n_steps, step_seconds=args.step_seconds,
        scenarios=args.scenarios, inject_quality_issues=not args.clean_data))
    stats = service.statistics(dataset.id)
    print(f"\nDataset created: {dataset.id}  ({dataset.n_rows} rows, {dataset.n_variables} variables, "
          f"{dataset.n_events} events)")
    print(json.dumps(stats.quality.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```


## `backend/app/data/generators/config.py`

```python
"""Configuration for the synthetic data generator."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.data.generators.faults import SCENARIO_NAMES


class GeneratorConfig(BaseModel):
    seed: int = Field(42, ge=0, le=2**32 - 1)
    n_steps: int = Field(10_000, ge=2_000, le=500_000, description="Observed rows (before duplicates).")
    step_seconds: int = Field(60, ge=1, le=3_600, description="Sampling interval.")
    start: datetime = datetime(2026, 1, 1)  # naive, interpreted as UTC
    scenarios: list[str] | None = Field(None, description="Subset of scenario names; None = all.")

    inject_quality_issues: bool = True
    missing_rate: float = Field(0.004, ge=0.0, le=0.2)
    spike_rate: float = Field(0.001, ge=0.0, le=0.05)
    n_duplicate_rows: int = Field(5, ge=0, le=1_000)
    gap_lengths: tuple[int, ...] = (3, 4, 5, 20)
    ambient_shift_c: float = Field(0.0, ge=-15.0, le=15.0, description="Sudden, persistent shift of the true ambient temperature (distribution-shift test). 0 = off.")
    ambient_shift_at: float = Field(0.5, ge=0.0, le=1.0, description="Fraction of the observed rows after which the shift starts.")

    @field_validator("scenarios")
    @classmethod
    def _known_scenarios(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        unknown = sorted(set(value) - set(SCENARIO_NAMES))
        if unknown:
            raise ValueError(f"Unknown scenarios {unknown}. Valid: {list(SCENARIO_NAMES)}")
        return value
```


## `backend/app/data/generators/events.py`

```python
"""Event log derived from the *measured* signals and the maintenance schedule.

Alarm events are threshold rules on measured data, like a real alarm system, so
a faulty sensor produces misleading alarms. Sensor-malfunction and maintenance
events come from diagnostics / work orders.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.data.generators.faults import ScenarioEpisode
from app.data.variables import FAULT_BEARING, FAULT_COOLING, FAULT_PRESSURE, FAULT_SENSOR

CONSECUTIVE_STEPS = 3
COOLDOWN_STEPS = 200
SENSOR_DIAGNOSTIC_DELAY = 20

EVENT_COLUMNS = ["event_id", "timestamp", "component", "event_type", "severity", "description"]


@dataclass(frozen=True)
class AlarmRule:
    event_type: str
    component: str
    column: str
    above: bool
    limit: float
    escalate: float  # beyond this the severity is raised
    unit: str
    text: str


ALARM_RULES = (
    AlarmRule("motor_overheating_warning", "motor", "motor_temp_c", True, 85.0, 95.0, "°C",
              "Motor temperature {v:.1f} °C exceeded the {limit:.0f} °C alarm limit"),
    AlarmRule("cooling_system_degradation", "cooling_system", "coolant_flow_lpm", False, 30.0, 20.0, "L/min",
              "Coolant flow {v:.1f} L/min fell below the {limit:.0f} L/min limit"),
    AlarmRule("pressure_drop", "hydraulic_pump", "hydraulic_pressure_bar", False, 120.0, 100.0, "bar",
              "Hydraulic pressure {v:.1f} bar fell below the {limit:.0f} bar limit"),
    AlarmRule("abnormal_vibration", "motor", "motor_vibration_mm_s", True, 4.0, 6.0, "mm/s",
              "Vibration {v:.2f} mm/s exceeded the {limit:.1f} mm/s limit"),
)

_FAULT_COMPONENT = {
    FAULT_COOLING: "cooling_system", FAULT_PRESSURE: "hydraulic_pump",
    FAULT_BEARING: "motor", FAULT_SENSOR: "temperature_sensor",
}


RUNNING_RPM = 330.0  # alarms are inhibited while the motor is effectively stopped
STARTUP_INHIBIT_STEPS = 15


def _alarm_events(measured: pd.DataFrame, rule: AlarmRule) -> list[dict]:
    values = measured[rule.column].to_numpy()
    # inhibit while stopped and during the 15 steps of start-up after a restart
    running = (pd.Series(measured["motor_rpm"].to_numpy() > RUNNING_RPM)
               .rolling(STARTUP_INHIBIT_STEPS).sum().to_numpy() == STARTUP_INHIBIT_STEPS)
    cond = (values > rule.limit if rule.above else values < rule.limit) & running
    run = pd.Series(cond).rolling(CONSECUTIVE_STEPS).sum().to_numpy() == CONSECUTIVE_STEPS
    events: list[dict] = []
    last = -COOLDOWN_STEPS
    for i in np.flatnonzero(run):
        if i - last < COOLDOWN_STEPS:
            continue
        last = int(i)
        v = float(values[i])
        escalated = v > rule.escalate if rule.above else v < rule.escalate
        events.append({
            "timestamp": measured.index[i], "component": rule.component,
            "event_type": rule.event_type, "severity": "critical" if escalated else "high",
            "description": rule.text.format(v=v, limit=rule.limit),
        })
    return events


def derive_events(
    measured: pd.DataFrame,
    schedule: list[ScenarioEpisode],
    sensor_severity: np.ndarray,
) -> pd.DataFrame:
    """`measured` is indexed by timestamp (observed period only)."""
    rows: list[dict] = []
    for rule in ALARM_RULES:
        rows.extend(_alarm_events(measured, rule))

    n = len(measured)

    def ts(step: int):
        return measured.index[min(max(step, 0), n - 1)]

    for ep in schedule:
        for spec in ep.faults:
            if spec.fault == FAULT_SENSOR:
                onset = int(np.argmax(sensor_severity >= 0.3))
                rows.append({
                    "timestamp": ts(onset + SENSOR_DIAGNOSTIC_DELAY), "component": "temperature_sensor",
                    "event_type": "sensor_malfunction", "severity": "medium",
                    "description": "Self-diagnostic: temperature sensor reading inconsistent with reference channels",
                })
        rows.append({
            "timestamp": ts(ep.end), "component": "motor", "event_type": "equipment_shutdown",
            "severity": "medium" if ep.faults else "low",
            "description": ("Planned shutdown for corrective maintenance" if ep.faults
                            else "Planned shutdown for preventive maintenance"),
        })
        fixed = sorted({_FAULT_COMPONENT[f.fault] for f in ep.faults}) or ["motor"]
        rows.append({
            "timestamp": ts(ep.end + ep.maintenance_steps), "component": fixed[0],
            "event_type": "maintenance_activity", "severity": "low",
            "description": ("Corrective maintenance completed: " if ep.faults else "Preventive maintenance completed: ")
                           + ", ".join(fixed),
        })

    events = pd.DataFrame(rows, columns=[c for c in EVENT_COLUMNS if c != "event_id"])
    events = events.sort_values(["timestamp", "event_type"], kind="stable").reset_index(drop=True)
    events.insert(0, "event_id", [f"evt_{i + 1:04d}" for i in range(len(events))])
    return events[EVENT_COLUMNS]
```


## `backend/app/data/generators/faults.py`

```python
"""Failure scenarios: timing, severity profiles and maintenance windows."""

from dataclasses import dataclass, field

import numpy as np

from app.data.generators.scm import BEARING_COOLING_INTERACTION
from app.data.variables import (
    FAULT_BEARING,
    FAULT_COOLING,
    FAULT_NODES,
    FAULT_PRESSURE,
    FAULT_SENSOR,
)

MAINTENANCE_STEPS = 30
ABNORMAL_SEVERITY_THRESHOLD = 0.1  # label is_abnormal when any severity >= this

SCENARIO_NAMES = (
    "cooling_degradation",
    "hydraulic_pressure_loss",
    "bearing_degradation",
    "sensor_malfunction",
    "multi_fault",
    "preventive_maintenance",
)


@dataclass(frozen=True)
class FaultSpec:
    fault: str
    start: int  # step index (0 = first kept observation)
    ramp: int  # steps to reach peak severity
    peak: float  # 0..1


@dataclass(frozen=True)
class ScenarioEpisode:
    episode_id: int
    name: str
    description: str
    faults: tuple[FaultSpec, ...]
    end: int  # step where maintenance starts; faults drop to 0 here
    maintenance_steps: int = MAINTENANCE_STEPS

    @property
    def start(self) -> int:
        return min((f.start for f in self.faults), default=self.end)


@dataclass
class SimulationInputs:
    """Per-step arrays covering burn-in + observed period."""

    severity_base: dict[str, np.ndarray]
    severity_effective: dict[str, np.ndarray]
    maintenance_mask: np.ndarray
    episode_id: np.ndarray
    scenario: np.ndarray = field(default_factory=lambda: np.array([], dtype=object))


def default_schedule(n_steps: int, names: list[str] | None = None) -> list[ScenarioEpisode]:
    """Deterministic episode layout proportional to the series length."""
    selected = list(names) if names else list(SCENARIO_NAMES)
    unknown = sorted(set(selected) - set(SCENARIO_NAMES))
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}. Valid: {list(SCENARIO_NAMES)}")

    scale = min(1.0, n_steps / 10_000)

    def s(x: int) -> int:
        return max(10, int(x * scale))

    def at(fraction: float) -> int:
        return int(fraction * n_steps)

    t = {k: at(f) for k, f in [
        ("cooling_degradation", 0.07), ("hydraulic_pressure_loss", 0.24),
        ("bearing_degradation", 0.40), ("sensor_malfunction", 0.58),
        ("multi_fault", 0.72), ("preventive_maintenance", 0.93),
    ]}
    catalog: dict[str, tuple[str, tuple[FaultSpec, ...], int]] = {
        "cooling_degradation": (
            "Cooling system degradation raises coolant and motor temperature.",
            (FaultSpec(FAULT_COOLING, t["cooling_degradation"], s(250), 0.8),),
            t["cooling_degradation"] + s(500)),
        "hydraulic_pressure_loss": (
            "Hydraulic pressure loss slows the conveyor and cuts production.",
            (FaultSpec(FAULT_PRESSURE, t["hydraulic_pressure_loss"], s(150), 0.8),),
            t["hydraulic_pressure_loss"] + s(400)),
        "bearing_degradation": (
            "Bearing wear raises vibration and motor temperature.",
            (FaultSpec(FAULT_BEARING, t["bearing_degradation"], s(500), 0.9),),
            t["bearing_degradation"] + s(700)),
        "sensor_malfunction": (
            "Motor temperature sensor drifts high; the motor itself is healthy.",
            (FaultSpec(FAULT_SENSOR, t["sensor_malfunction"], s(100), 0.9),),
            t["sensor_malfunction"] + s(300)),
        "multi_fault": (
            "Cooling loss, bearing wear (accelerated by overheating) and a minor pressure leak overlap.",
            (FaultSpec(FAULT_COOLING, t["multi_fault"], s(250), 0.7),
             FaultSpec(FAULT_BEARING, t["multi_fault"] + s(200), s(500), 0.7),
             FaultSpec(FAULT_PRESSURE, t["multi_fault"] + s(450), s(150), 0.4)),
            t["multi_fault"] + s(1000)),
        "preventive_maintenance": (
            "Routine preventive maintenance shutdown (no fault present).",
            (), t["preventive_maintenance"]),
    }

    episodes: list[ScenarioEpisode] = []
    for name in SCENARIO_NAMES:
        if name not in selected:
            continue
        desc, faults, end = catalog[name]
        episodes.append(ScenarioEpisode(len(episodes) + 1, name, desc, faults, end))

    for ep in episodes:
        if ep.end + ep.maintenance_steps >= n_steps:
            raise ValueError(
                f"Scenario '{ep.name}' does not fit in n_steps={n_steps}; increase n_steps."
            )
    return episodes


def build_simulation_inputs(
    schedule: list[ScenarioEpisode], n_steps: int, burn_in: int
) -> SimulationInputs:
    n_total = n_steps + burn_in
    base = {f: np.zeros(n_total) for f in FAULT_NODES}
    maintenance = np.zeros(n_total, dtype=bool)
    episode_id = np.zeros(n_total, dtype=int)
    scenario = np.full(n_total, "normal", dtype=object)

    for ep in schedule:
        end = ep.end + burn_in
        for spec in ep.faults:
            start = spec.start + burn_in
            idx = np.arange(start, end)
            ramp = np.clip((idx - start + 1) / max(spec.ramp, 1), 0.0, 1.0)
            base[spec.fault][start:end] = np.maximum(
                base[spec.fault][start:end], spec.peak * ramp
            )
        window = slice(ep.start + burn_in, end)
        episode_id[window] = ep.episode_id
        scenario[window] = ep.name
        m = slice(end, end + ep.maintenance_steps)
        maintenance[m] = True
        episode_id[m] = ep.episode_id
        scenario[m] = "maintenance"

    effective = {k: v.copy() for k, v in base.items()}
    # Interaction: overheating from cooling loss accelerates bearing wear.
    effective[FAULT_BEARING] = np.clip(
        base[FAULT_BEARING] * (1.0 + BEARING_COOLING_INTERACTION * base[FAULT_COOLING]),
        0.0, 1.3,
    )
    return SimulationInputs(base, effective, maintenance, episode_id, scenario)
```


## `backend/app/data/generators/ground_truth.py`

```python
"""Ground-truth causal graph and episode metadata exported from the SCM."""

from typing import Any

import pandas as pd

from app.data.generators.faults import ScenarioEpisode
from app.data.generators.scm import BEARING_COOLING_INTERACTION, EQUATIONS, EXOGENOUS
from app.data.variables import (
    FAULT_BEARING,
    FAULT_COOLING,
    FAULT_NODES,
    FAULT_PRESSURE,
    FAULT_SENSOR,
    INDUSTRIAL_VARIABLES,
)

RECOMMENDED_FIX = {
    FAULT_COOLING: "Restore cooling capacity (service coolant pump / heat exchanger).",
    FAULT_PRESSURE: "Repair hydraulic leak or replace pump seals.",
    FAULT_BEARING: "Replace the motor bearing.",
    FAULT_SENSOR: "Recalibrate or replace the motor temperature sensor.",
}

SIMPLIFICATIONS = [
    "Linear additive dynamics with Gaussian noise; no feedback loops (all edges point forward in time).",
    "Motor heat is not fed back into coolant temperature (kept acyclic for evaluation).",
    "Sensor faults corrupt only the measured value; the physical process is unaffected.",
    "Maintenance shutdown is an intervention do(load_setpoint_pct = 0) for 30 steps.",
    "Lags are in sampling steps; they correspond to seconds only at the default 60 s sampling.",
]


def build_edges() -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    for eq in EQUATIONS:
        for p in eq.parents:
            edges.append({
                "source": p.name, "target": eq.target, "lag": p.lag,
                "coefficient": p.coef, "effective_coefficient": round((1 - eq.ar) * p.coef, 6),
                "sign": "+" if p.coef > 0 else "-", "type": "physical",
                "description": f"{p.name} influences {eq.target} (lag {p.lag})",
            })
        for fe in eq.fault_effects:
            edges.append({
                "source": fe.fault, "target": eq.target, "lag": 0,
                "coefficient": fe.coef, "effective_coefficient": fe.coef,
                "sign": "+" if fe.coef > 0 else "-", "type": fe.kind,
                "description": f"{fe.fault} shifts {eq.target} by {fe.coef} at severity 1",
            })
    edges.append({
        "source": FAULT_COOLING, "target": FAULT_BEARING, "lag": 0,
        "coefficient": BEARING_COOLING_INTERACTION,
        "effective_coefficient": BEARING_COOLING_INTERACTION, "sign": "+",
        "type": "interaction",
        "description": "Overheating from cooling loss accelerates bearing wear.",
    })
    return edges


def downstream(edges: list[dict[str, Any]], fault: str) -> dict[str, list[str]]:
    """Variables affected by a fault.

    Measurement edges mark a variable as *affected* but stop propagation, because
    a sensor error does not change the physical process.
    """
    direct = [e for e in edges if e["source"] == fault]
    affected: set[str] = set()
    physical: set[str] = set()
    frontier: list[tuple[str, bool]] = []
    for e in direct:
        if e["type"] == "interaction":
            continue
        affected.add(e["target"])
        if e["type"] != "measurement":
            physical.add(e["target"])
            frontier.append((e["target"], True))
    while frontier:
        node, _ = frontier.pop()
        for e in edges:
            if e["source"] == node and e["target"] not in affected and e["source"] not in FAULT_NODES:
                affected.add(e["target"])
                physical.add(e["target"])
                frontier.append((e["target"], True))
    return {"affected": sorted(affected), "physical": sorted(physical)}


def build_ground_truth(
    schedule: list[ScenarioEpisode], timestamps: pd.DatetimeIndex, burn_in: int = 0
) -> dict[str, Any]:
    edges = build_edges()
    nodes: list[dict[str, Any]] = [
        {"name": v.name, "kind": "observed", "role": v.role, "unit": v.unit,
         "exogenous": v.name in EXOGENOUS}
        for v in INDUSTRIAL_VARIABLES
    ] + [{"name": f, "kind": "latent_fault", "role": "fault", "unit": "severity", "exogenous": True}
         for f in FAULT_NODES]

    def ts(step: int) -> str:
        return timestamps[min(max(step, 0), len(timestamps) - 1)].isoformat()

    episodes: list[dict[str, Any]] = []
    for ep in schedule:
        faults = []
        for spec in ep.faults:
            ds = downstream(edges, spec.fault)
            faults.append({
                "fault": spec.fault, "onset": ts(spec.start), "ramp_steps": spec.ramp,
                "peak_severity": spec.peak,
                "root_cause_node": spec.fault,
                "direct_effects": sorted(e["target"] for e in edges
                                         if e["source"] == spec.fault and e["type"] != "interaction"),
                "affected_variables": ds["affected"],
                "physically_affected_variables": ds["physical"],
                "recommended_fix": RECOMMENDED_FIX[spec.fault],
            })
        episodes.append({
            "episode_id": ep.episode_id, "name": ep.name, "description": ep.description,
            "start": ts(ep.start), "maintenance_start": ts(ep.end),
            "maintenance_end": ts(ep.end + ep.maintenance_steps),
            "faults": faults,
        })
    return {"nodes": nodes, "edges": edges, "episodes": episodes,
            "simplifications": SIMPLIFICATIONS}
```


## `backend/app/data/generators/industrial.py`

```python
"""Synthetic industrial manufacturing data generator.

`generate(config)` is deterministic: the same config (incl. seed) always yields
identical output. Independent random streams per component keep results stable
when one part of the model changes.
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.data.generators.config import GeneratorConfig
from app.data.generators.events import derive_events
from app.data.generators.faults import (
    ABNORMAL_SEVERITY_THRESHOLD,
    ScenarioEpisode,
    build_simulation_inputs,
    default_schedule,
)
from app.data.generators.ground_truth import build_ground_truth
from app.data.generators.quality_issues import inject_quality_issues
from app.data.generators.scm import BURN_IN_STEPS, EQUATIONS, EXOGENOUS
from app.data.variables import (
    FAULT_NODES,
    FAULT_SENSOR,
    METRIC_COLUMNS,
    TIMESTAMP_COLUMN,
    VARIABLE_BY_NAME,
)

GENERATOR_VERSION = "1.0"
_STREAMS = ["load", "ambient", "quality"] + [e.target for e in EQUATIONS] + [f"meas_{e.target}" for e in EQUATIONS] + ["meas_ambient"]
LABEL_COLUMNS = ["episode_id", "scenario", "is_abnormal"] + [f"{f}_severity" for f in FAULT_NODES]


@dataclass
class GeneratedDataset:
    metrics_raw: pd.DataFrame  # with injected quality issues; `timestamp` column
    events: pd.DataFrame
    labels: pd.DataFrame  # evaluation only; never used as a feature
    ground_truth: dict[str, Any]
    metadata: dict[str, Any]
    measured_clean: pd.DataFrame  # measured values before quality issues (timestamp index)
    true_states: pd.DataFrame  # noise-free physical states (timestamp index); for tests
    schedule: list[ScenarioEpisode] = field(default_factory=list)
    issues_log: dict[str, Any] = field(default_factory=dict)  # row-level, for tests


def _ar1(rng: np.random.Generator, n: int, rho: float, sd: float) -> np.ndarray:
    eps = rng.normal(0.0, sd, n)
    out = np.zeros(n)
    for t in range(1, n):
        out[t] = rho * out[t - 1] + eps[t]
    return out


def _exogenous(
    index: pd.DatetimeIndex, rng_load: np.random.Generator, rng_amb: np.random.Generator,
    ambient_shift: float = 0.0, shift_row: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    n = len(index)
    hours = index.hour.to_numpy() + index.minute.to_numpy() / 60.0
    day = (index.normalize() - index[0].normalize()).days.to_numpy()
    n_days = int(day.max()) + 1

    levels = np.array([72.0, 88.0, 58.0])  # three 8 h shifts
    shift = ((hours // 8) % 3).astype(int)
    target = levels[shift] + rng_load.normal(0, 4, n_days)[day]
    load = np.zeros(n)
    load[0] = target[0]
    for t in range(1, n):  # smooth shift changes instead of instant jumps
        load[t] = load[t - 1] + 0.1 * (target[t] - load[t - 1])
    load = np.clip(load + _ar1(rng_load, n, 0.98, 0.8), 20.0, 100.0)

    ambient = (27.0 + 5.0 * np.sin(2 * np.pi * (hours - 9.0) / 24.0)
               + rng_amb.normal(0, 1.5, n_days)[day] + _ar1(rng_amb, n, 0.97, 0.12))
    if ambient_shift:
        ambient = ambient + ambient_shift * (np.arange(n) >= shift_row)
    return load, ambient


def generate(config: GeneratorConfig | None = None) -> GeneratedDataset:
    cfg = config or GeneratorConfig()
    streams = dict(zip(_STREAMS, np.random.SeedSequence(cfg.seed).spawn(len(_STREAMS))))
    rng = {k: np.random.default_rng(v) for k, v in streams.items()}

    schedule = default_schedule(cfg.n_steps, cfg.scenarios)
    n_total = cfg.n_steps + BURN_IN_STEPS
    full_index = pd.date_range(
        cfg.start - pd.Timedelta(seconds=cfg.step_seconds * BURN_IN_STEPS),
        periods=n_total, freq=f"{cfg.step_seconds}s",
    )
    sim = build_simulation_inputs(schedule, cfg.n_steps, BURN_IN_STEPS)

    load_cmd, ambient = _exogenous(full_index, rng["load"], rng["ambient"], cfg.ambient_shift_c,
                                   BURN_IN_STEPS + int(cfg.ambient_shift_at * cfg.n_steps))
    load_cmd = np.where(sim.maintenance_mask, 0.0, load_cmd)  # do(load = 0) during maintenance

    # --- physical simulation (noise-free except process noise) -----------------
    state: dict[str, np.ndarray] = {"load_setpoint_pct": load_cmd, "ambient_temp_c": ambient}
    noise = {e.target: rng[e.target].normal(0.0, e.process_sd, n_total) for e in EQUATIONS}
    for eq in EQUATIONS:
        state[eq.target] = np.full(n_total, VARIABLE_BY_NAME[eq.target].nominal, dtype=float)
    for t in range(2, n_total):
        for eq in EQUATIONS:
            drive = eq.intercept
            for p in eq.parents:
                drive += p.coef * state[p.name][t - p.lag]
            for fe in eq.fault_effects:
                if fe.kind == "physical":
                    drive += fe.coef * sim.severity_effective[fe.fault][t]
            value = eq.ar * state[eq.target][t - 1] + (1 - eq.ar) * drive + noise[eq.target][t]
            state[eq.target][t] = max(value, VARIABLE_BY_NAME[eq.target].plausible_min)

    # --- measurement layer ------------------------------------------------------
    measured: dict[str, np.ndarray] = {
        "load_setpoint_pct": load_cmd.copy(),
        "ambient_temp_c": ambient + rng["meas_ambient"].normal(0.0, 0.2, n_total),
    }
    for eq in EQUATIONS:
        sensor_sev = sim.severity_effective[FAULT_SENSOR]
        noise_scale = 1.0
        bias = np.zeros(n_total)
        for fe in eq.fault_effects:
            if fe.kind == "measurement":
                bias = fe.coef * sensor_sev
                noise_scale = 1.0 + 2.0 * sensor_sev
        measured[eq.target] = (
            state[eq.target] + bias + rng[f"meas_{eq.target}"].normal(0.0, 1.0, n_total)
            * eq.measurement_sd * noise_scale
        )

    keep = slice(BURN_IN_STEPS, None)
    index = full_index[keep]
    index.name = TIMESTAMP_COLUMN

    def to_frame(data: dict[str, np.ndarray], decimals: int | None) -> pd.DataFrame:
        frame = pd.DataFrame({c: data[c][keep] for c in METRIC_COLUMNS}, index=index)
        return frame.round(decimals) if decimals is not None else frame

    measured_clean = to_frame(measured, 4)
    for col in measured_clean.columns:  # physical lower bounds apply to readings too
        measured_clean[col] = measured_clean[col].clip(lower=VARIABLE_BY_NAME[col].plausible_min)
    true_states = to_frame(state, None)

    # --- labels, events, ground truth ----------------------------------------
    sev_eff = {f: sim.severity_effective[f][keep] for f in FAULT_NODES}
    labels = pd.DataFrame({
        TIMESTAMP_COLUMN: index,
        "episode_id": sim.episode_id[keep],
        "scenario": sim.scenario[keep],
        "is_abnormal": np.any([sev_eff[f] >= ABNORMAL_SEVERITY_THRESHOLD for f in FAULT_NODES], axis=0),
        **{f"{f}_severity": sev_eff[f].round(4) for f in FAULT_NODES},
    })[[TIMESTAMP_COLUMN] + LABEL_COLUMNS]

    events = derive_events(measured_clean, schedule, sev_eff[FAULT_SENSOR])
    ground_truth = build_ground_truth(schedule, index)

    if cfg.inject_quality_issues:
        metrics_raw, issues_log = inject_quality_issues(measured_clean, cfg, rng["quality"])
    else:
        metrics_raw = measured_clean.reset_index()
        issues_log = {"spikes": [], "gaps": [], "missing_cells": 0, "duplicate_rows": 0}

    metadata = {
        "generator": "industrial_manufacturing", "generator_version": GENERATOR_VERSION,
        "config": cfg.model_dump(mode="json"),
        "n_observations": cfg.n_steps, "n_raw_rows": int(len(metrics_raw)),
        "variables": list(METRIC_COLUMNS),
        "scenarios": [
            {"episode_id": e.episode_id, "name": e.name,
             "start_step": e.start, "maintenance_start_step": e.end,
             "n_faults": len(e.faults)} for e in schedule
        ],
        "injected_quality_issues": {
            "spikes": len(issues_log["spikes"]), "gaps": issues_log["gaps"],
            "missing_cells": issues_log["missing_cells"],
            "duplicate_rows": issues_log["duplicate_rows"],
        },
        "label_columns": LABEL_COLUMNS,
    }
    return GeneratedDataset(metrics_raw, events, labels, ground_truth, metadata,
                            measured_clean, true_states, schedule, issues_log)
```


## `backend/app/data/generators/quality_issues.py`

```python
"""Inject realistic data-quality problems into the raw export.

The clean, measured values are kept separately so tests can verify that the
cleaning pipeline detects and repairs what was injected.
"""

from typing import Any

import numpy as np
import pandas as pd

from app.data.generators.config import GeneratorConfig
from app.data.variables import TIMESTAMP_COLUMN

SPIKE_SIZE_STEPS = (10.0, 20.0)  # spike magnitude in multiples of the typical step-to-step change


def inject_quality_issues(
    measured: pd.DataFrame, cfg: GeneratorConfig, rng: np.random.Generator
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return (raw dataframe with `timestamp` column, log of what was injected)."""
    df = measured.copy()
    columns = list(df.columns)
    n = len(df)
    log: dict[str, Any] = {"spikes": [], "gaps": [], "missing_cells": 0, "duplicate_rows": 0}

    if cfg.spike_rate > 0:
        n_spikes = max(1, int(cfg.spike_rate * n))
        for _ in range(n_spikes):
            col = columns[int(rng.integers(len(columns)))]
            idx = int(rng.integers(5, n - 5))
            sd = float(df[col].diff().std())
            if not np.isfinite(sd) or sd == 0:
                continue
            sign = 1.0 if rng.random() < 0.5 else -1.0
            df.iloc[idx, df.columns.get_loc(col)] += sign * rng.uniform(*SPIKE_SIZE_STEPS) * sd
            log["spikes"].append({"column": col, "row": idx})

    for length in cfg.gap_lengths:
        col = columns[int(rng.integers(len(columns)))]
        start = int(rng.integers(10, n - length - 10))
        df.iloc[start:start + length, df.columns.get_loc(col)] = np.nan
        log["gaps"].append({"column": col, "row": start, "length": int(length)})

    if cfg.missing_rate > 0:
        mask = rng.random(df.shape) < cfg.missing_rate
        log["missing_cells"] = int(mask.sum())
        df = df.mask(mask)

    raw = df.reset_index().rename(columns={"index": TIMESTAMP_COLUMN})
    raw.columns = [TIMESTAMP_COLUMN] + columns

    if cfg.n_duplicate_rows > 0:
        k = min(cfg.n_duplicate_rows, n)
        dup_idx = np.sort(rng.choice(n, size=k, replace=False))
        raw = pd.concat([raw, raw.iloc[dup_idx]]).sort_values(
            TIMESTAMP_COLUMN, kind="stable"
        ).reset_index(drop=True)
        log["duplicate_rows"] = int(k)
    return raw, log
```


## `backend/app/data/generators/scm.py`

```python
"""Structural causal model (SCM) of the industrial system.

This table is the single source of truth: the generator simulates from it and
the ground-truth graph is exported from it, so the two cannot drift apart.

Discrete-time dynamics for each non-exogenous variable x:

    x[t] = ar * x[t-1] + (1 - ar) * drive[t] + process_noise
    drive[t] = intercept + sum(coef * parent[t - lag]) + sum(coef * fault_severity[t])

All physical lags are in *sampling steps* (60 s by default). Measurement noise
is added afterwards; sensor faults act only in the measurement layer.
"""

from dataclasses import dataclass

from app.data.variables import (
    FAULT_BEARING,
    FAULT_COOLING,
    FAULT_PRESSURE,
    FAULT_SENSOR,
)

EXOGENOUS = ("load_setpoint_pct", "ambient_temp_c")
BURN_IN_STEPS = 60  # discarded warm-up so the first kept row is in steady state
BEARING_COOLING_INTERACTION = 0.5  # overheating accelerates bearing wear


@dataclass(frozen=True)
class Parent:
    name: str
    lag: int
    coef: float


@dataclass(frozen=True)
class FaultEffect:
    fault: str
    coef: float  # steady-state shift at severity 1.0
    kind: str = "physical"  # "physical" | "measurement"


@dataclass(frozen=True)
class Equation:
    target: str
    intercept: float
    parents: tuple[Parent, ...]
    fault_effects: tuple[FaultEffect, ...]
    ar: float
    process_sd: float
    measurement_sd: float


EQUATIONS: tuple[Equation, ...] = (
    Equation("motor_rpm", 0.0,
             (Parent("load_setpoint_pct", 1, 17.0),), (), 0.5, 5.0, 4.0),
    Equation("coolant_flow_lpm", 40.0,
             (), (FaultEffect(FAULT_COOLING, -30.0),), 0.7, 0.35, 0.3),
    Equation("coolant_temp_c", 36.5,
             (Parent("ambient_temp_c", 1, 0.5), Parent("coolant_flow_lpm", 1, -0.5)),
             (), 0.6, 0.12, 0.15),
    Equation("motor_temp_c", 14.8,
             (Parent("coolant_temp_c", 2, 1.4), Parent("motor_rpm", 1, 0.012)),
             (FaultEffect(FAULT_BEARING, 9.0),
              FaultEffect(FAULT_SENSOR, 27.0, "measurement")),
             0.6, 0.2, 0.3),
    Equation("motor_vibration_mm_s", 0.0,
             (Parent("motor_rpm", 1, 0.00165),),
             (FaultEffect(FAULT_BEARING, 3.5),), 0.5, 0.04, 0.06),
    Equation("hydraulic_pressure_bar", -4.0,
             (Parent("motor_rpm", 1, 0.14),),
             (FaultEffect(FAULT_PRESSURE, -60.0),), 0.6, 0.6, 0.8),
    Equation("conveyor_speed_mps", 0.0,
             (Parent("hydraulic_pressure_bar", 1, 0.01),), (), 0.5, 0.008, 0.01),
    Equation("power_kw", 0.0,
             (Parent("motor_rpm", 1, 0.0138), Parent("motor_vibration_mm_s", 1, 0.8)),
             (), 0.5, 0.12, 0.15),
    Equation("production_output_upm", 0.0,
             (Parent("conveyor_speed_mps", 1, 24.0),), (), 0.5, 0.25, 0.3),
)

EQUATION_BY_TARGET: dict[str, Equation] = {e.target: e for e in EQUATIONS}
```


## `backend/app/data/ingestion/pipeline.py`

```python
"""Validate -> clean -> engineer features -> scale -> quality report.

Pure functions on DataFrames: no web framework, database or file access.
"""

import io
from dataclasses import dataclass
from typing import Sequence

import pandas as pd

from app.core.errors import BadRequestError, ValidationFailedError
from app.data.ingestion.quality import DataQualityReport, build_quality_report
from app.data.preprocessing.cleaning import (
    CleaningConfig,
    CleaningReport,
    clean_events,
    clean_metrics,
)
from app.data.preprocessing.features import FeatureConfig, build_features
from app.data.preprocessing.scaling import RobustScaler
from app.data.validation.validator import ValidationReport, validate_events, validate_metrics
from app.data.variables import TIMESTAMP_COLUMN, VariableSpec, specs_for_columns

MAX_ROWS = 1_000_000


@dataclass
class PipelineResult:
    clean: pd.DataFrame  # original units, timestamp index
    features: pd.DataFrame  # engineered columns, same index
    outlier_mask: pd.DataFrame
    events: pd.DataFrame
    scaler: RobustScaler
    specs: list[VariableSpec]
    validation: ValidationReport
    events_validation: ValidationReport
    cleaning: CleaningReport
    quality: DataQualityReport

    def processed_table(self) -> pd.DataFrame:
        """Cleaned originals + features, with `timestamp` as a column."""
        return pd.concat([self.clean, self.features], axis=1).reset_index()


def read_csv_bytes(data: bytes, what: str) -> pd.DataFrame:
    """Parse uploaded CSV bytes safely; raises BadRequestError on malformed input."""
    if not data or not data.strip():
        raise BadRequestError(f"The {what} file is empty.")
    try:
        df = pd.read_csv(io.BytesIO(data), nrows=MAX_ROWS + 1, skipinitialspace=True)
    except UnicodeDecodeError as exc:
        raise BadRequestError(f"The {what} file is not valid UTF-8 text.", detail=str(exc)) from exc
    except (pd.errors.ParserError, pd.errors.EmptyDataError, ValueError) as exc:
        raise BadRequestError(f"The {what} file is not a valid CSV.", detail=str(exc)) from exc
    if len(df) > MAX_ROWS:
        raise BadRequestError(f"The {what} file has more than {MAX_ROWS} rows.")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def run_pipeline(
    metrics_raw: pd.DataFrame,
    events_raw: pd.DataFrame | None = None,
    *,
    labels: pd.DataFrame | None = None,
    label_columns: Sequence[str] = (),
    cleaning: CleaningConfig | None = None,
    features: FeatureConfig | None = None,
) -> PipelineResult:
    value_cols = [c for c in metrics_raw.columns if c != TIMESTAMP_COLUMN]
    specs = specs_for_columns(value_cols)

    validation = validate_metrics(metrics_raw, specs=specs)
    events_validation = validate_events(events_raw)
    errors = validation.errors + events_validation.errors
    if errors:
        raise ValidationFailedError(
            "Dataset validation failed.",
            issues=[i.to_dict() for i in errors],
        )

    clean, mask, cleaning_report = clean_metrics(metrics_raw, cleaning, specs)
    feats = build_features(clean, features)
    events = clean_events(events_raw)
    scaler = RobustScaler().fit(clean)

    warnings = [i.message for i in validation.warnings + events_validation.warnings]
    quality = build_quality_report(
        raw=metrics_raw, clean=clean, features=feats, events=events, cleaning=cleaning_report,
        labels=labels, label_columns=list(label_columns), warnings=warnings,
    )
    return PipelineResult(clean, feats, mask, events, scaler, specs, validation,
                          events_validation, cleaning_report, quality)
```


## `backend/app/data/ingestion/quality.py`

```python
"""Data quality report: what is in the dataset and how healthy it is."""

from typing import Any

import pandas as pd
from pydantic import BaseModel

from app.data.preprocessing.cleaning import CleaningReport
from app.data.variables import TIMESTAMP_COLUMN


class TimestampCoverage(BaseModel):
    start: str | None
    end: str | None
    step_seconds: float | None
    expected_steps: int
    observed_unique_steps: int
    coverage: float
    missing_steps: int
    regular: bool


class LeakageChecks(BaseModel):
    label_columns_in_metrics: list[str]
    label_columns_in_features: list[str]
    passed: bool


class DataQualityReport(BaseModel):
    total_observations: int
    raw_rows: int
    n_variables: int
    n_features: int
    n_events: int
    missing_values_raw: dict[str, int]
    missing_values_total_raw: int
    missing_values_after_cleaning: dict[str, int]
    duplicate_records: int
    duplicate_timestamps: int
    timestamp_coverage: TimestampCoverage
    has_labels: bool
    normal_observations: int | None = None
    abnormal_observations: int | None = None
    maintenance_observations: int | None = None
    transition_observations: int | None = None
    scenario_distribution: dict[str, int] | None = None
    event_distribution: dict[str, int]
    outliers_flagged: dict[str, int]
    spikes_corrected: dict[str, int]
    invalid_values_nullified: dict[str, int]
    leakage_checks: LeakageChecks
    validation_warnings: list[str]


def check_leakage(
    metric_columns: list[str], feature_columns: list[str], label_columns: list[str]
) -> LeakageChecks:
    labels = set(label_columns) - {TIMESTAMP_COLUMN}
    in_metrics = sorted(labels & set(metric_columns))
    in_features = sorted(
        {f for f in feature_columns for lab in labels if f == lab or f.startswith(f"{lab}__")}
    )
    return LeakageChecks(label_columns_in_metrics=in_metrics,
                         label_columns_in_features=in_features,
                         passed=not in_metrics and not in_features)


def build_quality_report(
    *,
    raw: pd.DataFrame,
    clean: pd.DataFrame,
    features: pd.DataFrame,
    events: pd.DataFrame,
    cleaning: CleaningReport,
    labels: pd.DataFrame | None,
    label_columns: list[str],
    warnings: list[str],
) -> DataQualityReport:
    value_cols = [c for c in raw.columns if c != TIMESTAMP_COLUMN]
    raw_numeric = raw[value_cols].apply(pd.to_numeric, errors="coerce")
    missing_raw = {c: int(raw_numeric[c].isna().sum()) for c in value_cols if raw_numeric[c].isna().any()}

    parsed = pd.to_datetime(raw[TIMESTAMP_COLUMN], errors="coerce", utc=True).dropna()
    unique_ts = parsed.drop_duplicates().sort_values()
    step = cleaning.step_seconds
    if len(unique_ts) > 1 and step:
        expected = int(round((unique_ts.iloc[-1] - unique_ts.iloc[0]).total_seconds() / step)) + 1
        observed_in_grid = int(((unique_ts - unique_ts.iloc[0]).dt.total_seconds() % step == 0).sum())
    else:
        expected, observed_in_grid = len(unique_ts), len(unique_ts)
    coverage = TimestampCoverage(
        start=unique_ts.iloc[0].tz_localize(None).isoformat() if len(unique_ts) else None,
        end=unique_ts.iloc[-1].tz_localize(None).isoformat() if len(unique_ts) else None,
        step_seconds=step, expected_steps=expected, observed_unique_steps=len(unique_ts),
        coverage=round(min(observed_in_grid / expected, 1.0), 6) if expected else 0.0,
        missing_steps=max(expected - observed_in_grid, 0), regular=observed_in_grid == len(unique_ts),
    )

    normal = abnormal = maintenance = transition = None
    scenario_dist = None
    if labels is not None and not labels.empty:
        lab = labels.drop_duplicates(subset=[TIMESTAMP_COLUMN])
        abnormal_mask = lab["is_abnormal"].astype(bool)
        scen = lab["scenario"].astype(str)
        abnormal = int(abnormal_mask.sum())
        maintenance = int(((scen == "maintenance") & ~abnormal_mask).sum())
        normal = int(((scen == "normal") & ~abnormal_mask).sum())
        transition = int(len(lab) - abnormal - maintenance - normal)
        scenario_dist = {k: int(v) for k, v in scen.value_counts().items()}

    event_dist = {k: int(v) for k, v in events["event_type"].value_counts().items()} if len(events) else {}
    return DataQualityReport(
        total_observations=len(clean), raw_rows=len(raw), n_variables=len(value_cols),
        n_features=features.shape[1], n_events=len(events),
        missing_values_raw=missing_raw, missing_values_total_raw=int(sum(missing_raw.values())),
        missing_values_after_cleaning=cleaning.missing_after_fill,
        duplicate_records=int(raw.duplicated().sum()),
        duplicate_timestamps=int(cleaning.duplicate_timestamps_removed),
        timestamp_coverage=coverage, has_labels=labels is not None,
        normal_observations=normal, abnormal_observations=abnormal,
        maintenance_observations=maintenance, transition_observations=transition,
        scenario_distribution=scenario_dist, event_distribution=event_dist,
        outliers_flagged=cleaning.outliers_flagged, spikes_corrected=cleaning.spikes_corrected,
        invalid_values_nullified=cleaning.invalid_values_nullified,
        leakage_checks=check_leakage(value_cols, list(features.columns), label_columns),
        validation_warnings=warnings,
    )


def to_jsonable(report: DataQualityReport) -> dict[str, Any]:
    return report.model_dump(mode="json")
```


## `backend/app/data/preprocessing/cleaning.py`

```python
"""Cleaning for metric and event tables.

Policy: repair data-quality defects, but never hide genuine failures.
- Duplicates and impossible values are removed/nullified.
- Outliers are *flagged* with a centered Hampel filter (robust median/MAD).
- Only isolated spikes (<= `max_spike_len` steps) are corrected; sustained
  deviations are real behaviour and stay untouched.
- Original units are preserved; scaling lives in `scaling.py`.
"""

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
import pandas as pd

from app.data.variables import TIMESTAMP_COLUMN, VariableSpec
from app.data.validation.validator import VALID_SEVERITIES

MAD_TO_SD = 1.4826


@dataclass
class CleaningConfig:
    fill_method: str = "ffill"  # "ffill" (no future data) | "interpolate"
    fill_limit: int = 5  # max consecutive steps to fill
    outlier_window: int = 15
    outlier_threshold: float = 6.0  # flag
    despike_threshold: float = 12.0  # auto-correct only isolated, extreme points
    despike: bool = True
    max_spike_len: int = 2
    regularize: bool = True


@dataclass
class CleaningReport:
    rows_in: int = 0
    rows_out: int = 0
    duplicate_timestamps_removed: int = 0
    rows_added_by_regularization: int = 0
    step_seconds: float | None = None
    invalid_values_nullified: dict[str, int] = field(default_factory=dict)
    missing_before_fill: int = 0
    missing_filled: int = 0
    missing_after_fill: dict[str, int] = field(default_factory=dict)
    outliers_flagged: dict[str, int] = field(default_factory=dict)
    spikes_corrected: dict[str, int] = field(default_factory=dict)


def to_typed_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Parse timestamps (UTC, tz-naive) and coerce value columns to float."""
    out = df.copy()
    ts = pd.to_datetime(out[TIMESTAMP_COLUMN], errors="coerce", utc=True).dt.tz_localize(None)
    out = out.drop(columns=[TIMESTAMP_COLUMN])
    for col in out.columns:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype(float)
    out.index = pd.DatetimeIndex(ts, name=TIMESTAMP_COLUMN)
    return out[out.index.notna()]


def hampel_zscores(df: pd.DataFrame, window: int) -> pd.DataFrame:
    """Robust z-score of each point against the local (centered) median/MAD.

    Cleaning is an offline step, so a centered window is fine here; it is what lets
    a one-sample spike be told apart from a genuine step change. Feature
    engineering stays strictly causal.
    """
    min_p = window // 2 + 1
    z = pd.DataFrame(0.0, index=df.index, columns=df.columns)
    for col in df.columns:
        x = df[col]
        if x.notna().sum() < window:
            continue
        med = x.rolling(window, center=True, min_periods=min_p).median()
        mad = (x - med).abs().rolling(window, center=True, min_periods=min_p).median()
        local = MAD_TO_SD * mad
        # small-window MAD can collapse by chance; floor it at half the typical local scale
        scale = np.maximum(local, max(0.5 * float(local.median()), 1e-6))
        z[col] = ((x - med).abs() / scale).fillna(0.0)
    return z


def _isolated_spikes(x: pd.Series, z: pd.Series, threshold: float, max_len: int) -> pd.Series:
    """Mark short, extreme runs whose neighbours agree with each other.

    A real spike returns to the same level on both sides; a step change (e.g. a
    shutdown) does not, so it is never auto-corrected.
    """
    values = x.to_numpy(dtype=float)
    flag = (z > threshold).to_numpy()
    out = np.zeros(len(x), dtype=bool)
    i = 0
    n = len(x)
    while i < n:
        if not flag[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and flag[j + 1]:
            j += 1
        if j - i + 1 <= max_len and i > 0 and j < n - 1:
            left, right = values[i - 1], values[j + 1]
            run = values[i:j + 1]
            if np.isfinite(left) and np.isfinite(right) and np.isfinite(run).all():
                baseline = (left + right) / 2.0
                deviation = float(np.max(np.abs(run - baseline)))
                if abs(left - right) <= 0.5 * deviation:
                    out[i:j + 1] = True
        i = j + 1
    return pd.Series(out, index=x.index)


def clean_metrics(
    raw: pd.DataFrame,
    config: CleaningConfig | None = None,
    specs: Sequence[VariableSpec] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, CleaningReport]:
    """Return (clean dataframe, outlier mask, report). Index is the timestamp."""
    cfg = config or CleaningConfig()
    report = CleaningReport(rows_in=len(raw))
    df = to_typed_frame(raw)

    before = len(df)
    df = df[~df.index.duplicated(keep="first")].sort_index()
    report.duplicate_timestamps_removed = before - len(df)

    step = df.index.to_series().diff().median()
    report.step_seconds = float(step.total_seconds()) if pd.notna(step) else None
    if cfg.regularize and pd.notna(step) and step > pd.Timedelta(0):
        full = pd.date_range(df.index[0], df.index[-1], freq=step)
        if len(full) < 5 * len(df):  # guard against absurd expansion
            df = df.reindex(full)
            df.index.name = TIMESTAMP_COLUMN
            report.rows_added_by_regularization = len(full) - (before - report.duplicate_timestamps_removed)

    spec_by_name = {s.name: s for s in specs or []}
    for col in df.columns:
        x = df[col]
        invalid = ~np.isfinite(x.to_numpy(dtype=float)) & x.notna().to_numpy()
        spec = spec_by_name.get(col)
        if spec is not None:
            invalid |= ((x < spec.plausible_min) | (x > spec.plausible_max)).fillna(False).to_numpy()
        if invalid.any():
            report.invalid_values_nullified[col] = int(invalid.sum())
            df.loc[invalid, col] = np.nan

    z = hampel_zscores(df, cfg.outlier_window)
    mask = z > cfg.outlier_threshold
    report.outliers_flagged = {c: int(mask[c].sum()) for c in df.columns if mask[c].any()}
    if cfg.despike:
        for col in df.columns:
            spikes = _isolated_spikes(df[col], z[col], cfg.despike_threshold, cfg.max_spike_len)
            if spikes.any():
                report.spikes_corrected[col] = int(spikes.sum())
                df.loc[spikes, col] = np.nan

    missing_before = int(df.isna().sum().sum())
    if cfg.fill_method == "interpolate":
        df = df.interpolate(method="time", limit=cfg.fill_limit, limit_area="inside")
    else:
        df = df.ffill(limit=cfg.fill_limit)
    report.missing_before_fill = missing_before
    report.missing_filled = missing_before - int(df.isna().sum().sum())
    report.missing_after_fill = {c: int(df[c].isna().sum()) for c in df.columns if df[c].isna().any()}
    report.rows_out = len(df)
    return df, mask, report


def clean_events(events: pd.DataFrame | None) -> pd.DataFrame:
    """Normalise the event table: parse time, lowercase severity, fill blanks, drop duplicates."""
    columns = ["event_id", "timestamp", "component", "event_type", "severity", "description"]
    if events is None or events.empty:
        return pd.DataFrame(columns=columns)
    df = events.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True).dt.tz_localize(None)
    df = df.dropna(subset=["timestamp", "event_type"])
    for col, default in [("component", "unknown"), ("severity", "low"), ("description", "")]:
        if col not in df.columns:
            df[col] = default
        df[col] = df[col].fillna(default).astype(str)
    df["event_type"] = df["event_type"].astype(str).str.strip().str.lower().str.replace(" ", "_")
    df["severity"] = df["severity"].str.lower().where(lambda s: s.isin(VALID_SEVERITIES), "low")
    df = df.drop_duplicates(subset=["timestamp", "component", "event_type"]).sort_values(
        "timestamp", kind="stable").reset_index(drop=True)
    if "event_id" not in df.columns:
        df["event_id"] = [f"evt_{i + 1:04d}" for i in range(len(df))]
    df["event_id"] = df["event_id"].fillna("").astype(str)
    return df[columns]
```


## `backend/app/data/preprocessing/features.py`

```python
"""Leakage-safe feature engineering.

Every feature at time t uses only observations at times <= t (trailing windows
and positive shifts). Features never use labels. Originals stay untouched; all
engineered columns are added next to them in original units.

Component health indicators are simple, interpretable ratios against *design*
(nominal) values, not values learned from the data:
- health__cooling    = rolling mean coolant flow / nominal flow
- health__hydraulic  = rolling mean pressure / nominal pressure
- health__bearing    = 1 - (vibration / speed-expected vibration - 1) / 1.5, clipped to [0, 1]
- health__thermal    = (alarm limit - motor temp) / (alarm limit - nominal temp)
Indicators are NaN while the motor is stopped.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.data.variables import VARIABLE_BY_NAME

ALARM_TEMP_C = 85.0
VIBRATION_LIMIT_RATIO = 2.5
STOPPED_RPM_FRACTION = 0.3


@dataclass
class FeatureConfig:
    window: int = 10
    long_window: int = 60
    lags: tuple[int, ...] = (1, 2, 3)
    include_health: bool = True
    exclude: tuple[str, ...] = field(default_factory=tuple)


def _has(df: pd.DataFrame, *cols: str) -> bool:
    return all(c in df.columns for c in cols)


def feature_names(columns: list[str], cfg: FeatureConfig) -> list[str]:
    names: list[str] = []
    for c in columns:
        names += [f"{c}__roll_mean_{cfg.window}", f"{c}__roll_std_{cfg.window}",
                  f"{c}__ma_{cfg.long_window}", f"{c}__roc_1"]
        names += [f"{c}__lag_{k}" for k in cfg.lags]
    return names


def build_features(clean: pd.DataFrame, config: FeatureConfig | None = None) -> pd.DataFrame:
    """Return only the engineered columns, aligned to `clean`'s index."""
    cfg = config or FeatureConfig()
    cols = [c for c in clean.columns if c not in cfg.exclude]
    feats: dict[str, pd.Series] = {}
    w, lw = cfg.window, cfg.long_window
    for c in cols:
        x = clean[c]
        feats[f"{c}__roll_mean_{w}"] = x.rolling(w, min_periods=w).mean()
        feats[f"{c}__roll_std_{w}"] = x.rolling(w, min_periods=w).std()
        feats[f"{c}__ma_{lw}"] = x.rolling(lw, min_periods=lw).mean()
        feats[f"{c}__roc_1"] = x.diff(1)
        for k in cfg.lags:
            feats[f"{c}__lag_{k}"] = x.shift(k)
    out = pd.DataFrame(feats, index=clean.index)
    if cfg.include_health:
        out = pd.concat([out, _health_indicators(clean, w)], axis=1)
    return out


def _health_indicators(clean: pd.DataFrame, w: int) -> pd.DataFrame:
    nom = {k: v.nominal for k, v in VARIABLE_BY_NAME.items()}
    rm = lambda col: clean[col].rolling(w, min_periods=w).mean()  # noqa: E731
    running = (rm("motor_rpm") > STOPPED_RPM_FRACTION * nom["motor_rpm"]) if _has(clean, "motor_rpm") \
        else pd.Series(True, index=clean.index)
    out: dict[str, pd.Series] = {}
    if _has(clean, "coolant_flow_lpm"):
        out["health__cooling"] = (rm("coolant_flow_lpm") / nom["coolant_flow_lpm"]).clip(0, 1.5)
    if _has(clean, "hydraulic_pressure_bar"):
        out["health__hydraulic"] = (rm("hydraulic_pressure_bar") / nom["hydraulic_pressure_bar"]).clip(0, 1.5)
    if _has(clean, "motor_vibration_mm_s", "motor_rpm"):
        expected = nom["motor_vibration_mm_s"] * rm("motor_rpm") / nom["motor_rpm"]
        ratio = rm("motor_vibration_mm_s") / expected.replace(0, np.nan)
        out["health__bearing"] = (1 - (ratio - 1) / (VIBRATION_LIMIT_RATIO - 1)).clip(0, 1)
    if _has(clean, "motor_temp_c"):
        out["health__thermal"] = ((ALARM_TEMP_C - rm("motor_temp_c"))
                                  / (ALARM_TEMP_C - nom["motor_temp_c"])).clip(-1, 2)
    frame = pd.DataFrame(out, index=clean.index)
    return frame.where(running, np.nan)
```


## `backend/app/data/preprocessing/scaling.py`

```python
"""Robust scaling that keeps the original data intact and is invertible.

Parameters are stored with the dataset so later phases can scale for modelling
and convert results back to original units for explanations.
"""

from typing import Any

import numpy as np
import pandas as pd

MAD_TO_SD = 1.4826


class RobustScaler:
    """z = (x - median) / (1.4826 * MAD); falls back to std, then 1."""

    def __init__(self) -> None:
        self.center_: dict[str, float] = {}
        self.scale_: dict[str, float] = {}

    def fit(self, df: pd.DataFrame, columns: list[str] | None = None) -> "RobustScaler":
        for col in columns or list(df.columns):
            x = df[col].dropna()
            if x.empty:
                self.center_[col], self.scale_[col] = 0.0, 1.0
                continue
            med = float(x.median())
            scale = MAD_TO_SD * float((x - med).abs().median())
            if scale <= 1e-12:
                scale = float(x.std()) if len(x) > 1 else 0.0
            self.center_[col] = med
            self.scale_[col] = scale if scale > 1e-12 else 1.0
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        for col, center in self.center_.items():
            if col in out.columns:
                out[col] = (out[col] - center) / self.scale_[col]
        return out

    def inverse_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        for col, center in self.center_.items():
            if col in out.columns:
                out[col] = out[col] * self.scale_[col] + center
        return out

    def to_dict(self) -> dict[str, Any]:
        return {"method": "robust_median_mad", "center": self.center_, "scale": self.scale_}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RobustScaler":
        obj = cls()
        obj.center_ = {k: float(v) for k, v in data["center"].items()}
        obj.scale_ = {k: float(v) for k, v in data["scale"].items()}
        return obj


def finite_or_none(value: Any) -> float | None:
    """JSON-safe float (NaN/inf become None)."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if np.isfinite(f) else None
```


## `backend/app/data/storage/files.py`

```python
"""File storage for datasets: raw / processed / metadata folders.

Layout under `root`:
    raw/{id}_metrics.csv      raw metrics exactly as generated/uploaded
    raw/{id}_events.csv       event log
    raw/{id}_labels.csv       failure labels (evaluation only, synthetic data)
    processed/{id}_processed.csv   cleaned originals + engineered features
    metadata/{id}.json        dataset metadata, ground truth, quality report, scaler
"""

import json
import os
import re
import uuid
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.errors import NotFoundError

_ID_RE = re.compile(r"^ds_[0-9a-f]{12}$")
_RUN_RE = re.compile(r"^run_[0-9a-f]{12}$")
_CRUN_RE = re.compile(r"^crun_[0-9a-f]{12}$")
_IV_RE = re.compile(r"^(scn|sim)_[0-9a-f]{12}$")
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S"


class DatasetStorage:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        for sub in ("raw", "processed", "metadata", "anomalies", "causal", "interventions"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def new_id() -> str:
        return f"ds_{uuid.uuid4().hex[:12]}"

    @staticmethod
    def check_id(dataset_id: str) -> str:
        """Reject anything that is not one of our ids (prevents path traversal)."""
        if not _ID_RE.match(dataset_id):
            raise NotFoundError(f"Dataset '{dataset_id}' was not found.")
        return dataset_id

    def path(self, kind: str, dataset_id: str) -> Path:
        self.check_id(dataset_id)
        mapping = {
            "metrics": ("raw", f"{dataset_id}_metrics.csv"),
            "events": ("raw", f"{dataset_id}_events.csv"),
            "labels": ("raw", f"{dataset_id}_labels.csv"),
            "processed": ("processed", f"{dataset_id}_processed.csv"),
            "metadata": ("metadata", f"{dataset_id}.json"),
        }
        folder, name = mapping[kind]
        return self.root / folder / name

    def write_csv(self, kind: str, dataset_id: str, df: pd.DataFrame,
                  float_format: str | None = None) -> Path:
        target = self.path(kind, dataset_id)
        tmp = target.with_suffix(target.suffix + ".tmp")
        df.to_csv(tmp, index=False, date_format=TIMESTAMP_FORMAT, float_format=float_format)
        os.replace(tmp, target)
        return target

    def read_csv(self, kind: str, dataset_id: str, **kwargs: Any) -> pd.DataFrame:
        target = self.path(kind, dataset_id)
        if not target.exists():
            raise NotFoundError(f"No {kind} file for dataset '{dataset_id}'.")
        return pd.read_csv(target, **kwargs)

    def exists(self, kind: str, dataset_id: str) -> bool:
        return self.path(kind, dataset_id).exists()

    def write_json(self, dataset_id: str, data: dict[str, Any]) -> Path:
        target = self.path("metadata", dataset_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, target)
        return target

    def read_json(self, dataset_id: str) -> dict[str, Any]:
        target = self.path("metadata", dataset_id)
        if not target.exists():
            raise NotFoundError(f"Dataset '{dataset_id}' was not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete(self, dataset_id: str) -> None:
        for kind in ("metrics", "events", "labels", "processed", "metadata"):
            self.path(kind, dataset_id).unlink(missing_ok=True)

    # ---------------------------------------------------------- anomaly runs
    @staticmethod
    def new_run_id() -> str:
        return f"run_{uuid.uuid4().hex[:12]}"

    def run_path(self, run_id: str) -> Path:
        if not _RUN_RE.match(run_id):  # also blocks path traversal
            raise NotFoundError(f"Anomaly run '{run_id}' was not found.")
        return self.root / "anomalies" / f"{run_id}.json"

    def write_run(self, run_id: str, data: dict[str, Any]) -> Path:
        target = self.run_path(run_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
        os.replace(tmp, target)
        return target

    def read_run(self, run_id: str) -> dict[str, Any]:
        target = self.run_path(run_id)
        if not target.exists():
            raise NotFoundError(f"Anomaly run '{run_id}' was not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete_run(self, run_id: str) -> None:
        self.run_path(run_id).unlink(missing_ok=True)

    # ----------------------------------------------------------- causal runs
    @staticmethod
    def new_causal_run_id() -> str:
        return f"crun_{uuid.uuid4().hex[:12]}"

    def causal_path(self, run_id: str) -> Path:
        if not _CRUN_RE.match(run_id):  # also blocks path traversal
            raise NotFoundError(f"Causal run '{run_id}' was not found.")
        return self.root / "causal" / f"{run_id}.json"

    def write_causal(self, run_id: str, data: dict[str, Any]) -> Path:
        target = self.causal_path(run_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
        os.replace(tmp, target)
        return target

    def read_causal(self, run_id: str) -> dict[str, Any]:
        target = self.causal_path(run_id)
        if not target.exists():
            raise NotFoundError(f"Causal run '{run_id}' was not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete_causal(self, run_id: str) -> None:
        self.causal_path(run_id).unlink(missing_ok=True)

    # ----------------------------------------------------------- interventions (scenarios and simulations)
    @staticmethod
    def new_intervention_id(prefix: str) -> str:
        if prefix not in ("scn", "sim"):
            raise ValueError("prefix must be 'scn' or 'sim'")
        return f"{prefix}_{uuid.uuid4().hex[:12]}"

    def intervention_path(self, item_id: str) -> Path:
        if not _IV_RE.match(item_id):  # also blocks path traversal
            raise NotFoundError(f"Item '{item_id}' was not found.")
        return self.root / "interventions" / f"{item_id}.json"

    def write_intervention(self, item_id: str, data: dict[str, Any]) -> Path:
        target = self.intervention_path(item_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
        os.replace(tmp, target)
        return target

    def read_intervention(self, item_id: str) -> dict[str, Any]:
        target = self.intervention_path(item_id)
        if not target.exists():
            raise NotFoundError(f"Item '{item_id}' was not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete_intervention(self, item_id: str) -> None:
        self.intervention_path(item_id).unlink(missing_ok=True)
```


## `backend/app/data/validation/validator.py`

```python
"""Input validation for metric and event tables.

Validation never mutates data. It reports issues; the pipeline decides what to do:
errors stop ingestion, warnings are repaired or flagged during cleaning.
"""

from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np
import pandas as pd

from app.data.variables import TIMESTAMP_COLUMN, VariableSpec

MIN_ROWS = 20
MAX_COLUMNS = 500
HIGH_MISSING_FRACTION = 0.2
IRREGULAR_STEP_FRACTION = 0.05
VALID_SEVERITIES = {"low", "medium", "high", "critical"}
EVENT_REQUIRED = ("timestamp", "event_type")
EVENT_OPTIONAL = ("component", "severity", "description")


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    level: str  # "error" | "warning"
    message: str
    column: str | None = None
    count: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "level": self.level, "message": self.message,
                "column": self.column, "count": self.count}


@dataclass
class ValidationReport:
    issues: list[ValidationIssue] = field(default_factory=list)

    def add(self, code: str, level: str, message: str, column: str | None = None,
            count: int | None = None) -> None:
        self.issues.append(ValidationIssue(code, level, message, column, count))

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.level == "warning"]

    @property
    def is_valid(self) -> bool:
        return not self.errors


def validate_metrics(
    df: pd.DataFrame,
    *,
    specs: Sequence[VariableSpec] | None = None,
    required_columns: Sequence[str] = (TIMESTAMP_COLUMN,),
) -> ValidationReport:
    report = ValidationReport()
    if df is None or df.empty:
        report.add("empty_dataset", "error", "The dataset contains no rows.")
        return report
    if df.shape[1] > MAX_COLUMNS:
        report.add("too_many_columns", "error", f"More than {MAX_COLUMNS} columns.", count=df.shape[1])
        return report

    missing = [c for c in required_columns if c not in df.columns]
    for col in missing:
        report.add("missing_required_column", "error", f"Required column '{col}' is missing.", column=col)
    if TIMESTAMP_COLUMN in missing:
        return report

    value_cols = [c for c in df.columns if c != TIMESTAMP_COLUMN]
    if not value_cols:
        report.add("no_variables", "error", "No variable columns besides 'timestamp'.")
    if len(df) < MIN_ROWS:
        report.add("too_few_rows", "error", f"At least {MIN_ROWS} rows are required.", count=len(df))

    _check_timestamps(df, report)
    _check_values(df, value_cols, specs, report)

    dup_rows = int(df.duplicated().sum())
    if dup_rows:
        report.add("duplicate_rows", "warning", f"{dup_rows} fully duplicated rows.", count=dup_rows)
    return report


def _check_timestamps(df: pd.DataFrame, report: ValidationReport) -> None:
    parsed = pd.to_datetime(df[TIMESTAMP_COLUMN], errors="coerce", utc=True)
    bad = int(parsed.isna().sum())
    if bad:
        report.add("invalid_timestamps", "error", f"{bad} timestamps could not be parsed.",
                   column=TIMESTAMP_COLUMN, count=bad)
        return
    dup = int(parsed.duplicated().sum())
    if dup:
        report.add("duplicate_timestamps", "warning", f"{dup} duplicated timestamps.",
                   column=TIMESTAMP_COLUMN, count=dup)
    if not parsed.is_monotonic_increasing:
        report.add("unsorted_timestamps", "warning", "Timestamps are not sorted; they will be sorted.",
                   column=TIMESTAMP_COLUMN)
    diffs = parsed.drop_duplicates().sort_values().diff().dropna()
    if len(diffs) > 1:
        step = diffs.median()
        irregular = int((diffs != step).sum())
        if irregular / len(diffs) > IRREGULAR_STEP_FRACTION:
            report.add("irregular_sampling", "warning",
                       "Sampling interval is irregular for more than 5% of steps.", count=irregular)


def _check_values(df: pd.DataFrame, cols: list[str], specs: Sequence[VariableSpec] | None,
                  report: ValidationReport) -> None:
    spec_by_name = {s.name: s for s in specs or []}
    for col in cols:
        original = df[col]
        numeric = pd.to_numeric(original, errors="coerce")
        non_numeric = int((numeric.isna() & original.notna()
                           & (original.astype(str).str.strip() != "")).sum())
        if non_numeric:
            level = "error" if non_numeric / len(df) > 0.5 else "warning"
            report.add("non_numeric_values", level,
                       f"{non_numeric} non-numeric values in '{col}'.", column=col, count=non_numeric)
        if numeric.isna().all():
            report.add("all_missing", "error", f"Column '{col}' has no usable values.", column=col)
            continue
        inf = int(np.isinf(numeric.to_numpy(dtype=float, na_value=np.nan)).sum())
        if inf:
            report.add("infinite_values", "warning", f"{inf} infinite values in '{col}'.", column=col, count=inf)
        miss_frac = float(numeric.isna().mean())
        if miss_frac > HIGH_MISSING_FRACTION:
            report.add("high_missing_rate", "warning",
                       f"'{col}' is {miss_frac:.0%} missing.", column=col, count=int(numeric.isna().sum()))
        if numeric.nunique(dropna=True) <= 1:
            report.add("constant_column", "warning", f"'{col}' is constant.", column=col)
        spec = spec_by_name.get(col)
        if spec is not None:
            finite = numeric.replace([np.inf, -np.inf], np.nan)
            out = int(((finite < spec.plausible_min) | (finite > spec.plausible_max)).sum())
            if out:
                report.add("out_of_range", "warning",
                           f"{out} values of '{col}' outside plausible range "
                           f"[{spec.plausible_min}, {spec.plausible_max}] {spec.unit}.",
                           column=col, count=out)


def validate_events(df: pd.DataFrame | None) -> ValidationReport:
    report = ValidationReport()
    if df is None:
        return report
    for col in EVENT_REQUIRED:
        if col not in df.columns:
            report.add("missing_required_column", "error", f"Events file needs a '{col}' column.", column=col)
    if not report.is_valid:
        return report
    parsed = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
    bad = int(parsed.isna().sum())
    if bad:
        report.add("invalid_timestamps", "warning", f"{bad} events with unparseable timestamps will be dropped.",
                   column="timestamp", count=bad)
    if "severity" in df.columns:
        sev = df["severity"].dropna().astype(str).str.lower()
        unknown = int((~sev.isin(VALID_SEVERITIES)).sum())
        if unknown:
            report.add("unknown_severity", "warning",
                       f"{unknown} events have a severity outside {sorted(VALID_SEVERITIES)}.",
                       column="severity", count=unknown)
    return report
```


## `backend/app/data/variables.py`

```python
"""Variable catalogue for the synthetic industrial manufacturing system.

Roles follow docs/database_schema.md: kpi | controllable | exogenous | internal.
`plausible_min/max` are wide physical limits used only to flag impossible
readings (e.g. negative RPM); they are deliberately wider than fault values so
genuine failures are never treated as invalid data.
"""

from dataclasses import dataclass

TIMESTAMP_COLUMN = "timestamp"

# Latent fault nodes (never observed; used for ground truth and labels only).
FAULT_COOLING = "fault_cooling"
FAULT_PRESSURE = "fault_pressure"
FAULT_BEARING = "fault_bearing"
FAULT_SENSOR = "fault_sensor"
FAULT_NODES = (FAULT_COOLING, FAULT_PRESSURE, FAULT_BEARING, FAULT_SENSOR)


@dataclass(frozen=True)
class VariableSpec:
    name: str
    unit: str
    role: str
    component: str
    description: str
    plausible_min: float
    plausible_max: float
    nominal: float
    action_cost: float | None = None


INDUSTRIAL_VARIABLES: tuple[VariableSpec, ...] = (
    VariableSpec("load_setpoint_pct", "%", "controllable", "production_line",
                 "Commanded production load", 0, 100, 65, 1.0),
    VariableSpec("ambient_temp_c", "°C", "exogenous", "environment",
                 "Ambient air temperature", -10, 60, 27),
    VariableSpec("motor_rpm", "rpm", "internal", "motor",
                 "Motor shaft speed", 0, 2200, 1100),
    VariableSpec("coolant_flow_lpm", "L/min", "controllable", "cooling_system",
                 "Coolant flow rate", 0, 80, 40, 2.0),
    VariableSpec("coolant_temp_c", "°C", "internal", "cooling_system",
                 "Coolant temperature", 0, 100, 30),
    VariableSpec("motor_temp_c", "°C", "internal", "motor",
                 "Motor winding temperature (temperature sensor)", 0, 150, 70),
    VariableSpec("motor_vibration_mm_s", "mm/s", "internal", "motor",
                 "Motor vibration RMS velocity (vibration sensor)", 0, 30, 1.8),
    VariableSpec("hydraulic_pressure_bar", "bar", "controllable", "hydraulic_pump",
                 "Hydraulic line pressure (pressure sensor)", 0, 250, 150, 3.0),
    VariableSpec("conveyor_speed_mps", "m/s", "internal", "conveyor_belt",
                 "Conveyor belt speed", 0, 3, 1.5),
    VariableSpec("power_kw", "kW", "internal", "motor",
                 "Electrical power consumption (power monitor)", 0, 60, 16.7),
    VariableSpec("production_output_upm", "units/min", "kpi", "conveyor_belt",
                 "Production output", 0, 80, 36),
)

METRIC_COLUMNS: tuple[str, ...] = tuple(v.name for v in INDUSTRIAL_VARIABLES)
VARIABLE_BY_NAME: dict[str, VariableSpec] = {v.name: v for v in INDUSTRIAL_VARIABLES}


def specs_for_columns(columns: list[str] | tuple[str, ...]) -> list[VariableSpec]:
    """Known columns get their catalogue spec; unknown columns get a generic one."""
    specs: list[VariableSpec] = []
    for name in columns:
        if name in VARIABLE_BY_NAME:
            specs.append(VARIABLE_BY_NAME[name])
        else:
            specs.append(
                VariableSpec(name, "", "internal", "unknown", "Uploaded variable",
                             float("-inf"), float("inf"), float("nan"))
            )
    return specs
```


## `backend/app/database/session.py`

```python
"""Database engine and session factory."""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.orm import Base


def make_engine(url: str) -> Engine:
    """Create an engine and make sure the tables exist."""
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool  # one shared in-memory DB (tests)
    engine = create_engine(url, **kwargs)
    Base.metadata.create_all(engine)
    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
```


## `backend/app/evaluation/__init__.py`

```python
"""Phase 9: benchmark and robustness framework (synthetic data only; the true generator is used solely for scoring)."""
```


## `backend/app/evaluation/baselines.py`

```python
"""Simple baselines used for comparison. They see the same cleaned data as the engines, never the ground truth."""

import numpy as np
import pandas as pd


def threshold_alarms(frame: pd.DataFrame, train_steps: int, k: float = 3.0) -> pd.Series:
    """Alarm on any row where some variable is more than k standard deviations from its training-period mean.

    Not context-aware: a legitimate load or ambient change counts as an alarm. That is the point of the comparison.
    """
    x = frame.apply(pd.to_numeric, errors="coerce")
    ref = x.iloc[:train_steps]
    z = (x - ref.mean()) / ref.std(ddof=0).replace(0, np.nan)
    return (z.abs() > k).any(axis=1).fillna(False)


def correlation_ranking(frame: pd.DataFrame, mask: np.ndarray, variables: list[str]) -> list[str]:
    """Rank the incident's variables by total absolute correlation with the other incident variables, using only
    baseline (healthy) rows. A hub in the correlation structure is guessed to be the root. No direction, no lag."""
    if len(variables) < 2:
        return list(variables)
    sub = frame.loc[mask, variables].apply(pd.to_numeric, errors="coerce")
    c = sub.corr().abs().fillna(0.0)
    score = {v: float(c.loc[v].drop(v).sum()) for v in variables}
    return sorted(variables, key=lambda v: -score[v])
```


## `backend/app/evaluation/conditions.py`

```python
"""Evaluation conditions: how a clean synthetic run is degraded, with the injected ground truth kept for scoring.

Every condition is deterministic given (seed, condition). Nothing here is visible to the engines under test.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import GeneratedDataset, generate

PLANT_INPUTS = ("load_setpoint_pct", "ambient_temp_c")
CONDITIONS = ("base", "noise_high", "missing_10pct", "sensor_faults", "ambient_shift")
DESCRIPTIONS = {
    "base": "Default generator settings (0.4% missing, 0.1% spikes).",
    "noise_high": "Extra Gaussian noise added to every non-input sensor, sd = the sensor's own robust one-step noise level "
                  "(roughly doubles the short-term noise variance). Ground truth and true states untouched.",
    "missing_10pct": "10% of values missing at random plus longer gaps (3, 5, 10, 30 steps).",
    "sensor_faults": "10 injected sensor faults in normal periods (2 each: frozen, spike, drift, bias, disconnect) on non-input sensors.",
    "ambient_shift": "Sudden persistent +6 C shift of the true ambient temperature half-way through the series (distribution shift).",
}
KINDS = ("frozen", "spike", "drift", "bias", "disconnect")


@dataclass
class Injection:
    variable: str
    kind: str
    start: pd.Timestamp
    end: pd.Timestamp


@dataclass
class Prepared:
    data: GeneratedDataset
    raw: pd.DataFrame
    condition: str
    injections: list[Injection] = field(default_factory=list)


def prepare(seed: int, n_steps: int, condition: str) -> Prepared:
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition {condition}")
    kw: dict = {}
    if condition == "missing_10pct":
        kw = {"missing_rate": 0.10, "gap_lengths": (3, 5, 10, 30)}
    if condition == "ambient_shift":
        kw = {"ambient_shift_c": 6.0, "ambient_shift_at": 0.5}
    data = generate(GeneratorConfig(seed=seed, n_steps=n_steps, **kw))
    raw = data.metrics_raw.copy()
    rng = np.random.default_rng([seed, 9091, CONDITIONS.index(condition)])
    inj: list[Injection] = []
    sensors = [c for c in raw.columns if c != "timestamp" and c not in PLANT_INPUTS]
    if condition == "noise_high":
        for c in sensors:
            d = raw[c].astype(float).diff().dropna()
            sd = 1.4826 * float(np.nanmedian(np.abs(d - np.nanmedian(d)))) / np.sqrt(2.0)
            raw[c] = raw[c].astype(float) + rng.normal(0.0, sd, len(raw))
    if condition == "sensor_faults":
        inj = _inject(raw, data, sensors, rng)
    return Prepared(data, raw, condition, inj)


def _inject(raw: pd.DataFrame, data: GeneratedDataset, sensors: list[str], rng: np.random.Generator) -> list[Injection]:
    lab = data.labels
    ts = pd.DatetimeIndex(pd.to_datetime(lab["timestamp"]))
    normal = (lab["scenario"].astype(str).to_numpy() == "normal") & ~lab["is_abnormal"].astype(bool).to_numpy()
    n = len(lab)
    # window must be clear of any fault / maintenance / transition by a 200-row margin on both sides
    clear = np.convolve((~normal).astype(float), np.ones(401), mode="same") == 0
    clear[: int(0.15 * n)] = False  # keep the training region free of injected faults
    clear[n - 300:] = False  # the window and its margin must fit inside the series
    candidates = np.flatnonzero(clear)
    rts = pd.DatetimeIndex(pd.to_datetime(raw["timestamp"]))
    kinds = [k for k in KINDS for _ in range(2)]
    rng.shuffle(kinds)
    out: list[Injection] = []
    used: list[int] = []
    for k, kind in enumerate(kinds):
        for _ in range(200):
            s = int(rng.choice(candidates))
            if all(abs(s - u) > 500 for u in used):
                break
        else:
            continue
        used.append(s)
        var = sensors[(k + int(rng.integers(0, len(sensors)))) % len(sensors)]
        sd = float(np.nanstd(raw.loc[rts.isin(ts[normal]), var].astype(float)))
        length = {"frozen": 40, "spike": 1, "drift": 120, "bias": 100, "disconnect": 30}[kind]
        e = min(s + length - 1, n - 1)
        sel = np.asarray((rts >= ts[s]) & (rts <= ts[e]))
        col = raw[var].astype(float).to_numpy().copy()
        idx = np.flatnonzero(sel)
        if kind == "frozen":
            col[idx] = col[idx[0]]
        elif kind == "spike":
            col[idx] = col[idx] + 15.0 * sd
        elif kind == "drift":
            col[idx] = col[idx] + 4.0 * sd * np.minimum(np.arange(len(idx)) / 80.0, 1.0)
        elif kind == "bias":
            col[idx] = col[idx] + 3.0 * sd
        else:
            col[idx] = np.nan
        raw[var] = col
        out.append(Injection(var, kind, ts[s], ts[e]))
    return out
```


## `backend/app/evaluation/report.py`

```python
"""Aggregate Phase 9 job files into the three markdown reports. Reads only what the runner wrote; invents nothing.

    python -m app.evaluation.report --in-dir ../evaluation/phase9 --out-dir ../evaluation
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from app.evaluation.conditions import CONDITIONS, DESCRIPTIONS
from app.intervention.evaluation import IncidentEval, summarise

ENS = "ensemble"
THR = "threshold_3sigma (baseline)"


def load(in_dir: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((in_dir / "raw").glob("*.json"))]


def _f(x, d=2):
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def _p(x):
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.0%}"


def _rng(vals, d=2):
    v = [x for x in vals if x is not None and not (isinstance(x, float) and np.isnan(x))]
    return "-" if not v else f"{np.mean(v):.{d}f} [{np.min(v):.{d}f} - {np.max(v):.{d}f}]"


def ok(jobs):
    return [j for j in jobs if not j.get("error")]


def of(jobs, cond):
    return [j for j in ok(jobs) if j["condition"] == cond]


def _calib(pairs):
    """Brier score and 5-bin ECE of predicted P(target met) against the oracle outcome."""
    if not pairs:
        return None, None, 0
    p = np.array([a for a, _ in pairs], float)
    y = np.array([b for _, b in pairs], float)
    brier = float(np.mean((p - y) ** 2))
    bins = np.minimum((p * 5).astype(int), 4)
    ece = float(sum(abs(p[bins == k].mean() - y[bins == k].mean()) * (bins == k).sum() for k in range(5) if (bins == k).any()) / len(p))
    return brier, ece, len(p)


def incidents(jobs, mode):
    out = []
    for j in ok(jobs):
        for r in j["incidents"]:
            d = r.get(mode)
            if d and "skipped" not in d:
                out.append((j, r, d))
    return out


def inc_summary(jobs, mode):
    rows = incidents(jobs, mode)
    evs = [IncidentEval.model_validate(d) for _, _, d in rows]
    s = summarise(evs) if evs else None
    safety = [d["true_safety"]["violated"] for _, _, d in rows if d.get("true_safety")]
    cost_pairs = [(d["selected_cost"], d["naive_restore_cost"]) for _, _, d in rows if d.get("selected_cost") and d.get("naive_restore_cost")]
    # only status 'optimal': there P(met) refers to ALL targets, the same event the oracle checks. For 'partial' the engine
    # already says some target is unreachable, so P(all met) is not comparable with the oracle's reachable-target check.
    pairs = [(d["predicted_probability"], float(d["true_met"])) for _, _, d in rows
             if d.get("status") == "optimal" and d.get("predicted_probability") is not None and d.get("true_met") is not None]
    br, ece, n = _calib(pairs)
    return {"n": len(evs), "summary": s, "safety_viol": (sum(safety), len(safety)), "brier": br, "ece": ece, "calib_n": n,
            "evs": evs, "rows": rows}


def anomaly_table(jobs, methods=None):
    names = sorted({m for j in ok(jobs) for m in j["anomaly"]})
    names = [m for m in (methods or names) if m in names]
    L = ["| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |", "|---|---|---|---|---|---|---|---|"]
    for m in names:
        g = lambda k: [j["anomaly"][m][k] for j in ok(jobs) if m in j["anomaly"]]  # noqa: E731
        L.append(f"| {m} | {_rng(g('precision'))} | {_rng(g('recall'))} | {_rng(g('f1'))} | {_rng(g('false_positive_rate'), 4)} | "
                 f"{_rng(g('episode_recall'))} | {_rng(g('mean_latency_steps'), 1)} | {_f(np.mean(g('false_alarm_episodes')), 1)} |")
    return "\n".join(L)


def graph_table(jobs):
    names = []
    for j in ok(jobs):
        for g in j["causal_graph"]:
            if g["method"] not in names:
                names.append(g["method"])
    L = ["| Method | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction accuracy |", "|---|---|---|---|---|---|---|"]
    for m in names:
        rows = [g for j in ok(jobs) for g in j["causal_graph"] if g["method"] == m]
        L.append(f"| {m} | {_rng([r['skeleton_precision'] for r in rows])} | {_rng([r['skeleton_recall'] for r in rows])} | "
                 f"{_rng([r['skeleton_f1'] for r in rows])} | {_rng([r['directed_f1'] for r in rows])} | "
                 f"{_rng([r['shd'] for r in rows], 1)} | {_rng([r['direction_accuracy'] for r in rows])} |")
    return "\n".join(L)


def rootcause(jobs):
    rcs = [j["root_cause"] for j in ok(jobs) if j.get("root_cause")]
    n = sum(r["n_episodes"] for r in rcs)
    if not n:
        return None
    w = lambda k: sum(r[k] * r["n_episodes"] for r in rcs) / n  # noqa: E731
    ch = [r["baseline_correlation_hub"] for r in rcs if r.get("baseline_correlation_hub", {}).get("n")]
    nc = sum(c["n"] for c in ch)
    cw = lambda k: (sum(c[k] * c["n"] for c in ch) / nc) if nc else None  # noqa: E731
    return {"n": n, "engine": (w("top1_accuracy"), w("top3_accuracy"), w("mean_reciprocal_rank")),
            "peak": (w("baseline_most_anomalous_top1"), None, w("baseline_most_anomalous_mrr")),
            "onset": (w("baseline_earliest_onset_top1"), None, w("baseline_earliest_onset_mrr")),
            "corr": (cw("top1"), cw("top3"), cw("mrr")), "n_corr": nc,
            "false_incidents": sum(r["false_incidents"] for r in rcs)}


def rc_table(jobs):
    r = rootcause(jobs)
    if not r:
        return "_no episodes_"
    L = [f"{r['n']} fault episodes pooled over {len(ok(jobs))} runs; {r['false_incidents']} false incidents.", "",
         "| Ranker | Top-1 | Top-3 | MRR |", "|---|---|---|---|"]
    for name, k in (("Engine (rank_root_causes)", "engine"), ("Baseline: most anomalous sensor", "peak"),
                    ("Baseline: earliest onset", "onset"), ("Baseline: correlation hub", "corr")):
        t1, t3, mrr = r[k]
        L.append(f"| {name} | {_p(t1)} | {_p(t3)} | {_f(mrr)} |")
    return "\n".join(L)


def rc_by_scenario(jobs):
    agg: dict[str, dict] = defaultdict(lambda: {"n": 0, "eng1": 0, "eng3": 0, "peak1": 0, "onset1": 0, "none": 0})
    for j in ok(jobs):
        for e in (j.get("root_cause") or {}).get("per_episode", []):
            a = agg[e["name"]]
            a["n"] += 1
            a["eng1"] += int(e["top1_hit"]); a["eng3"] += int(e["top3_hit"])
            a["peak1"] += int(e["baseline_most_anomalous_rank"] == 1); a["onset1"] += int(e["baseline_earliest_onset_rank"] == 1)
            a["none"] += int(e["incident_id"] is None)
    L = ["| Scenario | Episodes | Engine top-1 | Engine top-3 | Most-anomalous top-1 | Earliest-onset top-1 | Episodes with no incident |", "|---|---|---|---|---|---|---|"]
    for k, a in sorted(agg.items()):
        L.append(f"| {k} | {a['n']} | {a['eng1']}/{a['n']} | {a['eng3']}/{a['n']} | {a['peak1']}/{a['n']} | {a['onset1']}/{a['n']} | {a['none']} |")
    return "\n".join(L)


def intervention_table(jobs):
    A, F = inc_summary(jobs, "adaptive"), inc_summary(jobs, "fixed")
    if not A["n"]:
        return "_no incidents_", A, F
    a, f = A["summary"], F["summary"]
    row = lambda name, k, fm=_p: f"| {name} | {fm(a[k])} | {fm(f[k] if f else None)} |"  # noqa: E731
    sv = lambda x: f"{x[0]}/{x[1]}" if x[1] else "-"  # noqa: E731

    def counts(I):
        ev = I["evs"]
        opt = [e for e in ev if e.status == "optimal" and e.true_met is not None]
        par = [e for e in ev if e.status == "partial" and e.true_met is not None]
        inf = [e for e in ev if e.status == "infeasible" and not e.baseline_true_met]
        inf_all = [e for e in ev if e.status == "infeasible"]
        return (f"optimal met {sum(bool(e.true_met) for e in opt)}/{len(opt)}; partial met {sum(bool(e.true_met) for e in par)}/{len(par)}; "
                f"infeasible confirmed (real problems) {sum(not e.oracle_feasible for e in inf)}/{len(inf)}; "
                f"infeasible on incidents where the oracle says the targets were already met {len(inf_all) - len(inf)}/{len(inf_all)}")
    L = [f"Incidents: adaptive n={A['n']}, fixed n={F['n']} (pooled over runs).", "",
         "| Metric | Phase 7 (adaptive offset) | Phase 5 (fixed offset) |", "|---|---|---|",
         f"| Status optimal / partial / infeasible | {a['status_counts']['optimal']} / {a['status_counts']['partial']} / {a['status_counts']['infeasible']} | "
         f"{f['status_counts']['optimal']} / {f['status_counts']['partial']} / {f['status_counts']['infeasible']} |",
         row("Target achievement, status optimal (oracle-verified)", "target_achievement_rate_oracle"),
         row("Target achievement, status partial (reachable targets)", "partial_reachable_target_achievement_oracle"),
         row("Partial: reduction of the worst true deviation", "partial_worst_deviation_reduction"),
         row("False assurance (engine says met, oracle says not)", "false_assurance_rate"),
         row("Infeasible claims confirmed by the oracle", "infeasible_claims_confirmed_real"),
         f"| True safety-limit violation of the recommendation | {sv(A['safety_viol'])} | {sv(F['safety_viol'])} |",
         f"| Raw counts | {counts(A)} | {counts(F)} |",
         row("Effect sign accuracy", "effect_sign_accuracy"),
         row("Effect error, mean abs, % of nominal", "effect_abs_error_pct_of_nominal", _f),
         row("Forecast MAE at 30 steps, % of nominal (engine)", "baseline_forecast_mae_pct_30", _f),
         row("Forecast MAE at 30 steps, % of nominal (persistence baseline)", "persistence_mae_pct_30", _f),
         row("Cost vs restore-all-to-nominal (ratio, both meet target)", "cost_vs_restore_all_nominal", _f),
         row("Restore-all-to-nominal meets target (oracle, real problems)", "restore_all_meets_target_rate"),
         f"| Brier score of P(target met), status optimal only | {_f(A['brier'], 3)} (n={A['calib_n']}) | {_f(F['brier'], 3)} (n={F['calib_n']}) |",
         f"| Expected calibration error (5 bins), status optimal only | {_f(A['ece'], 3)} | {_f(F['ece'], 3)} |"]
    return "\n".join(L), A, F


def confidence_table(jobs):
    rows = incidents(jobs, "adaptive")
    by: dict[str, list] = defaultdict(list)
    for j, r, d in rows:
        c = d.get("confidence") or {}
        if c.get("overall"):
            by[c["overall"]].append((d, r))
    L = ["| Overall level | Incidents | Recommendation met target (oracle) | Recommendation made (not infeasible) | Root cause top-1 correct |",
         "|---|---|---|---|---|"]
    for lv in ("high", "medium", "low", "insufficient"):
        v = by.get(lv, [])
        if not v:
            L.append(f"| {lv} | 0 | - | - | - |")
            continue
        made = [x for x, _ in v if x.get("true_met") is not None]
        met = sum(1 for x in made if x["true_met"])
        rc = [r["root_top1_correct"] for _, r in v if r.get("root_top1_correct") is not None]
        L.append(f"| {lv} | {len(v)} | {met}/{len(made)} ({_p(met / len(made) if made else None)}) | {len(made)}/{len(v)} | "
                 f"{sum(rc)}/{len(rc)} ({_p(sum(rc) / len(rc) if rc else None)}) |")
    byrun: dict[str, list] = defaultdict(list)
    for j, r, d in rows:
        c = d.get("confidence") or {}
        if c.get("run_overall") and r.get("root_top1_correct") is not None:
            byrun[c["run_overall"]].append(r["root_top1_correct"])
    L += ["", "Run-level reliability (data quality + anomaly + causal + root cause) against root-cause correctness:", "",
          "| Run level | Incidents | Root cause top-1 correct |", "|---|---|---|"]
    for lv in ("high", "medium", "low", "insufficient"):
        v = byrun.get(lv, [])
        L.append(f"| {lv} | {len(v)} | {sum(v)}/{len(v)} ({_p(sum(v) / len(v) if v else None)}) |" if v else f"| {lv} | 0 | - |")
    return "\n".join(L)


def sensor_table(jobs):
    js = [j for j in ok(jobs) if j["condition"] == "sensor_faults"]
    if not js:
        return "_sensor_faults condition not run_"
    agg: dict[str, dict] = defaultdict(lambda: {"n": 0, "flagged": 0, "exact": 0, "corr": 0, "ver": defaultdict(int), "alarm_e": 0, "alarm_t": 0})
    for j in js:
        for k, d in j["sensor"]["per_kind"].items():
            a = agg[k]
            a["n"] += d["n"]; a["flagged"] += d["flagged"]; a["exact"] += d["kind_exact"]; a["corr"] += d.get("corrected_by_ingestion", 0)
            for v, c in d["verdicts"].items():
                a["ver"][v] += c
        for m, key in ((ENS, "alarm_e"), (THR, "alarm_t")):
            for k, d in j.get("alarm_rate_in_injections", {}).get(m, {}).items():
                agg[k][key] += d["alarmed"]
    L = ["| Injected fault | Injected | Corrected by ingestion | Flagged by diagnostics | Right kind | Anomaly engine alarmed | Threshold baseline alarmed | Propagation verdicts on matches |",
         "|---|---|---|---|---|---|---|---|"]
    for k in ("frozen", "spike", "drift", "bias", "disconnect"):
        a = agg.get(k)
        if not a or not a["n"]:
            continue
        ver = ", ".join(f"{v}: {c}" for v, c in a["ver"].items()) or "-"
        L.append(f"| {k} | {a['n']} | {a['corr'] if k == 'spike' else '-'} | {a['flagged']}/{a['n']} | {a['exact']}/{a['n']} | "
                 f"{a['alarm_e']}/{a['n']} | {a['alarm_t']}/{a['n']} | {ver} |")
    sp = sum(j["sensor"]["spurious_flags"] for j in js)
    hr = sum(j["sensor"]["healthy_rows"] for j in js)
    L += ["", f"Spurious flags (not near an injection, lying wholly in healthy rows): {sp} over {hr} healthy rows ({1000 * sp / max(hr, 1):.2f} per 1000)."]
    return "\n".join(L)


def system_table(jobs):
    js = ok(jobs)
    stages = sorted({s for j in js for s in j["system"]["stage_seconds"]})
    L = ["| Stage (per run of 10,000 rows) | Mean s | P95 s | Max s |", "|---|---|---|---|"]
    for s in stages:
        v = [j["system"]["stage_seconds"][s] for j in js if s in j["system"]["stage_seconds"]]
        L.append(f"| {s} | {np.mean(v):.2f} | {np.percentile(v, 95):.2f} | {np.max(v):.2f} |")
    pi = [j["system"]["stage_seconds"]["optimization_adaptive"] / max(j["system"]["n_incidents"], 1) for j in js if j["system"]["n_incidents"]]
    if pi:
        L.append(f"| optimization, adaptive, per incident (full search, uncached) | {np.mean(pi):.2f} | {np.percentile(pi, 95):.2f} | {np.max(pi):.2f} |")
    L.append("")
    L.append("Optimization rows above are the sum over all failure incidents of a run (mean %.1f incidents per run)." % np.mean([j["system"]["n_incidents"] for j in js]))
    L.append("")
    L.append("| Whole job | Mean s | P95 s | Max s |")
    L.append("|---|---|---|---|")
    tot = [j["system"]["total_seconds"] for j in js]
    rss = [j["system"]["peak_rss_mb"] for j in js]
    L.append(f"| incl. both optimizer modes and oracle scoring | {np.mean(tot):.1f} | {np.percentile(tot, 95):.1f} | {np.max(tot):.1f} |")
    L += ["", f"Peak resident memory of a worker process: mean {np.mean(rss):.0f} MB, max {np.max(rss):.0f} MB "
              "(a worker handles several jobs in turn, so this is a high-water mark, not a per-job figure).",
          f"Pipeline job failures (exceptions): {sum(1 for j in jobs if j.get('error'))} of {len(jobs)}."]
    return "\n".join(L)


def api_section(in_dir: Path):
    p = in_dir / "api_benchmark.json"
    if not p.exists():
        return "_API benchmark not run._"
    d = json.loads(p.read_text())
    L = ["| Endpoint | First call s | n | Mean ms | P95 ms | Max ms | Failures |", "|---|---|---|---|---|---|---|"]
    for r in d["api"]:
        L.append(f"| {r['endpoint']} | {_f(r.get('cold_s'))} | {r.get('n', '-')} | {_f(r.get('mean_ms'), 1)} | {_f(r.get('p95_ms'), 1)} | "
                 f"{_f(r.get('max_ms'), 1)} | {r.get('failures', '-')} |")
    row = next((r for r in d["api"] if "failures" in r), None)
    L += ["", (f"API failures: {row['failures']} of {row['n']} repeated GET calls returned HTTP >= 400. " if row else "") +
          "Every POST in the benchmark is asserted to return HTTP < 400 and the run would have aborted otherwise. "
          "A single-client, in-process test (FastAPI TestClient); it says nothing about concurrent load."]
    return "\n".join(L)


HEAD = ("**Scope.** Synthetic data only; a plant simulator with known structural equations produced both the data and the "
        "ground truth. Results say how the methods behave on this simulator, not on a real plant. ")


def header(jobs, in_dir):
    seeds = sorted({j["seed"] for j in jobs})
    return (f"Seeds: {', '.join(map(str, seeds))} (new seeds, not used for tuning or diagnosis in earlier phases). "
            f"{len(ok(jobs))} of {len(jobs)} runs completed. Rows per run: {jobs[0].get('n_steps', 10000) if ok(jobs) else '-'}. "
            "Per-seed raw outputs: `evaluation/phase9/raw/`. Cells show mean [min - max] across runs unless stated.")


def benchmark(jobs, in_dir):
    b = of(jobs, "base")
    it, _, _ = intervention_table(b)
    L = ["# Benchmark report (base condition)", "", HEAD, header(b, in_dir), "",
         "## 1. Anomaly detection", "", "Precision, recall, F1 and false-positive rate are per row on monitored (post-training) data; "
         "detection delay is the mean number of steps from fault onset to the first alarm. The threshold row is a baseline "
         "(any variable beyond 3 sd of the training mean; not context-aware).", "", anomaly_table(b), "",
         "## 2. Causal discovery", "", graph_table(b), "",
         "## 3. Root-cause ranking", "", rc_table(b), "",
         "Per scenario (a multi-fault episode has several true roots; top-1 counts a hit on any of them):", "", rc_by_scenario(b), "",
         "## 4. Intervention and optimization (oracle-verified)", "", it, "",
         "## 5. System", "", system_table(b), "", "### API (separate benchmark run)", "", api_section(in_dir), ""]
    return "\n".join(L)


def robustness(jobs, in_dir):
    L = ["# Robustness report", "", HEAD, header(jobs, in_dir), "",
         "Each condition degrades the same family of runs differently; ground truth always comes from the generator, never from the degraded data.", ""]
    for c in CONDITIONS:
        L.append(f"- **{c}**: {DESCRIPTIONS[c]}")
    L += ["", "## Headline metrics by condition", "",
          "| Condition | Runs | Anomaly F1 | Anomaly FPR | Detection delay (steps) | Edge F1 (skeleton) | SHD | Root cause top-1 | Partial/optimal target met (oracle) | Safety violations |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for c in CONDITIONS:
        js = of(jobs, c)
        if not js:
            continue
        pcm = [g for j in js for g in j["causal_graph"] if g["method"] == "pcmci_lite"]
        r = rootcause(js)
        A = inc_summary(js, "adaptive")
        s = A["summary"]
        met = [(d["true_met"]) for _, _, d in A["rows"] if d.get("true_met") is not None]
        sv = A["safety_viol"]
        L.append(f"| {c} | {len(js)} | {_rng([j['anomaly'][ENS]['f1'] for j in js])} | {_rng([j['anomaly'][ENS]['false_positive_rate'] for j in js], 4)} | "
                 f"{_rng([j['anomaly'][ENS]['mean_latency_steps'] for j in js], 1)} | {_rng([g['skeleton_f1'] for g in pcm])} | "
                 f"{_rng([g['shd'] for g in pcm], 1)} | {_p(r['engine'][0]) if r else '-'} | "
                 f"{sum(met)}/{len(met)} ({_p(sum(met) / len(met) if met else None)}) | {sv[0]}/{sv[1]} |")
    L += ["", "Failed runs (exceptions), if any:", ""]
    bad = [j for j in jobs if j.get("error")]
    L += [f"- {j['condition']} seed {j['seed']}: {j['error']}" for j in bad] or ["- none"]
    for c in CONDITIONS:
        js = of(jobs, c)
        if not js:
            continue
        L += ["", f"## Condition: {c}", "", DESCRIPTIONS[c], "", "### Anomaly detection", "", anomaly_table(js, [ENS, THR]), "",
              "### Root-cause ranking", "", rc_table(js), ""]
        if c == "sensor_faults":
            L += ["### Sensor-fault diagnostics", "", sensor_table(jobs), "",
                  "Read with `docs/data_quality.md`: only some faults are distinguishable from a physical change; the table shows how "
                  "many the diagnostics caught here, not a guarantee.", ""]
    return "\n".join(L)


def comparison(jobs, in_dir):
    it, A, F = intervention_table(jobs)
    L = ["# Comparison report: engine vs baselines", "", HEAD, header(jobs, in_dir), "",
         "All conditions and seeds pooled (runs: " + ", ".join(f"{c} {len(of(jobs, c))}" for c in CONDITIONS) + "). "
         "The same table restricted to the base condition is in `benchmark_report.md`.", "",
         "## Anomaly detection vs simple threshold", "", anomaly_table(jobs), "",
         "## Causal graph vs correlation and Granger baselines", "", graph_table(jobs), "",
         "## Root-cause ranking vs baselines", "", rc_table(jobs), "",
         "Per scenario:", "", rc_by_scenario(jobs), "",
         "## Optimizer: Phase 7 vs Phase 5 vs naive actions", "", it, "",
         "## Does the confidence level mean anything? (oracle-verified outcomes)", "",
         "Level is the engine's evidence index (not a probability). A useful level should separate outcomes: high should succeed "
         "more often than low. Small cells are noisy; read the counts.", "", confidence_table(jobs), ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--in-dir", type=Path, default=Path("../evaluation/phase9"))
    ap.add_argument("--out-dir", type=Path, default=Path("../evaluation"))
    a = ap.parse_args(argv)
    jobs = load(a.in_dir)
    if not ok(jobs):
        raise SystemExit("no completed jobs found")
    for name, fn in (("benchmark_report.md", benchmark), ("robustness_report.md", robustness), ("comparison_report.md", comparison)):
        (a.out_dir / name).write_text(fn(jobs, a.in_dir), encoding="utf-8")
        print("wrote", a.out_dir / name)


if __name__ == "__main__":
    main()
```


## `backend/app/evaluation/run.py`

```python
"""Phase 9 evaluation runner.

    python -m app.evaluation.run --seeds 71717 72727 --conditions base noise_high --out-dir ../evaluation/phase9 [--workers 2]

One job = (seed, condition). Each job writes <out-dir>/raw/<condition>_seed<seed>.json. Aggregation and the markdown
reports are produced by app.evaluation.report from those files. Nothing is invented: every number in the reports is
read from these job files.
"""

import argparse
import json
import os
import resource
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import ENSEMBLE, AnomalyEngine
from app.anomaly.evaluation import evaluate as anomaly_evaluate
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import discover
from app.causal.evaluation import evaluate_all
from app.causal.rootcause import rank_root_causes
from app.data.generators.industrial import LABEL_COLUMNS
from app.data.ingestion.pipeline import run_pipeline
from app.evaluation.baselines import correlation_ranking, threshold_alarms
from app.evaluation.conditions import CONDITIONS, Prepared, prepare
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.evaluation import Oracle, evaluate_incident
from app.intervention.model import Imposed, ModelError
from app.intervention.optimizer import optimize
from app.reliability.confidence import ReliabilityConfig, assess_run
from app.reliability.recommendation import assess_intervention, assess_optimization, backtest, combine
from app.reliability.sensors import diagnose

KIND_MATCH = {"frozen": {"frozen_or_filled"}, "spike": {"spike"}, "drift": {"drift", "level_shift"},
              "bias": {"level_shift", "drift"}, "disconnect": {"missing"}}


def _rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def _true_safety_violation(engine: InterventionEngine, oracle: Oracle, interventions) -> dict:
    """Does the TRUE (oracle) settled state of the recommended scenario leave the illustrative predicted limits?"""
    imp = [Imposed(i.variable, i.current_value, i.proposed_value, i.start_step, i.ramp_steps) for i in interventions]
    vals = oracle.simulate(engine.anchor_row, engine.state.exogenous, imp, engine.H)
    settle = engine.cfg.target.settle_steps
    j = {n: i for i, n in enumerate(engine.names)}
    bad: list[str] = []
    for v, (lo, hi) in engine.cfg.safety.predicted_limits.items():
        if v not in j:
            continue
        s = float(vals[-settle:, j[v]].mean())
        if (lo is not None and s < lo) or (hi is not None and s > hi):
            bad.append(v)
    return {"violated": bool(bad), "variables": bad}


def _sensor_scoring(prep: Prepared, diag, labels: pd.DataFrame, clean: pd.DataFrame, raw_frame: pd.DataFrame) -> dict:
    ts = pd.DatetimeIndex(pd.to_datetime(labels["timestamp"]))
    abnormal = labels["is_abnormal"].astype(bool).to_numpy() | (labels["scenario"].astype(str).to_numpy() != "normal")
    per_kind: dict[str, dict] = {k: {"n": 0, "flagged": 0, "kind_exact": 0, "verdicts": {}} for k in KIND_MATCH}
    used_flags: set[int] = set()
    for inj in prep.injections:
        d = per_kind[inj.kind]
        d["n"] += 1
        hit = [(i, f) for i, f in enumerate(diag.flags) if f.variable == inj.variable
               and pd.Timestamp(f.end) >= inj.start - pd.Timedelta(minutes=30) and pd.Timestamp(f.start) <= inj.end + pd.Timedelta(minutes=30)]
        used_flags.update(i for i, _ in hit)
        if hit:
            d["flagged"] += 1
            d["kind_exact"] += int(any(f.kind in KIND_MATCH[inj.kind] for _, f in hit))
            for p in diag.propagation:
                if p.variable == inj.variable and pd.Timestamp(p.end) >= inj.start and pd.Timestamp(p.start) <= inj.end + pd.Timedelta(minutes=60):
                    d["verdicts"][p.verdict] = d["verdicts"].get(p.verdict, 0) + 1
    # spikes are corrected by ingestion before any engine sees the data: score that step directly (raw vs cleaned)
    for inj in prep.injections:
        if inj.kind != "spike":
            continue
        d = per_kind["spike"]
        d["corrected_by_ingestion"] = d.get("corrected_by_ingestion", 0)
        r = raw_frame.loc[pd.DatetimeIndex(pd.to_datetime(raw_frame["timestamp"])) == inj.start, inj.variable].astype(float)
        c = clean[inj.variable].reindex([inj.start])
        if len(r) and np.isfinite(c.iloc[0]) and np.isfinite(r.iloc[0]):
            d["corrected_by_ingestion"] += int(abs(c.iloc[0] - r.iloc[0]) > 1e-6)  # the injected value was replaced
    # spurious flags: not near an injection and lying wholly in healthy rows
    spurious = 0
    healthy_rows = int((~abnormal).sum())
    for i, f in enumerate(diag.flags):
        if i in used_flags:
            continue
        a, b = pd.Timestamp(f.start), pd.Timestamp(f.end)
        inside = (ts >= a - pd.Timedelta(minutes=60)) & (ts <= b + pd.Timedelta(minutes=60))
        if inside.any() and not abnormal[np.asarray(inside)].any():
            spurious += 1
    return {"per_kind": per_kind, "spurious_flags": spurious, "healthy_rows": healthy_rows,
            "n_flags_total": len(diag.flags)}


def _alarm_rate_in_injections(prep: Prepared, alarms: pd.Series, labels: pd.DataFrame) -> dict:
    out: dict[str, dict] = {}
    idx = pd.DatetimeIndex(alarms.index)
    for inj in prep.injections:
        m = np.asarray((idx >= inj.start) & (idx <= inj.end + pd.Timedelta(minutes=10)))
        d = out.setdefault(inj.kind, {"n": 0, "alarmed": 0})
        d["n"] += 1
        d["alarmed"] += int(bool(alarms.to_numpy()[m].any()))
    return out


def run_job(seed: int, n_steps: int, condition: str) -> dict:
    t_all = time.perf_counter()
    stages: dict[str, float] = {}

    def lap(name: str, t0: float) -> None:
        stages[name] = round(time.perf_counter() - t0, 3)

    t0 = time.perf_counter()
    prep = prepare(seed, n_steps, condition)
    data = prep.data
    pr = run_pipeline(prep.raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS)
    clean = pr.clean
    lap("data_prep", t0)
    out: dict = {"seed": seed, "condition": condition, "n_steps": n_steps, "n_clean_rows": int(len(clean)),
                 "n_injections": len(prep.injections)}
    # ------------------------------------------------------------------ anomaly
    t0 = time.perf_counter()
    eng = AnomalyEngine(AnomalyConfig(seed=seed))
    eng.fit(clean)
    run = eng.run(clean, None)
    lap("anomaly", t0)
    labels = data.labels
    if len(labels) != len(clean):
        labels = labels.set_index(pd.to_datetime(labels["timestamp"])).reindex(pd.DatetimeIndex(clean.index)).reset_index(drop=True)
        labels["is_abnormal"] = labels["is_abnormal"].fillna(False)
        labels["scenario"] = labels["scenario"].fillna("normal")
    alarms = dict(run.row_alarms)
    alarms["threshold_3sigma (baseline)"] = threshold_alarms(clean, run.train_end)
    for k in alarms:
        alarms[k] = pd.Series(np.asarray(alarms[k], dtype=bool), index=clean.index)
    rep = anomaly_evaluate(alarms, labels, run.train_end, 60.0, eng.config.merge_gap)
    out["anomaly"] = {n: m.model_dump(exclude={"per_scenario"}) for n, m in rep.methods.items()}
    out["anomaly_per_scenario"] = {n: [x.model_dump() for x in m.per_scenario] for n, m in rep.methods.items() if n in (ENSEMBLE, "threshold_3sigma (baseline)")}
    if prep.injections:
        out["alarm_rate_in_injections"] = {m: _alarm_rate_in_injections(prep, alarms[m], labels) for m in (ENSEMBLE, "threshold_3sigma (baseline)")}
    # ------------------------------------------------------------------ causal
    t0 = time.perf_counter()
    ccfg = CausalConfig(n_bootstrap=20)
    index = pd.DatetimeIndex(clean.index)
    guard = np.asarray(run.guard)
    mask = baseline_mask(index, run.report.anomalies, guard, ccfg.baseline_pad_steps)
    graph = discover(clean, mask, ccfg)
    lap("causal_discovery", t0)
    t0 = time.perf_counter()
    roots = rank_root_causes(clean, graph, run.report.anomalies, mask, ccfg)
    lap("root_cause", t0)
    cev = evaluate_all(clean, mask, graph, roots, run.report.anomalies, data.ground_truth, ccfg)
    out["causal_graph"] = [g.model_dump(exclude={"false_edges", "missed_edges", "wrong_direction"}) for g in cev.graphs]
    rc = cev.root_cause.model_dump() if cev.root_cause else None
    # correlation-hub baseline on the same episodes
    if cev.root_cause is not None:
        by_id = {i.id: i for i in roots.incidents}
        hits1 = hits3 = rr = n = 0
        for ep in cev.root_cause.per_episode:
            inc = by_id.get(ep.incident_id) if ep.incident_id else None
            if inc is None:
                continue
            rk = correlation_ranking(clean, mask, inc.anomalous_variables)
            pos = next((i + 1 for i, v in enumerate(rk) if v in ep.true_roots), None)
            n += 1
            hits1 += int(pos == 1)
            hits3 += int(pos is not None and pos <= 3)
            rr += (1.0 / pos) if pos else 0.0
        rc["baseline_correlation_hub"] = {"n": n, "top1": hits1 / n if n else None, "top3": hits3 / n if n else None, "mrr": rr / n if n else None}
    out["root_cause"] = rc
    # ------------------------------------------------------------------ sensor diagnostics
    t0 = time.perf_counter()
    raw_missing = {c: int(prep.raw[c].isna().sum()) for c in prep.raw.columns if c != "timestamp"}
    diag = diagnose(clean, eng.context, graph, None, raw_missing, guard, dict(pr.quality.spikes_corrected))
    lap("sensor_diagnostics", t0)
    out["sensor"] = _sensor_scoring(prep, diag, labels, clean, prep.raw)
    # ------------------------------------------------------------------ intervention + reliability
    rcfg = ReliabilityConfig()
    incidents_out: list[dict] = []
    opt_seconds = {"fixed": 0.0, "adaptive": 0.0}
    top1 = {ep.incident_id: ep.top1_hit for ep in (cev.root_cause.per_episode if cev.root_cause else []) if ep.incident_id}
    for inc in roots.incidents:
        if inc.kind != "failure":
            continue
        rec: dict = {"incident_id": inc.id, "root_candidates": [h.root_variable for h in inc.hypotheses[:2]],
                     "root_top1_correct": top1.get(inc.id)}
        for mode in ("adaptive", "fixed"):
            cfg = FullConfig()
            cfg.simulation.offset_mode = mode
            try:
                engine = InterventionEngine.build(clean, graph, roots.incidents, eng.context, guard, cfg, inc.id)
            except ModelError as exc:
                rec[mode] = {"skipped": str(exc)}
                continue
            oracle = Oracle(data.true_states, data.labels, index, engine.names)
            t0 = time.perf_counter()
            opt = optimize(engine)
            opt_seconds[mode] += time.perf_counter() - t0
            ev = evaluate_incident(engine, oracle, f"seed{seed}/{condition}/{inc.id}", opt)
            d = ev.model_dump()
            if opt.selected and opt.selected.interventions:
                d["true_safety"] = _true_safety_violation(engine, oracle, opt.selected.interventions)
            if mode == "adaptive":
                try:
                    sens_run = assess_run(incident=inc, graph=graph, anomalies=run.report, sensors=diag, frame=clean,
                                          context=eng.context, guard=guard, cfg=rcfg)
                    base = engine.outcome("no_intervention", "baseline", engine.baseline())
                    bt = backtest(engine, roots.incidents, rcfg)
                    outcome = opt.selected or base
                    rr = combine(sens_run, assess_intervention(engine, outcome, base, bt, rcfg), assess_optimization(opt, engine, rcfg, None), bt)
                    d["confidence"] = {"overall": rr.overall, "limiting": rr.limiting_component, "run_overall": sens_run.overall,
                                       "components": {k: c.level for k, c in sens_run.components.items()}}
                except Exception as exc:  # recorded, never hidden
                    d["confidence"] = {"error": f"{type(exc).__name__}: {exc}"}
            rec[mode] = d
        incidents_out.append(rec)
    out["incidents"] = incidents_out
    stages["optimization_adaptive"] = round(opt_seconds["adaptive"], 3)
    stages["optimization_fixed"] = round(opt_seconds["fixed"], 3)
    out["system"] = {"stage_seconds": stages, "total_seconds": round(time.perf_counter() - t_all, 2), "peak_rss_mb": round(_rss_mb(), 1),
                     "n_incidents": len(incidents_out)}
    return out


def _job(args: tuple) -> dict:
    seed, n_steps, cond, out_dir = args
    try:
        res = run_job(seed, n_steps, cond)
        res["error"] = None
    except Exception as exc:
        res = {"seed": seed, "condition": cond, "error": f"{type(exc).__name__}: {exc}", "trace": traceback.format_exc()}
    (Path(out_dir) / "raw").mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / "raw" / f"{cond}_seed{seed}.json").write_text(json.dumps(res, indent=1, default=str))
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", required=True)
    ap.add_argument("--conditions", nargs="+", choices=CONDITIONS, default=list(CONDITIONS))
    ap.add_argument("--n-steps", type=int, default=10000)
    ap.add_argument("--out-dir", type=Path, default=Path("../evaluation/phase9"))
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args(argv)
    for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(v, "1")
    jobs = [(s, args.n_steps, c, str(args.out_dir)) for s in args.seeds for c in args.conditions]
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(_job, j): j for j in jobs}
        for f in as_completed(futs):
            s, _, c, _ = futs[f]
            r = f.result()
            print(f"done seed {s} {c}: {'ERROR ' + r['error'] if r.get('error') else str(r['system']['total_seconds']) + ' s'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```


## `backend/app/intervention/config.py`

```python
"""Configuration for the intervention engine.

Every number here is a configurable, ILLUSTRATIVE assumption (operating ranges, safety limits, costs, weights).
None of them is real industrial data; they must be replaced by plant-specific values before any real use.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.data.variables import VARIABLE_BY_NAME

DEFAULT_OPERATING_RANGES: dict[str, tuple[float, float]] = {
    "load_setpoint_pct": (20.0, 100.0),
    "coolant_flow_lpm": (10.0, 70.0),
    "hydraulic_pressure_bar": (100.0, 200.0),
}


class IncompatibleRule(BaseModel):
    """Two simultaneous moves that must not be combined (direction is relative to the current value)."""

    a: str
    a_direction: Literal["increase", "decrease"]
    b: str
    b_direction: Literal["increase", "decrease"]
    reason: str


DEFAULT_INCOMPATIBLE = [
    IncompatibleRule(a="load_setpoint_pct", a_direction="increase", b="coolant_flow_lpm", b_direction="decrease",
                     reason="Raising load while cutting cooling would overheat the motor (illustrative rule)."),
]


class SafetyConfig(BaseModel):
    """Illustrative and configurable safety constraints."""

    operating_ranges: dict[str, tuple[float, float]] = Field(default_factory=lambda: dict(DEFAULT_OPERATING_RANGES))
    max_change_fraction: float = Field(0.6, gt=0, le=1, description="Largest single move, as a fraction of the allowed range.")
    predicted_limits: dict[str, tuple[float | None, float | None]] = Field(
        default_factory=lambda: {"motor_temp_c": (None, 95.0), "motor_vibration_mm_s": (None, 7.0),
                                 "coolant_temp_c": (None, 60.0), "hydraulic_pressure_bar": (60.0, 220.0)},
        description="Limits on PREDICTED values (min, max); None = unbounded. Illustrative, not manufacturer limits.")
    settle_steps: int = Field(20, ge=1, description="Final window in which the settled state must respect the limits.")
    incompatible: list[IncompatibleRule] = Field(default_factory=lambda: list(DEFAULT_INCOMPATIBLE))
    max_interventions: int = Field(3, ge=1, le=5, description="Hard cap on simultaneous interventions in a scenario.")
    illustrative: bool = Field(True, description="Always true unless the operator supplies plant-verified values.")

    @field_validator("operating_ranges")
    @classmethod
    def _ranges(cls, v: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
        for name, (lo, hi) in v.items():
            if not lo < hi:
                raise ValueError(f"Operating range of {name} must have min < max.")
        return v


class CostModel(BaseModel):
    """Synthetic effort points (NOT currency): fixed + unit_cost x (|change| / allowed range / span_unit)."""

    unit_cost: dict[str, float] = Field(default_factory=dict, description="Per-variable override; default from the variable catalogue.")
    fixed_cost: float = Field(1.0, ge=0, description="Effort points per intervention (setup / coordination).")
    span_unit: float = Field(0.1, gt=0, le=1, description="Cost is charged per this fraction of the allowed range.")
    cost_scale: float = Field(10.0, gt=0, description="Effort points that count as 1.0 in the objective.")
    label: str = "synthetic effort points (illustrative, not real cost data)"

    def unit(self, variable: str) -> float:
        if variable in self.unit_cost:
            return self.unit_cost[variable]
        spec = VARIABLE_BY_NAME.get(variable)
        return spec.action_cost if spec and spec.action_cost is not None else 1.0


class ObjectiveWeights(BaseModel):
    """J = cost_weight*cost/cost_scale + disruption_weight*disruption + risk_weight*residual_risk."""

    cost: float = Field(1.0, ge=0)
    disruption: float = Field(3.0, ge=0)
    risk: float = Field(5.0, ge=0)


class TargetSpec(BaseModel):
    """What 'recovered' means. z = Phase 3 context-conditioned residual z-score (alarm threshold is 4)."""

    variables: list[str] | None = Field(None, description="Default: the non-input variables anomalous in the incident.")
    z_target: float = Field(3.0, gt=0, description="Mean |z| over the settle window must be at most this.")
    z_saturation: float = Field(8.0, gt=0, description="|z| at which a variable's residual risk reaches 1.")
    bounds: dict[str, tuple[float | None, float | None]] = Field(
        default_factory=dict, description="Optional absolute bounds on the settled value of a variable.")
    settle_steps: int = Field(20, ge=1)
    min_target_probability: float = Field(0.8, ge=0, le=1, description="Share of ensemble models that must meet the target.")
    context: Literal["frozen", "follow"] = Field(
        "frozen", description="frozen: deviation is measured against what is normal for the operating conditions at the anchor, in the "
                              "direction of the observed failure (an anomaly cannot be 'cured' merely by moving the operating point); "
                              "follow: Phase 3 behaviour (expected values move with the simulated load).")
    alarm_z: float = Field(4.0, gt=0, description="Phase 3 alarm threshold; used to express severity as a ratio.")

    @model_validator(mode="after")
    def _sat(self) -> "TargetSpec":
        if self.z_saturation <= self.z_target:
            raise ValueError("z_saturation must exceed z_target.")
        return self


class SimulationConfig(BaseModel):
    horizon_steps: int = Field(120, ge=5, le=1000)
    ensemble_size: int = Field(30, ge=1, le=200)
    block_length: int = Field(100, ge=5)
    ridge: float = Field(1e-3, ge=0)
    seed: int = 42
    exogenous: Literal["hold_last", "baseline_mean"] = "hold_last"
    held_inputs: list[str] = Field(default_factory=lambda: ["load_setpoint_pct"],
                                   description="Operator-set inputs with no structural equation: held at their current value unless intervened on.")
    exogenous_window: int = Field(10, ge=1)
    offset_window: int = Field(20, ge=3, description="Recent rows used to estimate hidden mechanism shifts (fault offsets).")
    offset_tstat: float = Field(3.0, ge=0)
    offset_mode: Literal["fixed", "adaptive"] = Field(
        "adaptive", description="'fixed': Phase 5 behaviour (one window of `offset_window` rows). 'adaptive': try several windows, keep the "
        "shortest significant one (slow variables need long windows to expose a persistent shift) and carry the offset's "
        "standard error into the bootstrap ensemble.")
    offset_windows: list[int] = Field(default_factory=lambda: [20, 40, 80, 120, 200], description="Candidate windows (adaptive mode).")
    offset_tstat_adaptive: float = Field(3.3, ge=0, description="Threshold used with several windows (adjusted for the repeated test).")
    anchor_position: float = Field(0.75, ge=0, le=1, description="Where in the incident the 'now' of the simulation is placed.")
    anchor_at: str | None = Field(None, description="ISO timestamp of 'now'; overrides anchor_position. History only up to it is used.")
    fit_pad_steps: int = Field(30, ge=0)
    report_every: int = Field(5, ge=1)
    checkpoints: list[int] = Field(default_factory=lambda: [10, 30, 60, 120])
    extrapolation_limit: float = Field(1.0, gt=0, description="Design distance / 99th training percentile above which a result is flagged.")
    band: tuple[float, float] = (5.0, 95.0)


class OptimizerConfig(BaseModel):
    max_interventions: int = Field(2, ge=1, le=3)
    variables: list[str] | None = Field(None, description="Candidate actuators; default: all controllable variables.")
    grid_points: int = Field(41, ge=5, le=201)
    pair_grid: int = Field(7, ge=3, le=15)
    top_pairs: int = Field(3, ge=0, le=10)
    weights: ObjectiveWeights = Field(default_factory=ObjectiveWeights)
    consider_combinations: bool = True


class FullConfig(BaseModel):
    simulation: SimulationConfig = Field(default_factory=SimulationConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    cost: CostModel = Field(default_factory=CostModel)
    target: TargetSpec = Field(default_factory=TargetSpec)
    optimizer: OptimizerConfig = Field(default_factory=OptimizerConfig)
```


## `backend/app/intervention/engine.py`

```python
"""Simulation engine facade: builds the structural model at an anchor time and evaluates interventions.

Anchor rule: the simulation starts at 'now' = a row inside (or at the end of) an incident; only rows up to 'now' are
used for the initial state, the hidden offsets and the equation fits. Future rows are never read.
"""

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.anomaly.config import SeverityThresholds
from app.anomaly.context import ContextModel
from app.causal.graph import CausalGraph
from app.causal.rootcause import Incident
from app.data.variables import VARIABLE_BY_NAME
from app.intervention.config import FullConfig
from app.intervention.fitting import build_fit_masks
from app.intervention.interventions import (
    ExpectedEffect, InterventionError, InterventionSpec, ResolvedIntervention, validate)
from app.intervention.model import AnchorState, Imposed, ModelError, StructuralModel
from app.intervention.results import (
    ConfidenceOut, CostOut, DownstreamImpact, SafetyOut, ScenarioOutcome, SeriesOut, TargetOutcome)
from app.intervention.risk import frozen_expectation, risk_from_z, settled_z, severity_label, z_from_frozen, z_series

logger = logging.getLogger(__name__)
HISTORY_ROWS = 300


@dataclass
class Eval:
    resolved: list[ResolvedIntervention]
    imposed: list[Imposed]
    central: np.ndarray                   # (H, p)
    ens: np.ndarray | None                # (K, H, p)
    zc: np.ndarray                        # (H, T)
    ze: np.ndarray | None                 # (K, H, T)
    z_settled_c: np.ndarray               # (T,)
    z_settled_e: np.ndarray | None        # (K, T)
    risk_c: float
    risk_e: np.ndarray | None
    met_c: bool
    met_e: np.ndarray | None
    prob: float | None
    cost: float
    disruption_c: float
    disruption_e: np.ndarray | None
    objective: float
    terms: dict[str, float]
    safety_ok: bool
    violations: list[dict]
    extrap: dict[str, float] = field(default_factory=dict)


class InterventionEngine:
    def __init__(self, model: StructuralModel, state: AnchorState, history: pd.DataFrame, context: ContextModel, cfg: FullConfig,
                 targets: list[str], current: dict[str, float], incident: Incident | None, anchor_row: int, frame: pd.DataFrame,
                 graph: CausalGraph) -> None:
        self.model, self.state, self.history, self.context, self.cfg = model, state, history, context, cfg
        self.targets, self.current, self.incident, self.anchor_row = targets, current, incident, anchor_row
        self.frame, self.graph = frame, graph
        self.names = model.names
        self.H = cfg.simulation.horizon_steps
        self.anchor_time = history.index[-1]
        self._baseline: Eval | None = None
        self._frozen = None
        self._z_now, self.sign = self._observed_z()
        self.suspects = self._measurement_suspects()

    # ------------------------------------------------------------------------------------- build
    @classmethod
    def build(cls, frame: pd.DataFrame, graph: CausalGraph, incidents: list[Incident], context: ContextModel,
              guard: np.ndarray | None, cfg: FullConfig, incident_id: str | None = None) -> "InterventionEngine":
        names = [n.id for n in graph.nodes]
        index = pd.DatetimeIndex(frame.index)
        exogenous = [n for n in names if (VARIABLE_BY_NAME.get(n) and VARIABLE_BY_NAME[n].role == "exogenous")]
        incident = cls._pick_incident(incidents, incident_id) if (incident_id or cfg.simulation.anchor_at is None) else None
        if cfg.simulation.anchor_at is not None:
            anchor = int(index.searchsorted(pd.Timestamp(cfg.simulation.anchor_at), side="right")) - 1
            if incident_id is None:
                incident = next((i for i in incidents if pd.Timestamp(i.start) <= index[max(anchor, 0)] <= pd.Timestamp(i.end)), incident)
        else:
            assert incident is not None
            lo = int(index.searchsorted(pd.Timestamp(incident.start)))
            hi = int(index.searchsorted(pd.Timestamp(incident.end)))
            anchor = lo + int(cfg.simulation.anchor_position * max(hi - lo, 0))
        if anchor < 0 or anchor >= len(index):
            raise ModelError("Anchor time is outside the dataset.")
        masks = build_fit_masks(index, incidents, guard, names, cfg.simulation.fit_pad_steps)
        past = frame.iloc[: anchor + 1]
        model = StructuralModel.fit(past, graph, {k: v[: anchor + 1] for k, v in masks.items()}, exogenous, cfg.simulation)
        state = model.anchor(frame, anchor, cfg.simulation)
        keep = list(dict.fromkeys(names + [c for c in context.columns_ if c in frame.columns]
                                  + [c for c in context.context_cols if c in frame.columns]))
        history = frame[keep].iloc[max(0, anchor + 1 - HISTORY_ROWS): anchor + 1]
        current = {n: float(frame[n].iloc[max(0, anchor - 4): anchor + 1].mean()) for n in names}
        targets = cls._targets(cfg, incident, model)
        return cls(model, state, history, context, cfg, targets, current, incident, anchor, frame, graph)

    @staticmethod
    def _pick_incident(incidents: list[Incident], incident_id: str | None) -> Incident:
        if incident_id:
            inc = next((i for i in incidents if i.id == incident_id), None)
            if inc is None:
                raise ModelError(f"Incident '{incident_id}' was not found in this causal run.")
            return inc
        cands = [i for i in incidents if i.kind in ("failure", "unexplained")]
        if not cands:
            raise ModelError("This causal run contains no failure incident to analyse; pass anchor_at to simulate a chosen time.")
        rank = {"CRITICAL": 3, "HIGH": 2, "MEDIUM": 1, "LOW": 0}
        return max(cands, key=lambda i: (rank.get(str(i.max_severity).upper(), 0), pd.Timestamp(i.end)))

    @staticmethod
    def _targets(cfg: FullConfig, incident: Incident | None, model: StructuralModel) -> list[str]:
        eq = set(model.equations)
        if cfg.target.variables:
            bad = [v for v in cfg.target.variables if v not in eq]
            if bad:
                raise ModelError(f"Target variables {bad} are not modelled outputs (inputs cannot be targets). Options: {sorted(eq)}.")
            return list(cfg.target.variables)
        if incident is None:
            raise ModelError("No incident at the anchor time: specify target.variables.")
        t = [v for v in incident.anomalous_variables if v in eq]
        if not t:
            raise ModelError("The incident has no modelled anomalous variable; specify target.variables.")
        return t

    # -------------------------------------------------------------------------------- helpers
    def _measurement_suspects(self) -> list[str]:
        """Targets whose deviation is a persistent shift of their own mechanism AND that have no downstream sensor to
        corroborate it: a physical fault and a sensor fault look the same from this variable alone."""
        out = []
        sources = {e["source"] for e in self.model.used_edges}
        for t in self.targets:
            if t in self.model.equations and abs(self.state.offsets.get(t, 0.0)) > 0 and t not in sources:
                out.append(t)
        return out

    def _observed_z(self) -> tuple[np.ndarray, np.ndarray]:
        """Observed anomaly score now (|mean z| over the last settle window) and the direction of the failure (+1/-1)."""
        _, z = self.context.residual_z(self.history)
        m = np.nan_to_num(z[self.targets].iloc[-self.cfg.target.settle_steps:].mean().to_numpy(dtype=float))
        return np.abs(m), np.where(m >= 0, 1.0, -1.0)

    def _z(self, values: np.ndarray) -> np.ndarray:
        """Excess deviation in the direction of the observed failure (negative = better than expected).
        Accepts (H, p) or (K, H, p); with a frozen operating context the expected values are cached (identical numbers)."""
        if self.cfg.target.context == "frozen":
            if self._frozen is None:
                self._frozen = frozen_expectation(self.context, self.history, self.names, self.state.step_seconds, self.targets,
                                                  values.shape[-2], self.state.exogenous)
            idx = [self.names.index(t) for t in self.targets]
            return z_from_frozen(values, idx, *self._frozen) * self.sign
        if values.ndim == 3:
            return np.stack([self._z(v) for v in values])
        z = z_series(self.context, self.history, values, self.names, self.state.step_seconds, self.targets,
                     freeze_context=self.cfg.target.context == "frozen", hold=self.state.exogenous)
        return z * self.sign

    def resolve(self, specs: list[InterventionSpec], allow_hypothetical: bool = False, max_interventions: int | None = None,
                effects: bool = True) -> list[tuple[InterventionSpec, ResolvedIntervention, Imposed]]:
        out = validate(specs, self.current, self.names, list(self.model.equations) + self.model.held, self.cfg.safety, self.cfg.cost,
                       allow_hypothetical, max_interventions)
        if effects:
            for _, res, _ in out:
                res.expected_effects = self.expected_effects(res.variable)
        return out

    # ----------------------------------------------------------------------------- graph paths
    def paths(self, source: str, target: str, max_len: int = 5) -> list[list[dict]]:
        adj: dict[str, list[dict]] = {}
        for e in self.model.used_edges:
            adj.setdefault(e["source"], []).append(e)
        found: list[list[dict]] = []

        def dfs(node: str, trail: list[dict], seen: set[str]) -> None:
            if node == target and trail:
                found.append(list(trail))
                return
            if len(trail) >= max_len:
                return
            for e in adj.get(node, []):
                if e["target"] not in seen:
                    dfs(e["target"], trail + [e], seen | {e["target"]})

        dfs(source, [], {source})
        return found

    def _path_sign(self, path: list[dict]) -> int:
        s = 1
        for e in path:
            eq = self.model.equations[e["target"]]
            i = next(k for k, (pn, lag) in enumerate(eq.parents) if pn == e["source"] and lag == e["lag"])
            s *= 1 if eq.beta[2 + i] >= 0 else -1
        return s

    def expected_effects(self, variable: str) -> list[ExpectedEffect]:
        out = []
        for v in self.names:
            if v == variable or v in self.model.exogenous:
                continue
            ps = self.paths(variable, v)
            if ps:
                best = min(ps, key=lambda p: (len(p), -min(e["confidence"] for e in p)))
                out.append(ExpectedEffect(variable=v, path=[variable] + [e["target"] for e in best], lags=[e["lag"] for e in best],
                                          sign="increase" if self._path_sign(best) > 0 else "decrease"))
        return out

    @staticmethod
    def edge_label(e: dict) -> str:
        return f"{e['source']} -> {e['target']} (lag {e['lag']}, {e['status']}, conf {e['confidence']:.2f})"

    def edges_between(self, sources: list[str], target: str) -> list[str]:
        edge_labels: dict[str, str] = {}
        for s in sources:
            for p in self.paths(s, target):
                for e in p:
                    edge_labels[f"{e['source']}>{e['target']}"] = self.edge_label(e)
        return list(edge_labels.values())

    # --------------------------------------------------------------------------------- evaluate
    def evaluate(self, resolved: list[tuple[InterventionSpec, ResolvedIntervention, Imposed]] | None, ensemble: bool = True) -> Eval:
        cfg, H = self.cfg, self.H
        imposed = [r[2] for r in resolved] if resolved else []
        res = [r[1] for r in resolved] if resolved else []
        c = self.model.simulate(self.state, imposed, H, ensemble=False)
        e = self.model.simulate(self.state, imposed, H, ensemble=True) if ensemble else None
        central = c.values[0]
        ens = e.values if e is not None else None
        zc = self._z(central)
        ze = self._z(ens) if ens is not None else None
        settle = cfg.target.settle_steps
        zs_c, zs_e = settled_z(zc, settle), (settled_z(ze, settle) if ze is not None else None)
        risk_c = float(risk_from_z(zs_c[None], cfg.target)[0])
        risk_e = risk_from_z(zs_e, cfg.target) if zs_e is not None else None
        bounds_ok_c = self._bounds_ok(central[None], settle)[0]
        met_c = bool((zs_c <= cfg.target.z_target).all() and bounds_ok_c)
        met_e = ((zs_e <= cfg.target.z_target).all(axis=1) & self._bounds_ok(ens, settle)) if zs_e is not None else None
        prob = float(met_e.mean()) if met_e is not None else None
        cost = float(sum(r.cost for r in res))
        base = self._baseline if (self._baseline is not None and resolved) else None
        d_c, d_e = self._disruption(central, ens, base)
        w = cfg.optimizer.weights
        risk_term = float(risk_e.mean()) if risk_e is not None else risk_c
        dis_term = float(d_e.mean()) if d_e is not None else d_c
        terms = {"cost": w.cost * cost / cfg.cost.cost_scale, "disruption": w.disruption * dis_term, "risk": w.risk * risk_term}
        ok, viol = self._safety(central, ens, settle, self._baseline if resolved else None)
        extrap = (e or c).extrapolation
        return Eval(res, imposed, central, ens, zc, ze, zs_c, zs_e, risk_c, risk_e, met_c, met_e, prob, cost, d_c, d_e,
                    float(sum(terms.values())), terms, ok, viol, extrap)

    def baseline(self) -> Eval:
        if self._baseline is None:
            self._baseline = self.evaluate(None, ensemble=True)
        return self._baseline

    def _bounds_ok(self, vals: np.ndarray, settle: int) -> np.ndarray:
        ok = np.ones(vals.shape[0], dtype=bool)
        for v, (lo, hi) in self.cfg.target.bounds.items():
            if v not in self.names:
                continue
            m = vals[:, -settle:, self.names.index(v)].mean(axis=1)
            if lo is not None:
                ok &= m >= lo
            if hi is not None:
                ok &= m <= hi
        return ok

    def _disruption(self, central: np.ndarray, ens: np.ndarray | None, base: "Eval | None") -> tuple[float, np.ndarray | None]:
        kpi = "production_output_upm"
        if base is None or kpi not in self.names:
            return 0.0, (np.zeros(ens.shape[0]) if ens is not None else None)
        j = self.names.index(kpi)
        nominal = VARIABLE_BY_NAME[kpi].nominal or 1.0
        dc = float(np.maximum(base.central[:, j] - central[:, j], 0).mean() / nominal)
        de = None
        if ens is not None and base.ens is not None:
            de = np.maximum(base.ens[:, :, j] - ens[:, :, j], 0).mean(axis=1) / nominal
        return dc, de

    def _safety(self, central: np.ndarray, ens: np.ndarray | None, settle: int, base: "Eval | None" = None
                ) -> tuple[bool, list[dict]]:
        """Limits on PREDICTED settled values. A limit already exceeded in the no-intervention forecast is reported as
        pre-existing and does not block an option unless the option makes that variable worse."""
        viol: list[dict] = []
        for v, (lo, hi) in self.cfg.safety.predicted_limits.items():
            if v not in self.names:
                continue
            j = self.names.index(v)
            val = float(central[-self.cfg.safety.settle_steps:, j].mean())
            share = 0.0
            if ens is not None:
                m = ens[:, -self.cfg.safety.settle_steps:, j].mean(axis=1)
                share = float(((m > hi) if hi is not None else (m < lo)).mean()) if (hi is not None or lo is not None) else 0.0
                if hi is not None and lo is not None:
                    share = float(((m > hi) | (m < lo)).mean())
            bad = (hi is not None and val > hi) or (lo is not None and val < lo)
            if bad or share >= 0.2:
                pre = False
                if base is not None:
                    bv = float(base.central[-self.cfg.safety.settle_steps:, j].mean())
                    base_bad = (hi is not None and bv > hi) or (lo is not None and bv < lo)
                    worse = (hi is not None and val > bv + 1e-6 and val > hi) or (lo is not None and val < bv - 1e-6 and val < lo)
                    pre = base_bad and not worse
                viol.append({"code": "predicted_limit", "variable": v, "predicted_settled": round(val, 3),
                             "limit": [lo, hi], "ensemble_share_violating": round(share, 2), "pre_existing": pre,
                             "message": f"Predicted settled {v} = {val:.3g} vs illustrative limit [{lo}, {hi}]"
                                        + (" (already exceeded without intervention; not made worse)." if pre else ".")})
        return (not any(not x["pre_existing"] for x in viol) if base is not None else not viol), viol

    # ---------------------------------------------------------------------------------- outcome
    def outcome(self, name: str, kind: str, ev: Eval) -> ScenarioOutcome:
        cfg, base = self.cfg, self.baseline()
        is_base = kind == "baseline"
        steps = list(range(cfg.simulation.report_every - 1, self.H, cfg.simulation.report_every))
        if steps[-1] != self.H - 1:
            steps.append(self.H - 1)
        lo_q, hi_q = cfg.simulation.band
        obs_n = 30
        series: dict[str, SeriesOut] = {}
        for v in self.names:
            if v in self.model.exogenous:
                continue
            j = self.names.index(v)
            hist = self.history[v].to_numpy(dtype=float)[-obs_n:]
            o_steps = list(range(-len(hist) + 1, 1, cfg.simulation.report_every))
            o_vals = [float(hist[s + len(hist) - 1]) for s in o_steps]
            band = ev.ens[:, :, j] if ev.ens is not None else None
            series[v] = SeriesOut(
                variable=v, unit=VARIABLE_BY_NAME[v].unit if v in VARIABLE_BY_NAME else None,
                provenance="model_estimated" if is_base else "simulated_counterfactual",
                observed_steps=o_steps, observed=[round(x, 4) for x in o_vals], steps=steps,
                central=[round(float(ev.central[s, j]), 4) for s in steps],
                lo=[round(float(x), 4) for x in np.percentile(band[:, steps], lo_q, axis=0)] if band is not None else None,
                hi=[round(float(x), 4) for x in np.percentile(band[:, steps], hi_q, axis=0)] if band is not None else None)
        targets = []
        for t_i, t in enumerate(self.targets):
            zs = ev.z_settled_e[:, t_i] if ev.z_settled_e is not None else None
            cps = {str(c): round(float(ev.zc[c - 1, t_i]), 3) for c in cfg.simulation.checkpoints if c <= self.H}
            targets.append(TargetOutcome(
                variable=t, z_now_observed=round(float(self._z_now[t_i]), 3), z_end=round(float(ev.z_settled_c[t_i]), 3),
                z_end_lo=round(float(np.percentile(zs, lo_q)), 3) if zs is not None else None,
                z_end_hi=round(float(np.percentile(zs, hi_q)), 3) if zs is not None else None,
                z_baseline_end=round(float(base.z_settled_c[t_i]), 3),
                severity_now=severity_label(self._z_now[t_i], cfg.target), severity_end=severity_label(max(float(ev.z_settled_c[t_i]), 0.0), cfg.target),
                met=bool(ev.z_settled_c[t_i] <= cfg.target.z_target),
                met_probability=round(float((zs <= cfg.target.z_target).mean()), 3) if zs is not None else None, checkpoints=cps))
        downstream, edges_all = self._downstream(ev, base, [r.variable for r in ev.resolved])
        settle_step = self._settle_step(ev.zc)
        conf = self._confidence(ev, base, is_base)
        flag = any(r > cfg.simulation.extrapolation_limit for r in ev.extrap.values())
        warnings = []
        sus = [t for t in self.suspects if t not in {r.variable for r in ev.resolved}]
        if sus and ev.resolved:
            warnings.append("; ".join(f"{t} shows a persistent shift of {self.state.offsets[t]:+.3g} with no downstream sensor to corroborate it" for t in sus)
                            + ". A sensor fault cannot be ruled out: verify the sensor before acting on this option.")
            levels = ["low", "medium", "high"]
            conf.level = levels[max(levels.index(conf.level) - 1, 0)]  # type: ignore[assignment]
            conf.basis.append("deviation of " + ", ".join(sus) + " cannot be separated from a possible sensor fault")
        comp = [t for t in self.targets if t not in {r.variable for r in ev.resolved} and abs(self.state.offsets.get(t, 0.0)) > 0
                and t not in self.suspects and t in self.model.equations and t not in self.model.exogenous]
        if comp and ev.resolved:
            warnings.append("; ".join(f"{t} carries a persistent shift of {self.state.offsets[t]:+.3g}" for t in comp)
                            + ". The option offsets that shift through other variables instead of removing it, so its predicted size "
                              "depends on slope estimates whose bias the bootstrap bands do not cover (evaluation: often over-optimistic).")
            conf.level = "low"  # type: ignore[assignment]
            conf.basis.append("relies on offsetting a persistent hidden shift (" + ", ".join(comp) + ") rather than removing it")
        return ScenarioOutcome(
            name=name, kind=kind, provenance="model_estimated" if is_base else "simulated_counterfactual",  # type: ignore[arg-type]
            interventions=ev.resolved, series=series, targets=targets, downstream=downstream,
            cost=CostOut(total=round(ev.cost, 3), items={r.variable: r.cost for r in ev.resolved}, label=cfg.cost.label),
            disruption=round(float(ev.disruption_e.mean()) if ev.disruption_e is not None else ev.disruption_c, 4),
            disruption_note="mean production shortfall vs the no-intervention forecast, as a fraction of nominal output",
            residual_risk=round(float(ev.risk_e.mean()) if ev.risk_e is not None else ev.risk_c, 4),
            residual_risk_lo=round(float(np.percentile(ev.risk_e, lo_q)), 4) if ev.risk_e is not None else None,
            residual_risk_hi=round(float(np.percentile(ev.risk_e, hi_q)), 4) if ev.risk_e is not None else None,
            objective=round(ev.objective, 4), objective_terms={k: round(v, 4) for k, v in ev.terms.items()},
            target_met=ev.met_c, target_probability=round(ev.prob, 3) if ev.prob is not None else None, settle_step=settle_step,
            safety=SafetyOut(ok=ev.safety_ok, violations=ev.violations), extrapolation={k: round(v, 2) for k, v in ev.extrap.items()},
            extrapolation_flag=flag, confidence=conf, edges_used=edges_all, warnings=warnings)

    def _settle_step(self, z: np.ndarray) -> int | None:
        ok = (z <= self.cfg.target.z_target).all(axis=1)
        if not ok[-1]:
            return None
        bad = np.where(~ok)[0]
        return int(bad[-1] + 1) if len(bad) else 0

    def _downstream(self, ev: Eval, base: Eval, intervened: list[str]) -> tuple[list[DownstreamImpact], list[str]]:
        out: list[DownstreamImpact] = []
        edge_labels: dict[str, str] = {}
        if not intervened:
            return out, []
        s = self.cfg.target.settle_steps
        for v in self.names:
            if v in intervened or v in self.model.exogenous:
                continue
            j = self.names.index(v)
            end, b_end = float(ev.central[-s:, j].mean()), float(base.central[-s:, j].mean())
            delta = end - b_end
            scale = max(self.context.scale_.get(v, 0.0), 1e-9)
            d_lo = d_hi = None
            if ev.ens is not None and base.ens is not None:
                d = ev.ens[:, -s:, j].mean(axis=1) - base.ens[:, -s:, j].mean(axis=1)
                d_lo, d_hi = float(np.percentile(d, self.cfg.simulation.band[0])), float(np.percentile(d, self.cfg.simulation.band[1]))
            edges = self.edges_between(intervened, v)
            if abs(delta) / scale >= 1.0 and edges:
                for lab in edges:
                    edge_labels[lab] = lab
                out.append(DownstreamImpact(variable=v, unit=VARIABLE_BY_NAME[v].unit if v in VARIABLE_BY_NAME else None,
                                            baseline_end=round(b_end, 4), end=round(end, 4), delta=round(delta, 4),
                                            delta_lo=round(d_lo, 4) if d_lo is not None else None,
                                            delta_hi=round(d_hi, 4) if d_hi is not None else None,
                                            delta_z=round(delta / scale, 2), edges_used=edges))
        out.sort(key=lambda d: -abs(d.delta_z))
        return out, list(edge_labels)

    def _confidence(self, ev: Eval, base: Eval, is_base: bool) -> ConfidenceOut:
        basis: list[str] = []
        prob = ev.prob if ev.prob is not None else 0.0
        consistency = 1.0
        if not is_base and ev.z_settled_e is not None and base.z_settled_e is not None:
            consistency = float((ev.z_settled_e.max(axis=1) <= base.z_settled_e.max(axis=1)).mean())
            basis.append(f"{consistency:.0%} of bootstrap models agree the intervention lowers the worst target deviation")
        basis.append(f"target met in {prob:.0%} of bootstrap models")
        ratio = max(ev.extrap.values()) if ev.extrap else 0.0
        extrap_ok = ratio <= self.cfg.simulation.extrapolation_limit
        basis.append("simulated states stay inside the range seen in training" if extrap_ok else
                     f"simulated states leave the training range (distance ratio {ratio:.2f}); extrapolation")
        weak = [e for e in self.model.used_edges if e["status"] != "supported"]
        if weak:
            basis.append(f"{len(weak)} tentative edge(s) are part of the model")
        score = 0.5 * prob + 0.3 * consistency + 0.2 * (1.0 if extrap_ok else 0.0)
        level = "high" if score >= 0.85 and extrap_ok else "medium" if score >= 0.6 else "low"
        if is_base:
            level, score = ("medium" if extrap_ok else "low"), round(score, 3)
        return ConfidenceOut(level=level, score=round(score, 3), basis=basis)  # type: ignore[arg-type]
```


## `backend/app/intervention/evaluation.py`

```python
"""Evaluation of the intervention engine against KNOWN structural equations (synthetic data only).

The oracle re-simulates the TRUE equations (app.data.generators.scm) noise-free from the true physical state at the
anchor, with the true fault severities held at their anchor level and the same plant inputs as the engine. It is used
ONLY here, after the engine has produced its answers; the engine never sees it.

Model performance (engine vs oracle under identical assumptions) is reported separately from simulator assumptions
(oracle vs what actually happened next in the data: load changes, fault growth, noise).
"""

import itertools
import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.data.generators.scm import EQUATIONS
from app.data.variables import VARIABLE_BY_NAME
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.interventions import InterventionError, InterventionSpec
from app.intervention.model import Imposed
from app.intervention.optimizer import OptimizationResult, optimize

logger = logging.getLogger(__name__)
FAULTS = ("fault_cooling", "fault_pressure", "fault_bearing", "fault_sensor")


class Oracle:
    """Noise-free true dynamics from the true state, faults frozen at their anchor severity."""

    def __init__(self, true_states: pd.DataFrame, labels: pd.DataFrame, index: pd.DatetimeIndex, names: list[str]) -> None:
        self.states = true_states.reindex(index)
        lab = labels.set_index(pd.DatetimeIndex(pd.to_datetime(labels["timestamp"]))) if "timestamp" in labels.columns else labels
        self.labels = lab.reindex(index)
        self.names = names
        self.L = 4

    def severities(self, anchor_row: int) -> dict[str, float]:
        row = self.labels.iloc[anchor_row]
        return {f: float(row.get(f"{f}_severity", 0.0) or 0.0) for f in FAULTS}

    def simulate(self, anchor_row: int, inputs: dict[str, float], imposed: list[Imposed], horizon: int) -> np.ndarray:
        names, p, L = self.names, len(self.names), self.L
        col = {n: i for i, n in enumerate(names)}
        X = np.zeros((L + horizon, p))
        X[:L] = self.states[names].iloc[anchor_row - L + 1: anchor_row + 1].to_numpy(dtype=float)
        for n, v in inputs.items():
            X[L:, col[n]] = v
        sev = self.severities(anchor_row)
        do = {i.variable: i for i in imposed}
        eqs = {e.target: e for e in EQUATIONS}
        for step in range(horizon):
            t = L + step
            for v, i in do.items():
                if v not in eqs:
                    X[t, col[v]] = i.value(step)
            for v, e in eqs.items():
                if v not in col:
                    continue
                if v in do:
                    X[t, col[v]] = do[v].value(step)
                    continue
                drive = e.intercept + sum(pr.coef * X[t - pr.lag, col[pr.name]] for pr in e.parents)
                drive += sum(fe.coef * sev.get(fe.fault, 0.0) for fe in e.fault_effects if fe.kind == "physical")
                X[t, col[v]] = e.ar * X[t - 1, col[v]] + (1 - e.ar) * drive
        return X[L:]


class IncidentEval(BaseModel):
    incident_id: str
    anchor: str
    root_candidates: list[str]
    status: str
    selected: list[str]
    selected_cost: float | None
    predicted_met: bool | None
    predicted_probability: float | None
    true_met: bool | None
    true_worst_z: float | None
    oracle_feasible: bool
    baseline_true_worst_z: float
    baseline_true_met: bool
    infeasibility_agrees: bool | None
    forecast_mae_model_pct: dict[str, float]
    forecast_mae_persistence_pct: dict[str, float]
    model_vs_oracle_baseline_pct: float
    assumption_gap_pct: float
    effect_abs_error_pct: float
    effect_abs_error_z: float
    effect_sign_accuracy: float
    effect_n: int
    naive_restore_cost: float | None
    naive_restore_true_met: bool | None
    naive_best_improvement_cost: float | None
    stable: bool | None = None
    stability_cost_range_pct: float | None = None
    seconds: float


@dataclass
class _Scorer:
    engine: InterventionEngine
    oracle: Oracle

    def nominal(self, v: str) -> float:
        n = VARIABLE_BY_NAME[v].nominal if v in VARIABLE_BY_NAME else None
        return abs(n) if n else 1.0

    def true_z(self, imposed: list[Imposed]) -> np.ndarray:
        e = self.engine
        vals = self.oracle.simulate(e.anchor_row, e.state.exogenous, imposed, e.H)
        return e._z(vals)

    def true_settled(self, imposed: list[Imposed]) -> np.ndarray:
        return self.true_z(imposed)[-self.engine.cfg.target.settle_steps:].mean(axis=0)


def _imposed(engine: InterventionEngine, specs: list[InterventionSpec]) -> tuple[list[Imposed], float] | None:
    try:
        r = engine.resolve(specs, effects=False)
    except InterventionError:
        return None
    return [x[2] for x in r], sum(x[1].cost for x in r)


def evaluate_incident(engine: InterventionEngine, oracle: Oracle, incident_id: str, opt: OptimizationResult,
                      stability: list[OptimizationResult] | None = None) -> IncidentEval:
    import time
    t0 = time.time()
    sc = _Scorer(engine, oracle)
    cfg, H = engine.cfg, engine.H
    th = cfg.target.z_target
    names = engine.names
    nonin = [v for v in engine.model.equations]
    scale = {v: max(engine.context.scale_.get(v, 1e-9), 1e-9) for v in nonin}
    # ---- baseline: model vs oracle (same assumptions) and oracle vs what actually happened
    base = engine.baseline().central
    o_base = oracle.simulate(engine.anchor_row, engine.state.exogenous, [], H)
    j = {n: i for i, n in enumerate(names)}
    model_vs_oracle = float(np.mean([np.abs(base[:, j[v]] - o_base[:, j[v]]).mean() / sc.nominal(v) for v in nonin]) * 100)
    fut = engine.frame[names].iloc[engine.anchor_row + 1: engine.anchor_row + 1 + H].to_numpy(dtype=float)
    last = engine.frame[names].iloc[engine.anchor_row].to_numpy(dtype=float)
    mae_m, mae_p = {}, {}
    ahead_gap = []
    for h in (10, 30, 60):
        if len(fut) >= h:
            mae_m[str(h)] = float(np.mean([np.nanmean(np.abs(base[:h, j[v]] - fut[:h, j[v]])) / sc.nominal(v) for v in nonin]) * 100)
            mae_p[str(h)] = float(np.mean([np.nanmean(np.abs(last[j[v]] - fut[:h, j[v]])) / sc.nominal(v) for v in nonin]) * 100)
    hh = min(30, len(fut))
    gap = float(np.mean([np.nanmean(np.abs(o_base[:hh, j[v]] - fut[:hh, j[v]])) / sc.nominal(v) for v in nonin]) * 100) if hh else float("nan")
    # ---- effect estimation on a panel of single-actuator moves
    abs_pct, abs_z, signs = [], [], []
    base_settle = o_base[-cfg.target.settle_steps:].mean(axis=0)
    for v in [x for x in names if VARIABLE_BY_NAME.get(x) and VARIABLE_BY_NAME[x].role == "controllable"]:
        lo, hi = cfg.safety.operating_ranges[v]
        for frac in (-0.4, -0.2, -0.1, 0.1, 0.2, 0.4):
            val = engine.current[v] + frac * (hi - lo)
            if not lo <= val <= hi:
                continue
            res = _imposed(engine, [InterventionSpec(variable=v, type="set", value=val)])
            if res is None:
                continue
            imp, _ = res
            est = engine.model.simulate(engine.state, imp, H, ensemble=False).values[0]
            tru = oracle.simulate(engine.anchor_row, engine.state.exogenous, imp, H)
            e_eff = est[-cfg.target.settle_steps:].mean(axis=0) - base[-cfg.target.settle_steps:].mean(axis=0)
            t_eff = tru[-cfg.target.settle_steps:].mean(axis=0) - base_settle
            for w in nonin:
                if w == v:
                    continue
                if abs(t_eff[j[w]]) / scale[w] >= 1.0:  # a real, detectable effect
                    abs_pct.append(abs(e_eff[j[w]] - t_eff[j[w]]) / sc.nominal(w) * 100)
                    abs_z.append(abs(e_eff[j[w]] - t_eff[j[w]]) / scale[w])
                    signs.append(float(np.sign(e_eff[j[w]]) == np.sign(t_eff[j[w]])))
    # ---- recommendation checked against the oracle
    sel = opt.selected
    sel_vars = [i.variable for i in sel.interventions] if sel else []
    true_met = true_worst = None
    if sel and sel.interventions:
        imp = [Imposed(i.variable, i.current_value, i.proposed_value, i.start_step, i.ramp_steps) for i in sel.interventions]
        z = sc.true_settled(imp)
        req = list(range(len(engine.targets)))
        if opt.status == "partial":
            req = [i for i, t in enumerate(engine.targets) if t not in {x["variable"] for x in opt.infeasibility}]
        true_met = bool((z[req] <= th).all())
        true_worst = float(z[req].max())
    base_true = sc.true_settled([])
    # ---- is ANY candidate feasible in the oracle? (singles grid + coarse pairs, same candidate space as the optimizer)
    oracle_feasible, best_improve_cost, best_improve_z = False, None, np.inf
    acts = [x for x in names if VARIABLE_BY_NAME.get(x) and VARIABLE_BY_NAME[x].role == "controllable"]
    lims = {}
    for v in acts:
        lo, hi = cfg.safety.operating_ranges[v]
        for d, sgn in (("up", 1), ("down", -1)):
            room = (hi - engine.current[v]) if sgn > 0 else (engine.current[v] - lo)
            lims[(v, sgn)] = min(cfg.safety.max_change_fraction * (hi - lo), room)
    combos: list[list[tuple[str, int, float]]] = []
    for v in acts:
        for sgn in (1, -1):
            if lims[(v, sgn)] > 1e-6:
                combos += [[(v, sgn, lims[(v, sgn)] * f / 20)] for f in range(1, 21)]
    for a, b in itertools.combinations(acts, 2):
        for sa, sb in itertools.product((1, -1), repeat=2):
            if lims[(a, sa)] > 1e-6 and lims[(b, sb)] > 1e-6:
                combos += [[(a, sa, lims[(a, sa)] * fa / 5), (b, sb, lims[(b, sb)] * fb / 5)] for fa in range(1, 6) for fb in range(1, 6)]
    for combo in combos:
        specs = [InterventionSpec(variable=v, type="set", value=engine.current[v] + s * m) for v, s, m in combo]
        res = _imposed(engine, specs)
        if res is None:
            continue
        z = sc.true_settled(res[0])
        if (z <= th).all():
            oracle_feasible = True
        if float(z.max()) < best_improve_z:
            best_improve_z, best_improve_cost = float(z.max()), res[1]
    agree = None
    if opt.status == "infeasible":
        agree = not oracle_feasible
    elif opt.status in ("optimal", "partial"):
        agree = bool(true_met) if opt.status == "optimal" else None
    # ---- naive strategies
    nominal_specs = []
    for v in acts:
        nom = VARIABLE_BY_NAME[v].nominal
        lo, hi = cfg.safety.operating_ranges[v]
        cur = engine.current[v]
        tgt = float(np.clip(nom, cur - cfg.safety.max_change_fraction * (hi - lo), cur + cfg.safety.max_change_fraction * (hi - lo)))
        if abs(tgt - cur) > 1e-6:
            nominal_specs.append(InterventionSpec(variable=v, type="set", value=tgt))
    naive_cost = naive_met = None
    if nominal_specs:
        try:
            r = engine.resolve(nominal_specs, effects=False, max_interventions=len(nominal_specs))
            naive_cost = sum(x[1].cost for x in r)
            naive_met = bool((sc.true_settled([x[2] for x in r]) <= th).all())
        except InterventionError:
            pass
    stable = cost_rng = None
    if stability:
        sets = [tuple(sorted(i.variable for i in o.selected.interventions)) if o.selected else () for o in [opt] + stability]
        costs = [o.selected.cost.total for o in [opt] + stability if o.selected]
        stable = len(set(sets)) == 1
        cost_rng = float((max(costs) - min(costs)) / max(np.mean(costs), 1e-9) * 100) if costs else None
    inc = next((i for i in [None]), None)
    return IncidentEval(
        incident_id=incident_id, anchor=str(engine.anchor_time), root_candidates=[], status=opt.status, selected=sel_vars,
        selected_cost=sel.cost.total if sel else None, predicted_met=sel.target_met if sel else None,
        predicted_probability=sel.target_probability if sel else None, true_met=true_met, true_worst_z=true_worst,
        oracle_feasible=oracle_feasible, baseline_true_worst_z=float(base_true.max()), baseline_true_met=bool((base_true <= th).all()), infeasibility_agrees=agree,
        forecast_mae_model_pct=mae_m, forecast_mae_persistence_pct=mae_p, model_vs_oracle_baseline_pct=model_vs_oracle,
        assumption_gap_pct=gap, effect_abs_error_pct=float(np.mean(abs_pct)) if abs_pct else float("nan"),
        effect_abs_error_z=float(np.median(abs_z)) if abs_z else float("nan"),
        effect_sign_accuracy=float(np.mean(signs)) if signs else float("nan"), effect_n=len(signs), naive_restore_cost=naive_cost,
        naive_restore_true_met=naive_met, naive_best_improvement_cost=best_improve_cost if oracle_feasible else None,
        stable=stable, stability_cost_range_pct=cost_rng, seconds=round(time.time() - t0, 1))


def summarise(evals: list[IncidentEval]) -> dict:
    def m(xs: list[float]) -> float | None:
        xs = [x for x in xs if x is not None and not np.isnan(x)]
        return float(np.mean(xs)) if xs else None

    real = [e for e in evals if not e.baseline_true_met]          # incidents with a real physical deviation
    artefact = [e for e in evals if e.baseline_true_met]          # measurement-only deviation (e.g. sensor malfunction)
    opt = [e for e in real if e.status == "optimal"]
    part = [e for e in real if e.status == "partial"]
    inf = [e for e in real if e.status == "infeasible"]
    both = [e for e in opt if e.true_met and e.naive_restore_cost and e.selected_cost]
    return {
        "n_incidents": len(evals),
        "status_counts": {s: sum(e.status == s for e in evals) for s in ("optimal", "partial", "infeasible", "no_intervention_needed")},
        "n_real_physical": len(real),
        "n_measurement_artefact": len(artefact),
        "artefact_unnecessary_action": sum(e.status in ("optimal", "partial") for e in artefact),
        "artefact_no_action": sum(e.status == "infeasible" for e in artefact),
        "optimization_feasibility_rate": m([float(e.status == "optimal") for e in evals]),
        "optimal_rate_real_problems": m([float(e.status == "optimal") for e in real]),
        "oracle_feasible_rate_real_problems": m([float(e.oracle_feasible) for e in real]),
        "target_achievement_rate_oracle": m([float(e.true_met) for e in opt if e.true_met is not None]),
        "false_assurance_rate": m([float(not e.true_met) for e in opt if e.predicted_met and e.true_met is not None]),
        "partial_reachable_target_achievement_oracle": m([float(e.true_met) for e in part if e.true_met is not None]),
        "partial_worst_deviation_reduction": m([1.0 - max(e.true_worst_z, 0.0) / e.baseline_true_worst_z for e in part
                                                if e.true_worst_z is not None and e.baseline_true_worst_z > 0]),
        "infeasible_claims_confirmed_real": m([float(not e.oracle_feasible) for e in inf]),
        "baseline_forecast_mae_pct_30": m([e.forecast_mae_model_pct.get("30") for e in evals]),
        "persistence_mae_pct_30": m([e.forecast_mae_persistence_pct.get("30") for e in evals]),
        "model_vs_oracle_baseline_pct": m([e.model_vs_oracle_baseline_pct for e in evals]),
        "assumption_gap_pct_30": m([e.assumption_gap_pct for e in evals]),
        "effect_abs_error_pct_of_nominal": m([e.effect_abs_error_pct for e in evals]),
        "effect_abs_error_z_median": m([e.effect_abs_error_z for e in evals]),
        "effect_sign_accuracy": m([e.effect_sign_accuracy for e in evals]),
        "cost_vs_restore_all_nominal": m([e.selected_cost / e.naive_restore_cost for e in both]),
        "cost_vs_best_improvement_ignoring_cost": m([e.selected_cost / e.naive_best_improvement_cost for e in opt
                                                      if e.selected_cost and e.naive_best_improvement_cost]),
        "restore_all_meets_target_rate": m([float(e.naive_restore_true_met) for e in real if e.naive_restore_true_met is not None]),
        "stability_same_selection_rate": m([float(e.stable) for e in evals if e.stable is not None]),
        "stability_cost_range_pct": m([e.stability_cost_range_pct for e in evals if e.stability_cost_range_pct is not None]),
    }
```


## `backend/app/intervention/explain.py`

```python
"""Human-readable explanations, templated and filled ONLY from simulation outputs (no free-form claims)."""

from pydantic import BaseModel

from app.intervention.engine import InterventionEngine
from app.intervention.optimizer import OptimizationResult
from app.intervention.results import ScenarioOutcome

LIMITATIONS = [
    "The structural model is linear and lagged, estimated from observational data; it is only trustworthy near operating conditions seen in the data.",
    "Hidden fault effects are estimated from the last observations and assumed to persist unchanged over the horizon (they can grow or heal).",
    "Simulation is noise-free and holds plant inputs (load, ambient) at their current level unless intervened on.",
    "Confidence bands cover parameter uncertainty (bootstrap) only - not wrong structure, hidden confounders or unmodelled dynamics.",
    "A move on an actuator whose own mechanism is faulty is read as restoring that variable (repair / bypass); whether that is physically possible is outside the model.",
    "Anomaly scores are Phase 3 deviation scores measured against what is normal for the operating conditions at the anchor; they are not failure probabilities.",
    "Costs, operating ranges, safety limits and incompatibility rules are illustrative, configurable placeholders - not plant data.",
]
DISCLAIMER = "These are model-based estimates, not guarantees. Validate with the plant's engineers before acting."


class Explanation(BaseModel):
    summary: list[str]
    why_selected: list[str] = []
    why_not_alternatives: list[str] = []
    causal_edges_used: list[str] = []
    expected_improvement: list[str] = []
    constraints: list[str] = []
    uncertainty: list[str] = []
    limitations: list[str] = LIMITATIONS
    disclaimer: str = DISCLAIMER


def _iv(o: ScenarioOutcome) -> str:
    if not o.interventions:
        return "no intervention"
    return ", ".join(f"{i.variable} {i.current_value:g} -> {i.proposed_value:g}{(' ' + i.unit) if i.unit else ''}" for i in o.interventions)


def _improvement(o: ScenarioOutcome) -> list[str]:
    out = []
    for t in o.targets:
        band = f" (band {t.z_end_lo:.1f} to {t.z_end_hi:.1f})" if t.z_end_lo is not None else ""
        out.append(f"{t.variable}: excess deviation {t.z_baseline_end:.1f} without action -> {t.z_end:.1f}{band}; severity {t.severity_now} -> {t.severity_end}.")
    return out


def _uncertainty(o: ScenarioOutcome) -> list[str]:
    lines = [f"Confidence: {o.confidence.level} (score {o.confidence.score:.2f}). " + "; ".join(o.confidence.basis) + "."]
    if o.target_probability is not None:
        lines.append(f"The target is met in {o.target_probability:.0%} of {o.confidence.covers.split(' ')[0]} bootstrap models.")
    lines += list(o.warnings)
    if o.extrapolation_flag:
        lines.append("Some simulated states lie outside the range the model was trained on: treat the numbers as extrapolation.")
    return lines


def _constraints(engine: InterventionEngine, o: ScenarioOutcome) -> list[str]:
    s = engine.cfg.safety
    lines = [f"{i.variable}: allowed range {i.allowed_range[0]:g}-{i.allowed_range[1]:g}, single move <= {s.max_change_fraction:.0%} of the range." for i in o.interventions]
    lines.append(f"At most {s.max_interventions} simultaneous interventions; predicted-state limits: " +
                 ", ".join(f"{k} {'<=' + str(v[1]) if v[1] is not None else ''}{'>=' + str(v[0]) if v[0] is not None else ''}" for k, v in s.predicted_limits.items()) + " (illustrative).")
    for v in o.safety.violations:
        lines.append(("Note: " if v.get("pre_existing") else "VIOLATION: ") + v["message"])
    return lines


def _compensation(engine: InterventionEngine, o: ScenarioOutcome) -> list[str]:
    touched = {i.variable for i in o.interventions}
    out = []
    for t in o.targets:
        off = engine.state.offsets.get(t.variable, 0.0)
        if off and t.variable not in touched and t.met:
            out.append(f"{t.variable} carries an estimated persistent shift of {off:+.3g}; the option compensates for it rather than removing it, so the underlying fault would remain.")
    return out


def explain_scenario(engine: InterventionEngine, o: ScenarioOutcome, base: ScenarioOutcome) -> Explanation:
    worst_b = max((t.z_baseline_end for t in o.targets), default=0.0)
    worst_o = max((t.z_end for t in o.targets), default=0.0)
    s = [f"Simulated do({_iv(o)}): worst target deviation {worst_b:.1f} (no action) -> {worst_o:.1f}; "
         f"{'targets met' if o.target_met else 'targets NOT all met'}" + (f" in {o.target_probability:.0%} of models." if o.target_probability is not None else "."),
         f"Cost {o.cost.total:g} {o.cost.label}; production disruption {o.disruption:.1%}; residual risk {o.residual_risk:.2f} (0 = targets met)."]
    if o.settle_step is not None:
        s.append(f"Targets settle after about {o.settle_step} steps ({o.settle_step * engine.state.step_seconds / 60:.0f} min).")
    down = [f"{d.variable}: {d.baseline_end:.4g} -> {d.end:.4g} ({d.delta:+.3g})" for d in o.downstream[:5]]
    return Explanation(summary=s + (["Downstream changes: " + "; ".join(down) + "."] if down else []),
                       causal_edges_used=o.edges_used, expected_improvement=_improvement(o) + _compensation(engine, o),
                       constraints=_constraints(engine, o), uncertainty=_uncertainty(o))


def explain_optimization(engine: InterventionEngine, r: OptimizationResult) -> Explanation:
    base = r.baseline
    if r.status == "no_intervention_needed":
        return Explanation(summary=["No intervention is needed: every target is already within its threshold in the no-intervention forecast."],
                           uncertainty=_uncertainty(base))
    if r.selected is None:
        lines = [f"No safe intervention within the allowed ranges brings any target within the threshold (status: {r.status})."]
        for x in r.infeasibility:
            lines.append(f"{x['variable']}: best reachable deviation {x['z_best']:.1f} vs target {x['target_z']:g} - " + "; ".join(x["reasons"]) + ".")
        return Explanation(summary=lines, why_not_alternatives=_alternatives(r), constraints=[f"max {engine.cfg.optimizer.max_interventions} interventions; ranges/limits are illustrative."],
                           uncertainty=_uncertainty(base))
    sel = r.selected
    head = ("Selected the cheapest safe option that meets every target" if r.status == "optimal"
            else "Targets cannot all be met. Selected the cheapest safe option that meets the REACHABLE targets")
    summary = [f"{head}: {_iv(sel)}."]
    why = [f"Objective J = {sel.objective:.3f} (cost {sel.objective_terms['cost']:.3f} + disruption {sel.objective_terms['disruption']:.3f} + risk {sel.objective_terms['risk']:.3f}); "
           f"weights cost/disruption/risk = {r.weights['cost']:g}/{r.weights['disruption']:g}/{r.weights['risk']:g}."]
    se = r.smallest_effective
    if se:
        for i in se["interventions"]:
            if i["point_model_minimum_move"] is not None:
                why.append(f"Smallest effective move: {i['variable']} {i['direction']} by {i['point_model_minimum_move']:.3g} is the point-model minimum"
                           f"{' (' + format(i['largest_move_that_fails'], '.3g') + ' fails)' if i['largest_move_that_fails'] is not None else ''}; "
                           f"selected {i['selected_move']:.3g} adds a robustness margin of {i['robustness_margin']:.3g}.")
        why.append(se["note"])
    feas = [c for c in r.candidates if c.status == "feasible"]
    if feas:
        why.append(f"{len(feas)} other feasible option(s) have a higher objective (best: {feas[0].label}, J {feas[0].objective:.3f}).")
    if r.status == "partial":
        for x in r.infeasibility:
            summary.append(f"Not reachable: {x['variable']} (best {x['z_best']:.1f} vs target {x['target_z']:g}) - " + "; ".join(x["reasons"]) + ".")
    return Explanation(summary=summary + [f"Expected: cost {sel.cost.total:g} {sel.cost.label}, disruption {sel.disruption:.1%}, residual risk {sel.residual_risk:.2f}."],
                       why_selected=why, why_not_alternatives=_alternatives(r), causal_edges_used=sel.edges_used,
                       expected_improvement=_improvement(sel) + _compensation(engine, sel), constraints=_constraints(engine, sel),
                       uncertainty=_uncertainty(sel))


def _alternatives(r: OptimizationResult) -> list[str]:
    lines, seen = [], set()
    for c in r.candidates:
        if c.status != "rejected":
            continue
        for x in c.reasons:
            key = (c.label, x["code"])
            if key in seen:
                continue
            seen.add(key)
            lines.append(f"{c.label}: {x['message']}")
    return lines[:12]
```


## `backend/app/intervention/fitting.py`

```python
"""Which rows may be used to fit each structural equation (label-free: Phase 3 guard + Phase 4 incidents)."""

import numpy as np
import pandas as pd

from app.causal.rootcause import Incident


def build_fit_masks(index: pd.DatetimeIndex, incidents: list[Incident], guard: np.ndarray | None,
                    names: list[str], pad: int) -> dict[str, np.ndarray]:
    """Per-variable boolean mask of usable rows.

    A variable's own rows are excluded inside incidents where it is a hypothesised root cause (its mechanism changed,
    so its equation would be corrupted). Downstream variables KEEP those rows: their equations still hold and the
    fault-driven variation is exactly what identifies their slopes. Rows out of operating context are excluded.
    """
    n = len(index)
    base = np.ones(n, dtype=bool) if guard is None else ~np.asarray(guard, dtype=bool)
    masks = {v: base.copy() for v in names}
    for inc in incidents:
        lo = max(0, int(index.searchsorted(pd.Timestamp(inc.start))) - pad)
        hi = min(n, int(index.searchsorted(pd.Timestamp(inc.end))) + pad + 1)
        affected = {h.root_variable for h in inc.hypotheses} or set(inc.anomalous_variables)
        for v in affected:
            if v in masks:
                masks[v][lo:hi] = False
    return masks
```


## `backend/app/intervention/interventions.py`

```python
"""Intervention definition, validation and resolution.

An intervention is a do() on one variable of the project's own catalogue. Only controllable variables (actuators) are
valid by default. Internal sensors may be used only as an explicitly labelled hypothetical; exogenous inputs and
latent fault nodes are rejected.
"""

from typing import Literal

from pydantic import BaseModel, Field

from app.data.variables import VARIABLE_BY_NAME
from app.intervention.config import CostModel, SafetyConfig
from app.intervention.model import Imposed


class InterventionError(ValueError):
    """Invalid or unsafe intervention. `issues` carries machine-readable reasons."""

    def __init__(self, message: str, issues: list[dict] | None = None) -> None:
        super().__init__(message)
        self.issues = issues or [{"code": "invalid_intervention", "message": message}]


class InterventionSpec(BaseModel):
    variable: str
    type: Literal["set", "delta", "scale"] = Field("set", description="set: absolute value; delta: add; scale: multiply the current value.")
    value: float
    start_step: int = Field(0, ge=0)
    ramp_steps: int = Field(0, ge=0, description="0 = immediate step change; otherwise a linear ramp.")


class ExpectedEffect(BaseModel):
    variable: str
    path: list[str]
    lags: list[int]
    sign: Literal["increase", "decrease"]


class ResolvedIntervention(BaseModel):
    variable: str
    unit: str | None
    role: str
    type: str
    current_value: float
    proposed_value: float
    change: float
    direction: Literal["increase", "decrease", "none"]
    allowed_range: tuple[float, float]
    start_step: int
    ramp_steps: int
    cost: float
    cost_label: str
    hypothetical: bool = False
    safety_constraints: list[str]
    expected_effects: list[ExpectedEffect] = []
    note: str | None = None


def role_of(variable: str) -> str | None:
    spec = VARIABLE_BY_NAME.get(variable)
    return spec.role if spec else None


def allowed_range(variable: str, safety: SafetyConfig) -> tuple[float, float]:
    if variable in safety.operating_ranges:
        return safety.operating_ranges[variable]
    spec = VARIABLE_BY_NAME[variable]
    return (spec.plausible_min, spec.plausible_max)


def intervention_cost(variable: str, change: float, safety: SafetyConfig, cost: CostModel) -> float:
    lo, hi = allowed_range(variable, safety)
    return cost.fixed_cost + cost.unit(variable) * (abs(change) / (hi - lo)) / cost.span_unit


def direction(change: float) -> str:
    return "increase" if change > 1e-9 else "decrease" if change < -1e-9 else "none"


def validate(specs: list[InterventionSpec], current: dict[str, float], model_variables: list[str], equation_variables: list[str],
             safety: SafetyConfig, cost: CostModel, allow_hypothetical: bool, max_interventions: int | None = None
             ) -> list[tuple[InterventionSpec, ResolvedIntervention, Imposed]]:
    """Validate a combination; raise InterventionError listing EVERY problem found."""
    issues: list[dict] = []
    if not specs:
        raise InterventionError("At least one intervention is required.", [{"code": "empty", "message": "No intervention given."}])
    limit = max_interventions or safety.max_interventions
    if len(specs) > limit:
        issues.append({"code": "too_many_interventions", "message": f"{len(specs)} interventions exceed the limit of {limit}."})
    seen: set[str] = set()
    resolved: list[tuple[InterventionSpec, ResolvedIntervention, Imposed]] = []
    for s in specs:
        v = s.variable
        if v in seen:
            issues.append({"code": "duplicate_variable", "variable": v, "message": f"{v} is targeted more than once."})
            continue
        seen.add(v)
        if v not in VARIABLE_BY_NAME or v not in model_variables:
            issues.append({"code": "unknown_variable", "variable": v,
                           "message": f"'{v}' is not a variable of this causal model. Available: {sorted(model_variables)}."})
            continue
        role = role_of(v)
        if role == "exogenous" or v not in equation_variables:
            issues.append({"code": "not_intervenable", "variable": v,
                           "message": f"{v} is an external plant input / has no structural equation; it cannot be intervened on."})
            continue
        hypothetical = role != "controllable"
        if hypothetical and not allow_hypothetical:
            issues.append({"code": "not_actuatable", "variable": v,
                           "message": f"{v} is a {role} variable, not an actuator. Set allow_hypothetical=true to simulate it as a "
                                      f"clearly-labelled hypothetical (it will never be recommended)."})
            continue
        cur = current[v]
        target = s.value if s.type == "set" else cur + s.value if s.type == "delta" else cur * s.value
        lo, hi = allowed_range(v, safety)
        if not (lo - 1e-9 <= target <= hi + 1e-9):
            issues.append({"code": "outside_operating_range", "variable": v, "proposed": round(target, 4), "range": [lo, hi],
                           "message": f"Proposed {v} = {target:.4g} is outside the allowed operating range [{lo:g}, {hi:g}]."})
            continue
        if not hypothetical and abs(target - cur) > safety.max_change_fraction * (hi - lo) + 1e-9:
            issues.append({"code": "change_too_large", "variable": v,
                           "message": f"Change of {abs(target - cur):.4g} exceeds the maximum allowed single move "
                                      f"({safety.max_change_fraction:.0%} of the range = {safety.max_change_fraction * (hi - lo):.4g})."})
            continue
        change = target - cur
        c = intervention_cost(v, change, safety, cost)
        spec = VARIABLE_BY_NAME[v]
        res = ResolvedIntervention(
            variable=v, unit=spec.unit, role=role or "unknown", type=s.type, current_value=round(cur, 4),
            proposed_value=round(target, 4), change=round(change, 4), direction=direction(change), allowed_range=(lo, hi),
            start_step=s.start_step, ramp_steps=s.ramp_steps, cost=round(c, 3), cost_label=cost.label, hypothetical=hypothetical,
            safety_constraints=[f"operating range [{lo:g}, {hi:g}] {spec.unit or ''}".strip(),
                                f"single move <= {safety.max_change_fraction:.0%} of range", "illustrative constraints"],
            note="Hypothetical: not an actuator; never recommended." if hypothetical else None)
        resolved.append((s, res, Imposed(v, cur, target, s.start_step, s.ramp_steps)))
    for rule in safety.incompatible:
        a = next((r for _, r, _ in resolved if r.variable == rule.a and r.direction == rule.a_direction), None)
        b = next((r for _, r, _ in resolved if r.variable == rule.b and r.direction == rule.b_direction), None)
        if a and b:
            issues.append({"code": "incompatible_combination", "variables": [rule.a, rule.b], "message": rule.reason})
    if issues:
        raise InterventionError("; ".join(i["message"] for i in issues[:3]) + (f" (+{len(issues) - 3} more)" if len(issues) > 3 else ""),
                                issues)
    return resolved
```


## `backend/app/intervention/model.py`

```python
"""Structural causal model (SCM) estimated from the Phase 4 graph, and do-operator simulation.

Equations (one per non-input variable v, estimated from DATA on the discovered parents; nothing is copied from the
ground truth):

    v[t] = c_v + a_v * v[t-1] + sum_p b_{v,p} * p[t - lag_{p->v}] + delta_v        (noise-free expectation)

* parents and lags come only from supported/tentative DIRECTED Phase 4 edges (lag >= 1);
* delta_v is a hidden mechanism shift (e.g. a developing fault) estimated from the last observed residuals; it is
  non-zero only when significant, and persists in forecasts unless v itself is intervened on;
* plant inputs (exogenous) are held constant in the forecast.

do(v = value): the equation of v is REPLACED by the imposed value (incoming edges and delta_v are cut), and the change
propagates only through the outgoing edges of v. Values are never edited downstream by hand.
A bootstrap ensemble of the coefficients gives parameter uncertainty. Everything produced here is a model estimate.
"""

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.causal.graph import CausalGraph
from app.intervention.config import SimulationConfig

logger = logging.getLogger(__name__)


class ModelError(ValueError):
    """The structural model cannot be fitted or simulated for this input."""


@dataclass
class Equation:
    variable: str
    parents: list[tuple[str, int]]
    beta: np.ndarray  # [intercept, ar, b_1..b_n]
    ensemble: np.ndarray  # (K, 2 + n)
    sigma: float
    n_rows: int
    mean: np.ndarray
    precision: np.ndarray
    d99: float

    def design_distance(self, rows: np.ndarray) -> np.ndarray:
        diff = rows - self.mean
        return np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", diff, self.precision, diff), 0.0))


@dataclass
class AnchorState:
    """What is known 'now' (observed only): recent history, hidden offsets, exogenous levels."""

    index: pd.DatetimeIndex  # timestamps of the history rows (last is 'now')
    history: np.ndarray  # (L, p) observed values, oldest first
    offsets: dict[str, float]
    offset_tstats: dict[str, float]
    exogenous: dict[str, float]
    step_seconds: float
    offset_se: dict[str, float] = field(default_factory=dict)       # standard error of each hidden offset (adaptive mode)
    offset_window_used: dict[str, int] = field(default_factory=dict)


@dataclass
class Imposed:
    """A resolved do() on one variable: value(step) = current -> target over `ramp` steps starting at `start`."""

    variable: str
    current: float
    target: float
    start: int = 0
    ramp: int = 0

    def value(self, step: int) -> float:
        if step < self.start:
            return self.current
        if self.ramp <= 0:
            return self.target
        frac = min(1.0, (step - self.start + 1) / self.ramp)
        return self.current + (self.target - self.current) * frac


@dataclass
class Trajectory:
    values: np.ndarray  # (K, H, p)
    names: list[str]
    extrapolation: dict[str, float] = field(default_factory=dict)  # per variable max design distance ratio

    def column(self, name: str) -> np.ndarray:
        return self.values[:, :, self.names.index(name)]


class StructuralModel:
    def __init__(self, names: list[str], exogenous: list[str], equations: dict[str, Equation], max_lag: int,
                 baseline_mean: dict[str, float], used_edges: list[dict], held: list[str] | None = None) -> None:
        self.names = names
        self.exogenous = exogenous          # external plant inputs: never intervenable
        self.held = held or []              # operator-set inputs: held constant, intervenable
        self.equations = equations
        self.max_lag = max_lag
        self.baseline_mean = baseline_mean
        self.used_edges = used_edges
        self.seed = 42

    # ------------------------------------------------------------------------------------------- fit
    @classmethod
    def fit(cls, frame: pd.DataFrame, graph: CausalGraph, fit_masks: dict[str, np.ndarray], exogenous: list[str],
            cfg: SimulationConfig, tentative_confidence: float = 0.4) -> "StructuralModel":
        held = [h for h in cfg.held_inputs if h in [n.id for n in graph.nodes] and h not in exogenous]
        names = [n.id for n in graph.nodes]
        missing = [n for n in names if n not in frame.columns]
        if missing:
            raise ModelError(f"Variables of the causal graph are missing from the data: {missing}.")
        data = {n: frame[n].to_numpy(dtype=float) for n in names}
        parents: dict[str, list[tuple[str, int]]] = {n: [] for n in names}
        used: list[dict] = []
        for e in graph.edges:
            if e.direction == "directed" and e.lag >= 1 and e.confidence >= tentative_confidence and e.target not in exogenous and e.target not in held:
                parents[e.target].append((e.source, e.lag))
                used.append({"source": e.source, "target": e.target, "lag": e.lag, "confidence": e.confidence,
                             "status": e.status})
        max_lag = max([1] + [lag for ps in parents.values() for _, lag in ps])
        rng = np.random.default_rng(cfg.seed)
        equations: dict[str, Equation] = {}
        for v in names:
            if v in exogenous or v in held:
                continue
            equations[v] = _fit_equation(v, parents[v], data, fit_masks.get(v), max_lag, cfg, rng)
        baseline_mean = {n: float(np.nanmean(data[n][fit_masks[n]] if n in fit_masks and fit_masks[n].any() else data[n]))
                         for n in names}
        model = cls(names, list(exogenous), equations, max_lag, baseline_mean, used, held)
        model.seed = cfg.seed
        return model

    # ----------------------------------------------------------------------------------------- anchor
    def anchor(self, frame: pd.DataFrame, anchor_row: int, cfg: SimulationConfig) -> AnchorState:
        """Observed-only state at row `anchor_row`: nothing after it is read."""
        L = self.max_lag
        if anchor_row < max(L, cfg.offset_window + L):
            raise ModelError("Not enough history before the anchor time to start the simulation.")
        past = frame.iloc[: anchor_row + 1]
        hist = past[self.names].iloc[-L:].ffill().to_numpy(dtype=float)
        if np.isnan(hist).any():
            raise ModelError("Missing values in the most recent observations; cannot initialise the simulation.")
        offsets: dict[str, float] = {}
        tstats: dict[str, float] = {}
        ses: dict[str, float] = {}
        used: dict[str, int] = {}
        adaptive = cfg.offset_mode == "adaptive"
        windows = sorted(set(w for w in cfg.offset_windows if w >= 3)) if adaptive else [cfg.offset_window]
        thr = cfg.offset_tstat_adaptive if adaptive else cfg.offset_tstat
        for v, eq in self.equations.items():
            offsets[v], tstats[v], ses[v], used[v] = 0.0, 0.0, 0.0, windows[0]
            best_t = -1.0
            for n in windows:
                if anchor_row < n + L + max(lag for _, lag in eq.parents + [("", 1)]):
                    continue
                res = _recent_residuals(v, eq, past, n, self.names)
                if res is None:
                    continue
                delta = float(np.mean(res))
                t = abs(delta) * np.sqrt(len(res)) / max(eq.sigma, 1e-9)
                best_t = max(best_t, t)
                if t >= thr:  # shortest significant window: the most recent estimate of the shift
                    rho = float(np.clip(np.corrcoef(res[:-1], res[1:])[0, 1], 0.0, 0.9)) if len(res) > 5 else 0.0
                    n_eff = max(len(res) * (1 - rho) / (1 + rho), 1.0)
                    offsets[v], tstats[v], used[v] = delta, float(t), n
                    ses[v] = float(np.std(res) / np.sqrt(n_eff)) if adaptive else 0.0
                    break
            else:
                tstats[v] = float(max(best_t, 0.0))
        inputs = self.exogenous + self.held
        if cfg.exogenous == "hold_last":
            tail = past[inputs].iloc[-cfg.exogenous_window:]
            exo = {e: float(tail[e].mean()) for e in inputs}
        else:
            exo = {e: self.baseline_mean[e] for e in inputs}
        idx = pd.DatetimeIndex(past.index[-L:])
        step = float(np.median(np.diff(pd.DatetimeIndex(past.index[-200:]).to_numpy())) / np.timedelta64(1, "s"))
        return AnchorState(idx, hist, offsets, tstats, exo, step, ses, used)

    def _offset_z(self, v: str, K: int) -> np.ndarray:
        """Fixed (seeded) standard-normal draws per variable: the offset's sampling uncertainty enters every ensemble member."""
        rng = np.random.default_rng([self.seed, sum(map(ord, v))])
        return rng.standard_normal(K)

    # --------------------------------------------------------------------------------------- simulate
    def simulate(self, state: AnchorState, imposed: list[Imposed], horizon: int, ensemble: bool = True) -> Trajectory:
        names, p, L = self.names, len(self.names), len(state.history)
        K = next(iter(self.equations.values())).ensemble.shape[0] if ensemble else 1
        X = np.zeros((K, L + horizon, p))
        X[:, :L, :] = state.history[None]
        col = {n: i for i, n in enumerate(names)}
        do = {i.variable: i for i in imposed}
        for e, val in state.exogenous.items():
            X[:, L:, col[e]] = val
        off_k = {v: state.offsets.get(v, 0.0) + (state.offset_se.get(v, 0.0) * self._offset_z(v, K) if ensemble else 0.0)
                 for v in self.equations}
        for step in range(horizon):
            t = L + step
            for v, imp in do.items():
                if v not in self.equations and step >= imp.start:  # held input (e.g. load setpoint)
                    X[:, t, col[v]] = imp.value(step)
            for v, eq in self.equations.items():
                j = col[v]
                if v in do and step >= do[v].start:  # before `start` the node still follows its own equation
                    X[:, t, j] = do[v].value(step)
                    continue
                beta = eq.ensemble if ensemble else eq.beta[None]
                val = beta[:, 0] + beta[:, 1] * X[:, t - 1, j] + off_k[v]
                for i, (pn, lag) in enumerate(eq.parents):
                    val = val + beta[:, 2 + i] * X[:, t - lag, col[pn]]
                X[:, t, j] = val
        # extrapolation: distance of every simulated design row from the training data, vectorised over (members, steps)
        dist_max: dict[str, np.ndarray] = {}
        for v, eq in self.equations.items():
            j = col[v]
            rows = np.stack([X[:, L - 1: L + horizon - 1, j]] + [X[:, L - lag: L + horizon - lag, col[pn]] for pn, lag in eq.parents], axis=-1)
            d = eq.design_distance(rows.reshape(-1, rows.shape[-1])).reshape(K, horizon)
            if v in do:  # steps where the node is imposed have no equation row
                d[:, do[v].start:] = 0.0
            dist_max[v] = d.max(axis=1)
        ratios = {v: float(np.max(d) / max(self.equations[v].d99, 1e-9)) for v, d in dist_max.items()}
        return Trajectory(X[:, L:, :], names, ratios)


# ------------------------------------------------------------------------------------------- internals
def _design(v: str, parents: list[tuple[str, int]], data: dict[str, np.ndarray], max_lag: int) -> tuple[np.ndarray, np.ndarray]:
    n = len(data[v])
    cols = [np.ones(n - max_lag), data[v][max_lag - 1: n - 1]]
    for pn, lag in parents:
        cols.append(data[pn][max_lag - lag: n - lag])
    return np.column_stack(cols), data[v][max_lag:]


def _fit_equation(v: str, parents: list[tuple[str, int]], data: dict[str, np.ndarray], mask: np.ndarray | None,
                  max_lag: int, cfg: SimulationConfig, rng: np.random.Generator) -> Equation:
    X, y = _design(v, parents, data, max_lag)
    ok = ~np.isnan(X).any(axis=1) & ~np.isnan(y)
    if mask is not None:
        ok &= mask[max_lag:]
    if ok.sum() < 200:
        raise ModelError(f"Too few usable rows ({int(ok.sum())}) to fit the structural equation of {v}.")
    Xo, yo = X[ok], y[ok]

    def solve(Xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
        scale = Xs.std(axis=0) + 1e-9
        scale[0] = 1.0
        Z = Xs / scale
        A = Z.T @ Z + cfg.ridge * len(Z) * np.diag([0.0] + [1.0] * (Z.shape[1] - 1))
        return np.linalg.solve(A, Z.T @ ys) / scale

    beta = solve(Xo, yo)
    if beta[1] >= 0.995:
        logger.warning("Autoregressive coefficient of %s clipped (%.3f).", v, beta[1])
        beta[1] = 0.995
    res = yo - Xo @ beta
    sigma = float(1.4826 * np.median(np.abs(res - np.median(res))) + 1e-9)
    # block bootstrap over the usable rows -> parameter uncertainty
    n, block = len(Xo), min(cfg.block_length, len(Xo))
    members = []
    for _ in range(cfg.ensemble_size):
        starts = rng.integers(0, n - block + 1, size=int(np.ceil(n / block)))
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        try:
            b = solve(Xo[idx], yo[idx])
        except np.linalg.LinAlgError:
            b = beta
        b[1] = min(b[1], 0.995)
        members.append(b)
    feats = Xo[:, 1:]
    mean = feats.mean(axis=0)
    cov = np.cov(feats, rowvar=False).reshape(feats.shape[1], feats.shape[1]) + 1e-9 * np.eye(feats.shape[1])
    prec = np.linalg.inv(cov)
    diff = feats - mean
    d = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", diff, prec, diff), 0.0))
    return Equation(v, parents, beta, np.array(members), sigma, int(ok.sum()), mean, prec, float(np.percentile(d, 99)))


def _recent_residuals(v: str, eq: Equation, past: pd.DataFrame, n: int, names: list[str]) -> np.ndarray | None:
    maxlag = max([1] + [lag for _, lag in eq.parents])
    tail = past.iloc[-(n + maxlag):]
    y = tail[v].to_numpy(dtype=float)[maxlag:]
    cols = [np.ones(len(y)), tail[v].to_numpy(dtype=float)[maxlag - 1: len(tail) - 1]]
    for pn, lag in eq.parents:
        cols.append(tail[pn].to_numpy(dtype=float)[maxlag - lag: len(tail) - lag])
    X = np.column_stack(cols)
    ok = ~np.isnan(X).any(axis=1) & ~np.isnan(y)
    if ok.sum() < max(3, n // 2):
        return None
    return y[ok] - X[ok] @ eq.beta
```


## `backend/app/intervention/optimizer.py`

```python
"""Intervention optimizer: the smallest effective, safe, cheap intervention - not the largest improvement.

Minimises      J = w_cost * cost/cost_scale + w_disruption * disruption + w_risk * residual_risk
subject to     operating ranges, max change per move, max number of interventions, incompatible-pair rules,
               predicted-state limits (illustrative), the causal model, and a ROBUST target:
               every target's settled |z| <= z_target in at least `min_target_probability` of the bootstrap models.

Search (deterministic, no random numbers):
  1. do-nothing is a candidate;
  2. per actuator and direction, a grid from the current value towards the bound; the smallest magnitude that meets
     the target with the point model is found, then widened in small steps until the bootstrap criterion holds;
  3. combinations (up to `max_interventions`) on a coarse grid, verified with the ensemble for the best few.
If nothing is feasible, the best PARTIAL option is returned with machine-readable reasons.
"""

import itertools
import logging
from typing import Literal

import numpy as np
from pydantic import BaseModel

from app.intervention.engine import Eval, InterventionEngine
from app.intervention.interventions import InterventionError, InterventionSpec, allowed_range
from app.intervention.results import ScenarioOutcome

logger = logging.getLogger(__name__)
ROBUST_STEPS = 12


class CandidateSummary(BaseModel):
    label: str
    interventions: list[dict]
    n_interventions: int
    cost: float
    disruption: float
    residual_risk: float
    objective: float
    worst_target_z: float
    target_met: bool
    target_probability: float | None
    safe: bool
    status: Literal["selected", "feasible", "rejected"]
    reasons: list[dict]


class OptimizationResult(BaseModel):
    status: Literal["optimal", "no_intervention_needed", "partial", "infeasible"]
    selected: ScenarioOutcome | None
    baseline: ScenarioOutcome
    candidates: list[CandidateSummary]
    infeasibility: list[dict]
    smallest_effective: dict | None
    weights: dict[str, float]
    constraints: dict
    n_evaluated: int
    notes: list[str]


class _Cand:
    def __init__(self, specs: list[InterventionSpec], ev: Eval) -> None:
        self.specs, self.ev = specs, ev

    @property
    def label(self) -> str:
        return " + ".join(f"{r.variable} {r.current_value:g}->{r.proposed_value:g}" for r in self.ev.resolved)

    @property
    def worst_z(self) -> float:
        return float(self.ev.z_settled_c.max()) if self.ev.z_settled_c.size else 0.0


def optimize(engine: InterventionEngine) -> OptimizationResult:
    """Deterministic search; the result for a given engine never changes, so it is computed once per engine object
    (the services keep engines in an LRU cache). Callers must treat the returned model as read-only."""
    cached = getattr(engine, "_optimization", None)
    if cached is None:
        cached = _optimize(engine)
        engine._optimization = cached
    return cached


def _optimize(engine: InterventionEngine) -> OptimizationResult:
    cfg, opt = engine.cfg, engine.cfg.optimizer
    base = engine.baseline()
    base_out = engine.outcome("no_intervention", "baseline", base)
    constraints = {"safety": engine.cfg.safety.model_dump(mode="json"), "target": cfg.target.model_dump(mode="json"),
                   "max_interventions": opt.max_interventions, "illustrative": True}
    weights = opt.weights.model_dump()
    min_p = cfg.target.min_target_probability
    n_eval = 0
    if base.met_c and (base.prob or 0) >= min_p:
        return OptimizationResult(status="no_intervention_needed", selected=base_out, baseline=base_out, candidates=[],
                                  infeasibility=[], smallest_effective=None, weights=weights, constraints=constraints, n_evaluated=0,
                                  notes=["All targets are already within the threshold in the no-intervention forecast."])

    variables = opt.variables or [v for v in engine.names if _is_actuator(v) and v in (list(engine.model.equations) + engine.model.held)]
    unknown = [v for v in variables if v not in engine.names or not _is_actuator(v)]
    if unknown:
        raise InterventionError(f"Candidate variables {unknown} are not actuators of this model.",
                                [{"code": "not_actuatable", "variable": v, "message": f"{v} is not an actuator."} for v in unknown])
    records: list[dict] = []   # every rejected / feasible record for explanations

    # ------------------------------------------------------------------ single-variable search (point model)
    lims = {}
    for v in variables:
        lo, hi = allowed_range(v, cfg.safety)
        cur = engine.current[v]
        span = hi - lo
        lims[v] = {"increase": min(cfg.safety.max_change_fraction * span, hi - cur), "decrease": min(cfg.safety.max_change_fraction * span, cur - lo)}
    singles: dict[tuple[str, str], list[tuple[float, _Cand]]] = {}
    for v in variables:
        for d in ("increase", "decrease"):
            lim = lims[v][d]
            if lim < 1e-6:
                records.append({"variables": [v], "direction": d, "code": "no_room", "message": f"{v} is already at its {'upper' if d == 'increase' else 'lower'} operating limit."})
                continue
            sign = 1 if d == "increase" else -1
            pts = []
            for m in np.linspace(0, lim, opt.grid_points)[1:]:
                spec = InterventionSpec(variable=v, type="set", value=engine.current[v] + sign * float(m))
                try:
                    r = engine.resolve([spec], effects=False)
                except InterventionError:
                    continue
                ev = engine.evaluate(r, ensemble=False)
                n_eval += 1
                pts.append((float(m), _Cand([spec], ev)))
            singles[(v, d)] = pts

    finalists: list[_Cand] = []
    best_partial: list[_Cand] = []
    for (v, d), pts in singles.items():
        feas = [(m, c) for m, c in pts if c.ev.met_c and c.ev.safety_ok]
        if feas:
            m0, c0 = feas[0]
            robust = _robustify(engine, [c0.specs[0]], lims, [v], [d], m0, min_p)
            n_eval += robust[1]
            if robust[0] is not None:
                finalists.append(robust[0])
            else:
                records.append({"variables": [v], "direction": d, "code": "not_robust", "message": f"{v} {d} meets the target with the point model but not in {min_p:.0%} of bootstrap models within its allowed range."})
        else:
            if pts:
                bestc = min((c for _, c in pts), key=lambda c: (c.worst_z, c.ev.objective))
                records.append({"variables": [v], "direction": d, "code": "cannot_reach_target",
                                "message": f"{v} {d}: best reachable worst-target |z| = {bestc.worst_z:.1f} (target {cfg.target.z_target:g}).",
                                "best_worst_z": round(bestc.worst_z, 2), "safe": bestc.ev.safety_ok})
                if not bestc.ev.safety_ok:
                    records.append({"variables": [v], "direction": d, "code": "violates_safety", "message": f"{v} {d}: " + "; ".join(x["message"] for x in bestc.ev.violations if not x.get("pre_existing"))})
                best_partial.extend(c for _, c in pts if c.ev.safety_ok)

    # ------------------------------------------------------------------ combinations (coarse grid)
    pair_cands: list[_Cand] = []
    if opt.consider_combinations and opt.max_interventions >= 2 and len(variables) >= 2:
        for k in range(2, min(opt.max_interventions, len(variables)) + 1):
            g = opt.pair_grid if k == 2 else min(opt.pair_grid, 5)
            for combo in itertools.combinations(variables, k):
                for dirs in itertools.product(("increase", "decrease"), repeat=k):
                    if any(lims[v][d] < 1e-6 for v, d in zip(combo, dirs)):
                        continue
                    for fr in itertools.product(range(1, g + 1), repeat=k):
                        specs = [InterventionSpec(variable=v, type="set", value=engine.current[v] + (1 if d == "increase" else -1) * lims[v][d] * f / g)
                                 for v, d, f in zip(combo, dirs, fr)]
                        try:
                            r = engine.resolve(specs, effects=False)
                        except InterventionError as exc:
                            if any(i["code"] == "incompatible_combination" for i in exc.issues) and fr == (1,) * k:
                                records.append({"variables": list(combo), "direction": "/".join(dirs), "code": "incompatible_combination", "message": exc.issues[-1]["message"]})
                            continue
                        ev = engine.evaluate(r, ensemble=False)
                        n_eval += 1
                        c = _Cand(specs, ev)
                        pair_cands.append(c)
        feas_pairs = sorted((c for c in pair_cands if c.ev.met_c and c.ev.safety_ok), key=lambda c: c.ev.objective)
        seen = set()
        for c in feas_pairs:
            key = tuple(sorted((s.variable, 1 if s.value > engine.current[s.variable] else -1) for s in c.specs))
            if key in seen:
                continue
            seen.add(key)
            if len(seen) > opt.top_pairs:
                break
            robust = _robustify_combo(engine, c, lims, min_p)
            n_eval += robust[1]
            if robust[0] is not None:
                finalists.append(robust[0])
        if not feas_pairs and pair_cands:
            best_partial.extend(c for c in pair_cands if c.ev.safety_ok)

    # ------------------------------------------------------------------ selection
    th = cfg.target.z_target
    all_idx = list(range(len(engine.targets)))
    point_cands = [c for pts in singles.values() for _, c in pts] + pair_cands
    finalists.sort(key=lambda c: (c.ev.objective, len(c.specs), c.ev.cost))
    selected: _Cand | None = finalists[0] if finalists else None
    cands: list[CandidateSummary] = []
    for c in finalists:
        cands.append(_summary(c, "selected" if c is selected else "feasible", [] if c is selected else [
            {"code": "higher_objective", "message": f"Objective {c.ev.objective:.3f} vs {selected.ev.objective:.3f} for the selected option." if selected else ""}]))
    status = "optimal"
    infeasibility: list[dict] = []
    notes: list[str] = []
    unreachable: list[int] = []
    if selected is None:
        # Which targets can be brought within the threshold by ANY safe candidate, and jointly? (greedy maximal set)
        safe = [c for c in point_cands if c.ev.safety_ok]
        counts = [sum(1 for c in safe if c.ev.z_settled_c[i] <= th) for i in all_idx]
        sat = lambda c: [i for i in all_idx if c.ev.z_settled_c[i] <= th]  # noqa: E731
        best_c = max(safe, key=lambda c: (len(sat(c)), -c.ev.objective), default=None)
        req = sat(best_c) if best_c is not None else []
        unreachable = [i for i in all_idx if i not in req]
        if req:
            ok = sorted((c for c in safe if (c.ev.z_settled_c[req] <= th).all()), key=lambda c: (c.ev.objective, len(c.specs)))
            seen: set = set()
            partials: list[_Cand] = []
            for c in ok:
                key = tuple(sorted((s.variable, s.value > engine.current[s.variable]) for s in c.specs))
                if key in seen:
                    continue
                seen.add(key)
                if len(seen) > opt.top_pairs + 3:
                    break
                rb = _robustify_combo(engine, c, lims, min_p, req)
                n_eval += rb[1]
                if rb[0] is not None:
                    partials.append(rb[0])
            partials.sort(key=lambda c: (c.ev.objective, len(c.specs), c.ev.cost))
            if partials:
                selected = partials[0]
                status = "partial"
                for c in partials:
                    cands.append(_summary(c, "selected" if c is selected else "feasible", [
                        {"code": "partial_only", "message": "Meets the reachable targets only."}] if c is selected else [
                        {"code": "higher_objective", "message": f"Objective {c.ev.objective:.3f} vs {selected.ev.objective:.3f}."}]))
        if selected is None:
            status = "infeasible"
        infeasibility = _infeasibility(engine, base, point_cands, unreachable if req else all_idx, variables)
        if status == "partial":
            notes.append("Not all targets can be reached; the option below fixes the reachable ones and the rest are listed under infeasibility.")
    for r in records:
        cands.append(CandidateSummary(label=" + ".join(r["variables"]) + f" ({r.get('direction', '')})", interventions=[], n_interventions=len(r["variables"]),
                                      cost=0.0, disruption=0.0, residual_risk=base.risk_c, objective=0.0,
                                      worst_target_z=float(r.get("best_worst_z", 0.0)), target_met=False, target_probability=None,
                                      safe=r["code"] != "violates_safety", status="rejected", reasons=[r]))
    out_sel = None
    smallest = None
    if selected is not None:
        r = engine.resolve(selected.specs, effects=True)
        ev = selected.ev if selected.ev.ens is not None else engine.evaluate(r, ensemble=True)
        ev.resolved = [x[1] for x in r]
        out_sel = engine.outcome("optimized", "optimized", ev)
        smallest = _smallest(engine, selected, singles, lims, min_p)
    if len(cands) > 60:
        cands = [c for c in cands if c.status != "rejected"] + [c for c in cands if c.status == "rejected"][:20]
    notes.append("Constraints and costs are illustrative and configurable; confidence covers parameter uncertainty only.")
    return OptimizationResult(status=status, selected=out_sel, baseline=base_out, candidates=cands, infeasibility=infeasibility,
                              smallest_effective=smallest, weights=weights, constraints=constraints, n_evaluated=n_eval, notes=notes)


# ----------------------------------------------------------------------------------------------- helpers
def _is_actuator(v: str) -> bool:
    from app.intervention.interventions import role_of
    return role_of(v) == "controllable"


def _robustify(engine: InterventionEngine, specs: list[InterventionSpec], lims: dict, vs: list[str], ds: list[str], m0: float, min_p: float
               ) -> tuple[_Cand | None, int]:
    """Widen a single move from its point-model minimum until the bootstrap criterion holds (or the range is exhausted)."""
    v, d = vs[0], ds[0]
    sign = 1 if d == "increase" else -1
    lim = lims[v][d]
    n = 0
    for k in range(ROBUST_STEPS + 1):
        m = min(lim, m0 * (1 + 0.1 * k) + (0.01 * lim if k else 0))
        spec = InterventionSpec(variable=v, type="set", value=engine.current[v] + sign * m)
        try:
            r = engine.resolve([spec], effects=False)
        except InterventionError:
            break
        ev = engine.evaluate(r, ensemble=True)
        n += 1
        if ev.safety_ok and ev.prob is not None and ev.prob >= min_p and ev.met_c:
            return _Cand([spec], ev), n
        if m >= lim - 1e-9:
            break
    return None, n


def _ok(engine: InterventionEngine, ev: Eval, req: list[int] | None, min_p: float) -> bool:
    if req is None:
        return ev.safety_ok and ev.prob is not None and ev.prob >= min_p and ev.met_c
    th = engine.cfg.target.z_target
    p = float((ev.z_settled_e[:, req] <= th).all(axis=1).mean()) if ev.z_settled_e is not None else 0.0
    return ev.safety_ok and p >= min_p and bool((ev.z_settled_c[req] <= th).all())


def _robustify_combo(engine: InterventionEngine, c: _Cand, lims: dict, min_p: float, req: list[int] | None = None
                     ) -> tuple[_Cand | None, int]:
    n = 0
    for k in range(ROBUST_STEPS + 1):
        scale = 1.0 + 0.1 * k
        specs = []
        for s in c.specs:
            cur = engine.current[s.variable]
            d = "increase" if s.value > cur else "decrease"
            move = min(lims[s.variable][d], abs(s.value - cur) * scale)
            specs.append(InterventionSpec(variable=s.variable, type="set", value=cur + (move if d == "increase" else -move)))
        try:
            r = engine.resolve(specs, effects=False)
        except InterventionError:
            break
        ev = engine.evaluate(r, ensemble=True)
        n += 1
        if _ok(engine, ev, req, min_p):
            return _Cand(specs, ev), n
    return None, n


def _summary(c: _Cand, status: str, reasons: list[dict]) -> CandidateSummary:
    ev = c.ev
    return CandidateSummary(
        label=c.label, n_interventions=len(c.specs),
        interventions=[{"variable": r.variable, "from": r.current_value, "to": r.proposed_value, "unit": r.unit} for r in ev.resolved],
        cost=round(ev.cost, 3), disruption=round(float(ev.disruption_e.mean()) if ev.disruption_e is not None else ev.disruption_c, 4),
        residual_risk=round(float(ev.risk_e.mean()) if ev.risk_e is not None else ev.risk_c, 4), objective=round(ev.objective, 4),
        worst_target_z=round(c.worst_z, 2), target_met=ev.met_c, target_probability=round(ev.prob, 3) if ev.prob is not None else None,
        safe=ev.safety_ok, status=status, reasons=reasons)  # type: ignore[arg-type]


def _smallest(engine: InterventionEngine, sel: _Cand, singles: dict, lims: dict, min_p: float) -> dict:
    """Why the selected move is the smallest effective one: magnitude just below it fails (point model)."""
    out = {"interventions": []}
    for s in sel.specs:
        cur = engine.current[s.variable]
        d = "increase" if s.value > cur else "decrease"
        mag = abs(s.value - cur)
        pts = singles.get((s.variable, d), [])
        below = [(m, c) for m, c in pts if m < mag - 1e-9]
        fails = [m for m, c in below if not (c.ev.met_c and c.ev.safety_ok)]
        first_ok = next((m for m, c in pts if c.ev.met_c and c.ev.safety_ok), None)
        out["interventions"].append({"variable": s.variable, "direction": d, "selected_move": round(mag, 4),
                                     "point_model_minimum_move": round(first_ok, 4) if first_ok is not None and len(sel.specs) == 1 else None,
                                     "robustness_margin": round(mag - first_ok, 4) if first_ok is not None and len(sel.specs) == 1 else None,
                                     "largest_move_that_fails": round(max(fails), 4) if fails and len(sel.specs) == 1 else None})
    out["note"] = ("Moves below the point-model minimum do not bring every target within the threshold; the selected move adds a margin so that "
                   f"at least {min_p:.0%} of the bootstrap models meet the target.")
    return out


def _infeasibility(engine: InterventionEngine, base: Eval, point_cands: list, idx: list[int], variables: list[str]) -> list[dict]:
    th = engine.cfg.target.z_target
    out = []
    safe = [c for c in point_cands if c.ev.safety_ok]
    for i in idx:
        t = engine.targets[i]
        z_best = min([float(c.ev.z_settled_c[i]) for c in safe] + [float(base.z_settled_c[i])])
        reach = [a for a in variables if a == t or engine.paths(a, t)]
        off = engine.state.offsets.get(t, 0.0)
        reasons = []
        if not reach:
            reasons.append("no modelled actuator has a causal path to this variable")
        if abs(off) > 0 and engine.state.offset_tstats.get(t, 0) >= engine.cfg.simulation.offset_tstat and t not in variables:
            reasons.append(f"a persistent shift of {off:+.3g} in its own mechanism (t={engine.state.offset_tstats[t]:.0f}) is not removable "
                           "by any allowed actuator move - consistent with a fault at this component (e.g. wear) rather than an operating setting")
        if not reasons:
            reasons.append("the allowed operating range / single-move limit is exhausted before the target is reached, or reaching it needs an unsafe state")
        alone = z_best <= th
        if alone:
            reasons = [f"reachable on its own, but not together with the other targets within {engine.cfg.optimizer.max_interventions} "
                       "simultaneous interventions"]
        out.append({"variable": t, "z_best": round(z_best, 2), "z_baseline": round(float(base.z_settled_c[i]), 2),
                    "target_z": th, "actuators_with_path": reach, "reasons": reasons})
    return out
```


## `backend/app/intervention/results.py`

```python
"""Pydantic result models (also used verbatim by the API and the stored payloads)."""

from typing import Literal

from pydantic import BaseModel

from app.intervention.interventions import ResolvedIntervention

PROVENANCE_NOTE = {
    "observed": "measured sensor values from the data (up to the anchor time)",
    "model_estimated": "forecast of the fitted structural model with NO intervention (what likely happens if nothing is done)",
    "simulated_counterfactual": "what the model predicts WOULD happen under the intervention (do-operator); never observed",
}


class SeriesOut(BaseModel):
    variable: str
    unit: str | None
    provenance: Literal["model_estimated", "simulated_counterfactual"]
    observed_steps: list[int]
    observed: list[float]
    steps: list[int]
    central: list[float]
    lo: list[float] | None = None
    hi: list[float] | None = None


class TargetOutcome(BaseModel):
    variable: str
    z_now_observed: float
    z_end: float
    z_end_lo: float | None
    z_end_hi: float | None
    z_baseline_end: float
    severity_now: str
    severity_end: str
    met: bool
    met_probability: float | None
    checkpoints: dict[str, float]


class DownstreamImpact(BaseModel):
    variable: str
    unit: str | None
    baseline_end: float
    end: float
    delta: float
    delta_lo: float | None
    delta_hi: float | None
    delta_z: float
    edges_used: list[str]


class CostOut(BaseModel):
    total: float
    items: dict[str, float]
    label: str


class SafetyOut(BaseModel):
    ok: bool
    violations: list[dict]
    illustrative: bool = True


class ConfidenceOut(BaseModel):
    level: Literal["high", "medium", "low"]
    score: float
    basis: list[str]
    covers: str = "parameter uncertainty of the fitted equations only (bootstrap); not structural or hidden-confounder error"


class ScenarioOutcome(BaseModel):
    name: str
    kind: Literal["baseline", "scenario", "combined", "optimized"]
    provenance: Literal["model_estimated", "simulated_counterfactual"]
    interventions: list[ResolvedIntervention]
    series: dict[str, SeriesOut]
    targets: list[TargetOutcome]
    downstream: list[DownstreamImpact]
    cost: CostOut
    disruption: float
    disruption_note: str
    residual_risk: float
    residual_risk_lo: float | None
    residual_risk_hi: float | None
    objective: float
    objective_terms: dict[str, float]
    target_met: bool
    target_probability: float | None
    settle_step: int | None
    safety: SafetyOut
    extrapolation: dict[str, float]
    extrapolation_flag: bool
    confidence: ConfidenceOut
    edges_used: list[str]
    warnings: list[str] = []
```


## `backend/app/intervention/risk.py`

```python
"""Anomaly score (Phase 3 context model), severity and residual risk of a (simulated) state.

z is the Phase 3 context-conditioned residual z-score. Residual risk is a bounded MODEL DEVIATION score in [0, 1]
(0 once every target is within `z_target`, rising smoothly towards 1). It is not a probability of failure.
"""

import numpy as np
import pandas as pd

from app.anomaly.config import SeverityThresholds
from app.anomaly.context import ContextModel
from app.anomaly.severity import severity_from_ratio
from app.intervention.config import TargetSpec


def z_series(context: ContextModel, history: pd.DataFrame, values: np.ndarray, names: list[str], step_seconds: float,
             targets: list[str], freeze_context: bool = False, hold: dict[str, float] | None = None) -> np.ndarray:
    """SIGNED z of `targets` over the simulated rows; shape (H, T). `history` = observed rows up to now (tail).

    freeze_context: the operating-context columns of the simulated rows are replaced by their value at 'now', so the
    expected (normal) value is the one for the operating conditions at the anchor."""
    H = values.shape[0]
    start = history.index[-1]
    idx = pd.DatetimeIndex([start + pd.Timedelta(seconds=step_seconds * (i + 1)) for i in range(H)])
    sim = pd.DataFrame(values, index=idx, columns=names)
    for c in history.columns:
        if c not in sim.columns:
            sim[c] = history[c].iloc[-1]
    if freeze_context:
        for c in context.context_cols:
            if c in sim.columns:
                sim[c] = float((hold or {}).get(c, history[c].iloc[-context.baseline_window:].mean()))
    full = pd.concat([history[sim.columns.tolist()], sim])
    _, z = context.residual_z(full)
    out = z.iloc[-H:][targets].to_numpy(dtype=float)
    return np.nan_to_num(out, nan=0.0)


def frozen_expectation(context: ContextModel, history: pd.DataFrame, names: list[str], step_seconds: float, targets: list[str],
                       H: int, hold: dict[str, float] | None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Expected value, residual scale and context inflation of `targets` over the H simulated rows when the operating
    context is FROZEN. They depend only on the history and the frozen context, never on simulated values, so they are
    computed once and reused for every candidate and every bootstrap member (same arithmetic as ``z_series``)."""
    start = history.index[-1]
    idx = pd.DatetimeIndex([start + pd.Timedelta(seconds=step_seconds * (i + 1)) for i in range(H)])
    sim = pd.DataFrame(np.zeros((H, len(names))), index=idx, columns=names)
    for c in history.columns:
        if c not in sim.columns:
            sim[c] = history[c].iloc[-1]
    for c in context.context_cols:
        if c in sim.columns:
            sim[c] = float((hold or {}).get(c, history[c].iloc[-context.baseline_window:].mean()))
    full = pd.concat([history[sim.columns.tolist()], sim])
    exp = context.expected(full)
    infl = context.uncertainty_inflation(full)
    scale = pd.Series(context.scale_)
    return (exp.iloc[-H:][targets].to_numpy(dtype=float), scale[targets].to_numpy(dtype=float), np.asarray(infl)[-H:])


def z_from_frozen(values: np.ndarray, target_idx: list[int], exp_t: np.ndarray, scale_t: np.ndarray, infl: np.ndarray) -> np.ndarray:
    """Signed z of the targets for simulated values (..., H, p) given the cached frozen expectation; shape (..., H, T)."""
    z = (values[..., target_idx] - exp_t) / scale_t / infl[:, None]
    return np.nan_to_num(z, nan=0.0)


def settled_z(z: np.ndarray, settle: int) -> np.ndarray:
    """Mean |z| over the final `settle` steps; (H, T) -> (T,)  or (K, H, T) -> (K, T)."""
    return z[..., -settle:, :].mean(axis=-2)


def risk_from_z(z_settled: np.ndarray, target: TargetSpec) -> np.ndarray:
    """Smooth, strictly increasing deviation score per target: 1 - exp(-(z - z_target)+ / (z_saturation - z_target)).

    0 when the target is met, 0.63 at z_saturation, approaching 1 beyond it (it never saturates flat, so the optimizer
    can still tell a bad option from a worse one). Aggregate = mean of (worst target, average over targets)."""
    r = 1.0 - np.exp(-np.maximum(z_settled - target.z_target, 0.0) / (target.z_saturation - target.z_target))
    if not r.shape[-1]:
        return np.zeros(r.shape[:-1])
    return 0.5 * r.max(axis=-1) + 0.5 * r.mean(axis=-1)


def severity_label(z_peak: float, target: TargetSpec, th: SeverityThresholds | None = None) -> str:
    level, _ = severity_from_ratio(float(z_peak) / target.alarm_z, 0, th or SeverityThresholds())
    return str(getattr(level, "value", level))
```


## `backend/app/intervention/run.py`

```python
"""Command line: generate synthetic data, run the pipeline up to the causal graph, optimise every failure incident and
score the results against the known true equations.

    python -m app.intervention.run --seeds 1001 2002 --out-dir ../evaluation [--stability]

Runs fully in memory. The true equations are used only for the final scoring.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import discover
from app.causal.rootcause import rank_root_causes
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import run_pipeline
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.evaluation import IncidentEval, Oracle, evaluate_incident, summarise
from app.intervention.model import ModelError
from app.intervention.optimizer import optimize

TUNED_SEEDS = [1001, 2002, 3003]


def evaluate_seed(seed: int, n_steps: int, stability: bool, cfg: FullConfig, kinds: tuple[str, ...] = ("failure",)) -> list[IncidentEval]:
    data = generate(GeneratorConfig(seed=seed, n_steps=n_steps))
    clean = run_pipeline(data.metrics_raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS).clean
    eng = AnomalyEngine(AnomalyConfig(seed=seed))
    eng.fit(clean)
    run = eng.run(clean, None)
    guard = np.asarray(run.guard)
    ccfg = CausalConfig(n_bootstrap=20)
    index = pd.DatetimeIndex(clean.index)
    mask = baseline_mask(index, run.report.anomalies, guard, ccfg.baseline_pad_steps)
    graph = discover(clean, mask, ccfg)
    roots = rank_root_causes(clean, graph, run.report.anomalies, mask, ccfg)
    out: list[IncidentEval] = []
    for inc in roots.incidents:
        if inc.kind not in kinds:
            continue
        try:
            engine = InterventionEngine.build(clean, graph, roots.incidents, eng.context, eng.context.out_of_context(clean).to_numpy(), cfg, inc.id)
        except ModelError as exc:
            print(f"  seed {seed} {inc.id}: skipped ({exc})", file=sys.stderr)
            continue
        oracle = Oracle(data.true_states, data.labels, index, engine.names)
        opt = optimize(engine)
        extra = None
        if stability:
            extra = []
            for s in (43, 44):
                c2 = cfg.model_copy(deep=True)
                c2.simulation.seed = s
                e2 = InterventionEngine.build(clean, graph, roots.incidents, eng.context, eng.context.out_of_context(clean).to_numpy(), c2, inc.id)
                extra.append(optimize(e2))
        ev = evaluate_incident(engine, oracle, f"seed{seed}/{inc.id}", opt, extra)
        ev.root_candidates = [h.root_variable for h in inc.hypotheses[:2]]
        out.append(ev)
        print(f"  seed {seed} {inc.id} {ev.root_candidates}: {ev.status}, selected={ev.selected}, true_met={ev.true_met}, "
              f"oracle_feasible={ev.oracle_feasible} ({ev.seconds}s)", flush=True)
    return out


def to_markdown(evals: list[IncidentEval], summary: dict, title: str, note: str) -> str:
    f = lambda x, d=2: "-" if x is None else f"{x:.{d}f}"  # noqa: E731
    p = lambda x: "-" if x is None else f"{x:.0%}"  # noqa: E731
    sc = summary["status_counts"]
    lines = [f"# {title}", "", note, "", "## Summary", "", "| Metric | Value |", "|---|---|",
             f"| Incidents evaluated | {summary['n_incidents']} (optimal {sc['optimal']}, partial {sc['partial']}, infeasible {sc['infeasible']}) |",
             f"| ...with a real physical deviation / measurement-only artefact (oracle) | {summary['n_real_physical']} / {summary['n_measurement_artefact']} |",
             f"| Measurement artefacts: engine recommended an unnecessary action / took no action | {summary['artefact_unnecessary_action']} / {summary['artefact_no_action']} |",
             f"| Optimization feasibility rate, status optimal (all incidents) | {p(summary['optimization_feasibility_rate'])} |",
             f"| ...real physical problems only | {p(summary['optimal_rate_real_problems'])} |",
             f"| Oracle-feasible rate, real problems (a candidate truly meets every target) | {p(summary['oracle_feasible_rate_real_problems'])} |",
             f"| **Target achievement, status optimal (oracle-verified)** | {p(summary['target_achievement_rate_oracle'])} |",
             f"| False-assurance rate, status optimal (engine says met, oracle says not) | {p(summary['false_assurance_rate'])} |",
             f"| **Target achievement, status partial (reachable targets, oracle-verified)** | {p(summary['partial_reachable_target_achievement_oracle'])} |",
             f"| Partial: mean reduction of the worst true deviation | {p(summary['partial_worst_deviation_reduction'])} |",
             f"| Infeasible claims on real problems confirmed by the oracle | {p(summary['infeasible_claims_confirmed_real'])} |",
             f"| Baseline forecast MAE, 30 steps, % of nominal (engine) | {f(summary['baseline_forecast_mae_pct_30'])} |",
             f"| Baseline forecast MAE, 30 steps, % of nominal (persistence) | {f(summary['persistence_mae_pct_30'])} |",
             f"| Engine vs oracle baseline error, % of nominal (model error) | {f(summary['model_vs_oracle_baseline_pct'])} |",
             f"| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | {f(summary['assumption_gap_pct_30'])} |",
             f"| Intervention effect error, mean abs, % of nominal | {f(summary['effect_abs_error_pct_of_nominal'])} |",
             f"| Intervention effect error, median abs, residual-sigma units | {f(summary['effect_abs_error_z_median'])} |",
             f"| Effect sign accuracy | {p(summary['effect_sign_accuracy'])} |",
             f"| Cost vs restore-all-to-nominal (ratio, both meet target) | {f(summary['cost_vs_restore_all_nominal'])} |",
             f"| Cost vs best-improvement-ignoring-cost (ratio) | {f(summary['cost_vs_best_improvement_ignoring_cost'])} |",
             f"| Restore-all-to-nominal meets target (oracle, real problems) | {p(summary['restore_all_meets_target_rate'])} |",
             f"| Stability: same selected variables across ensemble seeds | {p(summary['stability_same_selection_rate'])} |",
             f"| Stability: cost range across ensemble seeds, % | {f(summary['stability_cost_range_pct'], 1)} |", "",
             "## Per incident", "",
             "| Incident | Root candidates | Status | Selected | Cost | Pred. met | P(met) | Oracle met | Oracle feasible | Real physical problem | Effect err (%nom) | Sign acc |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in evals:
        lines.append(f"| {e.incident_id} | {', '.join(e.root_candidates)} | {e.status} | {', '.join(e.selected) or '-'} | {f(e.selected_cost, 1)} | "
                     f"{e.predicted_met} | {f(e.predicted_probability)} | {e.true_met} | {e.oracle_feasible} | {not e.baseline_true_met} | "
                     f"{f(e.effect_abs_error_pct)} | {p(e.effect_sign_accuracy)} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", default=TUNED_SEEDS)
    ap.add_argument("--n-steps", type=int, default=10000)
    ap.add_argument("--stability", action="store_true", help="also re-run each optimization with other ensemble seeds")
    ap.add_argument("--out-dir", type=Path, default=Path("../evaluation"))
    ap.add_argument("--name", default="intervention")
    ap.add_argument("--offset-mode", choices=["fixed", "adaptive"], default="adaptive",
                    help="fixed = Phase 5 behaviour (single 20-row window); adaptive = Phase 7 (default)")
    ap.add_argument("--note", default="Synthetic data; the true equations are used only for scoring.")
    ap.add_argument("--resummarize", type=Path, default=None, help="re-aggregate a saved *_results.json without re-running")
    args = ap.parse_args(argv)
    cfg = FullConfig()
    cfg.simulation.offset_mode = args.offset_mode
    evals: list[IncidentEval] = []
    if args.resummarize:
        saved = json.loads(args.resummarize.read_text())
        args.seeds = saved["seeds"]
        evals = [IncidentEval.model_validate(x) for x in saved["incidents"]]
    for seed in ([] if args.resummarize else args.seeds):
        print(f"seed {seed}", flush=True)
        evals += evaluate_seed(seed, args.n_steps, args.stability, cfg)
    summary = summarise(evals)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / f"{args.name}_results.json").write_text(json.dumps({"seeds": args.seeds, "summary": summary,
                                                                        "incidents": [e.model_dump() for e in evals]}, indent=2, default=str))
    md = to_markdown(evals, summary, f"Intervention engine evaluation ({args.name})", f"Seeds: {args.seeds}. {args.note}")
    (args.out_dir / f"{args.name}_summary.md").write_text(md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```


## `backend/app/main.py`

```python
"""NeuroRoute FastAPI application entrypoint."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import anomalies, causal, dashboard, datasets, health, interventions, reliability
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging_config import configure_logging
from app.schemas.common import ErrorResponse, RootResponse

settings = get_settings()
configure_logging(debug=settings.debug)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Adaptive AI inference architecture that decides the compute path per input.",
    debug=False,  # never let Starlette render debug tracebacks; we handle errors ourselves
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix=settings.api_v1_prefix)
app.include_router(datasets.router, prefix=settings.api_v1_prefix)
app.include_router(anomalies.router, prefix=settings.api_v1_prefix)
app.include_router(causal.router, prefix=settings.api_v1_prefix)
app.include_router(interventions.router, prefix=settings.api_v1_prefix)
app.include_router(reliability.router, prefix=settings.api_v1_prefix)
app.include_router(dashboard.router, prefix=settings.api_v1_prefix)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    body = ErrorResponse(error=exc.error, message=exc.message, detail=exc.detail, issues=exc.issues)
    return JSONResponse(status_code=exc.status_code, content=body.model_dump())


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    issues = [{"location": ".".join(str(p) for p in e["loc"]), "message": e["msg"], "code": e["type"]}
              for e in exc.errors()]
    body = ErrorResponse(error="validation_error", message="The request is invalid.", issues=issues)
    return JSONResponse(status_code=422, content=body.model_dump())


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    # Only expose the error text outside production when DEBUG is on.
    detail = str(exc) if settings.debug and not settings.is_production else None
    body = ErrorResponse(
        error="internal_server_error",
        message="An unexpected error occurred.",
        detail=detail,
    )
    return JSONResponse(status_code=500, content=body.model_dump())


@app.get("/", response_model=RootResponse, tags=["root"])
def root() -> RootResponse:
    return RootResponse(
        service=settings.app_name,
        version=settings.app_version,
        status="running",
    )
```


## `backend/app/models/orm.py`

```python
"""SQLAlchemy tables (see docs/database_schema.md).

Only dataset metadata lives in SQL for now. Time series stay in files; the
heavy results (quality report, ground truth, scaler) are in the metadata JSON.
"""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(20))  # "synthetic" | "upload"
    status: Mapped[str] = mapped_column(String(20), default="ready")
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    n_rows: Mapped[int] = mapped_column(Integer)
    n_variables: Mapped[int] = mapped_column(Integer)
    n_events: Mapped[int] = mapped_column(Integer, default=0)
    start_ts: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_ts: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    step_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_ground_truth: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    variables: Mapped[list["SystemVariable"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="SystemVariable.id"
    )
    anomaly_runs: Mapped[list["AnomalyRun"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="AnomalyRun.created_at"
    )
    causal_runs: Mapped[list["CausalRun"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="CausalRun.created_at"
    )


class SystemVariable(Base):
    __tablename__ = "system_variables"
    __table_args__ = (UniqueConstraint("dataset_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    unit: Mapped[str] = mapped_column(String(20), default="")
    component: Mapped[str] = mapped_column(String(50), default="")
    min_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    nominal: Mapped[float | None] = mapped_column(Float, nullable=True)
    action_cost: Mapped[float | None] = mapped_column(Float, nullable=True)

    dataset: Mapped[Dataset] = relationship(back_populates="variables")


class AnomalyRun(Base):
    """One execution of the anomaly engine. Result details live in anomalies/{id}.json."""

    __tablename__ = "anomaly_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="completed")
    methods: Mapped[str] = mapped_column(String(200))  # comma separated
    train_steps: Mapped[int] = mapped_column(Integer)
    n_anomalies: Mapped[int] = mapped_column(Integer, default=0)
    has_evaluation: Mapped[bool] = mapped_column(Boolean, default=False)
    config_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    dataset: Mapped[Dataset] = relationship(back_populates="anomaly_runs")


class CausalRun(Base):
    """One execution of causal discovery + root-cause ranking. Details live in causal/{id}.json."""

    __tablename__ = "causal_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    anomaly_run_id: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(20), default="completed")
    n_edges: Mapped[int] = mapped_column(Integer, default=0)
    n_incidents: Mapped[int] = mapped_column(Integer, default=0)
    has_evaluation: Mapped[bool] = mapped_column(Boolean, default=False)
    config_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    dataset: Mapped[Dataset] = relationship(back_populates="causal_runs")


class InterventionScenario(Base):
    """A saved what-if scenario (interventions on one causal run). Details live in interventions/{id}.json."""

    __tablename__ = "intervention_scenarios"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    causal_run_id: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(120))
    incident_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class SimulationRecord(Base):
    """One stored simulation result (what-if, comparison or optimization). Details live in interventions/{id}.json."""

    __tablename__ = "simulation_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    causal_run_id: Mapped[str] = mapped_column(String(32), index=True)
    scenario_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(24), default="completed")
    summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
```


## `backend/app/perf/benchmark.py`

```python
"""Performance benchmark: wall time per pipeline stage, API latency/throughput and memory.

    python -m app.perf.benchmark --seed 42 --n-steps 10000 --out ../evaluation/performance_report.md

Every number in the report is measured by this script on the machine that runs it (the report records the machine).
Synthetic data only. Nothing is estimated.
"""

import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.api import deps
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import discover
from app.causal.rootcause import rank_root_causes
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import run_pipeline
from app.data.storage.files import DatasetStorage
from app.database.session import make_engine, make_session_factory
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.optimizer import optimize
from app.main import app
from app.reliability.sensors import diagnose
from app.services.anomaly_service import AnomalyService
from app.services.causal_service import CausalService
from app.services.dataset_service import DatasetService
from app.services.intervention_service import InterventionService
from app.services.dashboard_service import DashboardService
from app.services.reliability_service import ReliabilityService

API = "/api/v1"


def rss_mb() -> float | None:
    """Current resident set size in MB (Linux /proc, else None)."""
    try:
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except OSError:
        return None
    return None


def peak_rss_mb() -> float | None:
    try:
        import resource
        v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return v / 1024 if sys.platform != "darwin" else v / 1024 / 1024
    except ImportError:  # Windows
        return None


TRACE = False  # pass 1 measures time (no tracemalloc: it slows allocation-heavy code several-fold); pass 2 measures memory


class Stage:
    def __init__(self, rows: list[dict], name: str) -> None:
        self.rows, self.name = rows, name

    def __enter__(self) -> "Stage":
        if TRACE:
            tracemalloc.start()
        self.t = time.perf_counter()
        return self

    def __exit__(self, *exc) -> None:
        dt = time.perf_counter() - self.t
        peak = None
        if TRACE:
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
        self.rows.append({"stage": self.name, "seconds": round(dt, 3),
                          "python_peak_alloc_mb": None if peak is None else round(peak / 1e6, 1),
                          "rss_mb_after": None if rss_mb() is None else round(rss_mb(), 0)})


def stages(seed: int, n_steps: int) -> tuple[list[dict], dict]:
    global TRACE
    TRACE = False
    rows, info = _stages(seed, n_steps)
    TRACE = True
    mem, _ = _stages(seed, n_steps)
    TRACE = False
    for r, m in zip(rows, mem):
        r["python_peak_alloc_mb"] = m["python_peak_alloc_mb"]
    return rows, info


def _stages(seed: int, n_steps: int) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    with Stage(rows, "data generation + processing (validate, clean, features)"):
        data = generate(GeneratorConfig(seed=seed, n_steps=n_steps))
        clean = run_pipeline(data.metrics_raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS).clean
    with Stage(rows, "anomaly detection: fit baseline"):
        eng = AnomalyEngine(AnomalyConfig(seed=seed))
        eng.fit(clean)
    with Stage(rows, "anomaly detection: detect (3 methods)"):
        run = eng.run(clean, None)
    guard = np.asarray(run.guard)
    ccfg = CausalConfig(n_bootstrap=20)
    index = pd.DatetimeIndex(clean.index)
    mask = baseline_mask(index, run.report.anomalies, guard, ccfg.baseline_pad_steps)
    with Stage(rows, "causal discovery (20 bootstrap resamples)"):
        graph = discover(clean, mask, ccfg)
    with Stage(rows, "root-cause ranking"):
        roots = rank_root_causes(clean, graph, run.report.anomalies, mask, ccfg)
    inc = next(i for i in roots.incidents if i.kind == "failure")
    cfg = FullConfig()
    with Stage(rows, "structural model fit + anchor (30-member bootstrap)"):
        ie = InterventionEngine.build(clean, graph, roots.incidents, eng.context, eng.context.out_of_context(clean).to_numpy(), cfg, inc.id)
    with Stage(rows, "simulation: baseline (point + 30-member ensemble)"):
        ie.baseline()
    spec = None
    with Stage(rows, "simulation: one what-if (point + ensemble)"):
        from app.intervention.interventions import InterventionSpec
        spec = InterventionSpec(variable="coolant_flow_lpm", value=min(ie.current["coolant_flow_lpm"] + 10, 60))
        ie.evaluate(ie.resolve([spec], effects=False), ensemble=True)
    with Stage(rows, "optimization (full search)"):
        res = optimize(ie)
    with Stage(rows, "sensor diagnostics"):
        diagnose(clean, eng.context, graph, guard=guard)
    info = {"n_rows": len(clean), "incident": inc.id, "optimizer_status": res.status, "n_evaluations": res.n_evaluated}
    return rows, info


def latency(fn, n: int) -> dict:
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        r = fn()
        ts.append(time.perf_counter() - t)
        assert r.status_code < 400, r.text[:200]
    ts.sort()
    p95 = ts[min(len(ts) - 1, int(np.ceil(0.95 * len(ts))) - 1)]
    return {"n": n, "mean_ms": round(1000 * statistics.mean(ts), 1), "p95_ms": round(1000 * p95, 1), "max_ms": round(1000 * ts[-1], 1),
            "throughput_rps": round(n / sum(ts), 1)}


def api_bench(seed: int, n_steps: int, n_get: int) -> list[dict]:
    root = Path(tempfile.mkdtemp())
    sess = make_session_factory(make_engine("sqlite://"))
    ds = DatasetService(DatasetStorage(root), sess)
    an = AnomalyService(ds)
    ca = CausalService(an)
    iv = InterventionService(ca)
    rs = ReliabilityService(iv)
    app.dependency_overrides.update({deps.get_dataset_service: lambda: ds, deps.get_anomaly_service: lambda: an,
                                    deps.get_causal_service: lambda: ca, deps.get_intervention_service: lambda: iv,
                                    deps.get_reliability_service: lambda: rs, deps.get_dashboard_service: lambda: DashboardService(rs)})
    out: list[dict] = []
    try:
        c = TestClient(app)
        t = time.perf_counter()
        r = c.post(f"{API}/datasets/generate", json={"seed": seed, "n_steps": n_steps})
        d = r.json()["id"]
        out.append({"endpoint": "POST /datasets/generate", "cold_s": round(time.perf_counter() - t, 2)})
        t = time.perf_counter()
        c.post(f"{API}/datasets/{d}/anomaly-runs", json={})
        out.append({"endpoint": "POST /datasets/{id}/anomaly-runs", "cold_s": round(time.perf_counter() - t, 2)})
        t = time.perf_counter()
        run = c.post(f"{API}/datasets/{d}/causal-runs", json={"evaluate": False}).json()["run_id"]
        out.append({"endpoint": "POST /datasets/{id}/causal-runs", "cold_s": round(time.perf_counter() - t, 2)})
        inc = next(i["id"] for i in c.get(f"{API}/causal-runs/{run}/root-causes").json()["items"] if i["kind"] == "failure")
        body = {"incident_id": inc}
        t = time.perf_counter()
        c.post(f"{API}/causal-runs/{run}/optimizations", json=body)
        out.append({"endpoint": "POST /causal-runs/{id}/optimizations (first call: engine build + search; repeats served from the engine cache)", "cold_s": round(time.perf_counter() - t, 2)})
        out[-1].update(latency(lambda: c.post(f"{API}/causal-runs/{run}/optimizations", json=body), 3))
        out.append({"endpoint": "POST /causal-runs/{id}/comparisons", **latency(
            lambda: c.post(f"{API}/causal-runs/{run}/comparisons",
                           json={"incident_id": inc, "scenarios": [{"name": "A", "interventions": [{"variable": "coolant_flow_lpm", "value": 40}]}]}), 3)})
        t = time.perf_counter()
        c.post(f"{API}/causal-runs/{run}/reliability/recommendation", json=body)
        out.append({"endpoint": "POST /causal-runs/{id}/reliability/recommendation (first call, after the optimization above)", "cold_s": round(time.perf_counter() - t, 2)})
        out[-1].update(latency(lambda: c.post(f"{API}/causal-runs/{run}/reliability/recommendation", json=body), 3))
        for name, fn in [("GET /causal-runs/{id}/reliability", lambda: c.get(f"{API}/causal-runs/{run}/reliability")),
                         ("GET /causal-runs/{id}/sensor-diagnostics", lambda: c.get(f"{API}/causal-runs/{run}/sensor-diagnostics")),
                         ("GET /causal-runs/{id}/dashboard (optimization memoised)", lambda: c.get(f"{API}/causal-runs/{run}/dashboard", params={"incident_id": inc, "include_optimization": "true"})),
                         ("GET /causal-runs/{id}/graph", lambda: c.get(f"{API}/causal-runs/{run}/graph")),
                         ("GET /causal-runs/{id}/root-causes", lambda: c.get(f"{API}/causal-runs/{run}/root-causes")),
                         ("GET /causal-runs/{id}/simulations (DB query)", lambda: c.get(f"{API}/causal-runs/{run}/simulations")),
                         ("GET /datasets (DB query)", lambda: c.get(f"{API}/datasets")),
                         ("GET /health", lambda: c.get(f"{API}/health"))]:
            out.append({"endpoint": name, **latency(fn, n_get)})
        failures = 0
        for ep in ("/health", f"/causal-runs/{run}/graph", f"/causal-runs/{run}/reliability"):
            for _ in range(10):
                failures += int(c.get(API + ep).status_code >= 400)
        out.append({"endpoint": "API failure rate over 30 GETs", "failures": failures, "n": 30})
    finally:
        app.dependency_overrides.clear()
    return out


def to_markdown(seed: int, n_steps: int, rows: list[dict], info: dict, api: list[dict], note: str) -> str:
    L = ["# Performance report", "", note, "",
         "## Environment", "", f"- Python {platform.python_version()} on {platform.platform()}, {os.cpu_count()} CPU(s)",
         f"- numpy {np.__version__}, pandas {pd.__version__}",
         f"- Dataset: synthetic, seed {seed}, {info['n_rows']} rows; incident benchmarked: {info['incident']}; optimizer status "
         f"`{info['optimizer_status']}` after {info['n_evaluations']} simulations",
         f"- Process peak RSS at the end: {peak_rss_mb() and round(peak_rss_mb())} MB (Linux `ru_maxrss`; None on Windows)", "",
         "## Stage timings (single run, wall clock)", "",
         "| Stage | Seconds (no tracing) | Peak Python allocation (MB, separate traced pass) | RSS after (MB) |", "|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['stage']} | {r['seconds']} | {r['python_peak_alloc_mb']} | {r['rss_mb_after']} |")
    L += ["", "Timings and memory come from two separate passes of the same code, because tracemalloc slows allocation-heavy stages several-fold.", "",
          "## API latency and throughput (in-process TestClient, no network)", "",
          "| Endpoint | Cold (s) | n | Mean (ms) | P95 (ms) | Max (ms) | Throughput (req/s) |", "|---|---|---|---|---|---|---|"]
    for a in api:
        if "failures" in a:
            L.append(f"| {a['endpoint']} | | {a['n']} | | | | failures: {a['failures']} |")
        else:
            L.append(f"| {a['endpoint']} | {a.get('cold_s', '')} | {a.get('n', '')} | {a.get('mean_ms', '')} | {a.get('p95_ms', '')} | "
                     f"{a.get('max_ms', '')} | {a.get('throughput_rps', '')} |")
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n-steps", type=int, default=10000)
    ap.add_argument("--get-repeats", type=int, default=30)
    ap.add_argument("--out", type=Path, default=Path("../evaluation/performance_report.md"))
    ap.add_argument("--note", default="Measured by `python -m app.perf.benchmark` on synthetic data.")
    args = ap.parse_args(argv)
    rows, info = stages(args.seed, args.n_steps)
    api = api_bench(args.seed, args.n_steps, args.get_repeats)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    md = to_markdown(args.seed, args.n_steps, rows, info, api, args.note)
    args.out.write_text(md)
    args.out.with_suffix(".json").write_text(json.dumps({"stages": rows, "api": api, "info": info}, indent=2))
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```


## `backend/app/reliability/__init__.py`

```python
"""Reliability layer: sensor/data-quality diagnostics and the confidence engine (Phase 6).

Nothing here uses ground-truth labels or true structural equations; those stay in the evaluation modules.
"""
```


## `backend/app/reliability/confidence.py`

```python
"""Confidence and reliability engine.

Five separate assessments, each built only from *measured* signals (no hand-typed percentages):

  data_quality           missing/frozen/spike share on the involved sensors, history length
  anomaly_detection      detector agreement, excess over threshold, persistence, residual calibration on held-out normal rows
  causal_structure       bootstrap stability, supported-vs-tentative share, direction and lag stability of the edges on the
                         incident subgraph
  root_cause             score margin to the runner-up, temporal consistency, mechanism-shift size, share of the incident
                         explained, sensor-ambiguity of the root variable
  intervention_prediction  ensemble agreement, extrapolation, backtest skill of the structural model, tentative edges
  optimization           status, robust margin, runner-up gap (and optionally stability across ensemble seeds)

Each signal is mapped to [0, 1] by a documented piecewise-linear ramp between a "poor" and a "good" anchor (anchors are
conventions in ``ReliabilityConfig``). A component's score is the geometric mean of its signals, so one very weak signal
drags it down. Hard *caps* (e.g. a single detector, an unclassifiable sensor shift, extrapolation) limit the level
regardless of the score. The overall level is the WEAKEST component: a chain is as reliable as its weakest link.

Scores are an evidence index, not probabilities. Whether higher levels really go with higher success rates is measured
separately in the Phase 9 calibration evaluation. Causal statements are always hypotheses under stated assumptions.
"""

from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from app.anomaly.results import AnomalyReport
from app.causal.graph import CausalEdge, CausalGraph
from app.causal.rootcause import Incident
from app.reliability.sensors import PropagationCheck, SensorDiagnostics

Level = Literal["high", "medium", "low", "insufficient"]
ORDER = {"insufficient": 0, "low": 1, "medium": 2, "high": 3}

CAUSAL_STATEMENT = ("Root causes and effects are hypotheses consistent with the data under the causal assumptions "
                    "(no hidden confounders, approximately linear and stable mechanisms). They are not proven causation.")


class ReliabilityConfig(BaseModel):
    high_at: float = Field(0.75, description="Component score for level 'high'.")
    medium_at: float = Field(0.5, description="Component score for level 'medium'.")
    min_baseline_rows: int = Field(500, description="Below this, causal evidence is called insufficient.")
    min_edge_confidence: float = Field(0.6, description="Edges below this bootstrap frequency are 'unstable'.")
    excess_poor: float = 1.0
    excess_good: float = 4.0
    persistence_poor: int = 5
    persistence_good: int = 60
    calibration_exceed_poor: float = 20.0
    calibration_exceed_good: float = 3.0
    margin_poor: float = 0.0
    margin_good: float = 0.3
    backtest_poor: float = 0.0
    backtest_good: float = 0.5
    backtest_anchors: int = 4
    backtest_horizon: int = 30


class Signal(BaseModel):
    name: str
    value: float | None
    score: float = Field(description="0 (poor) .. 1 (good) after the documented mapping.")
    basis: str


class Component(BaseModel):
    component: str
    level: Level
    score: float
    signals: list[Signal]
    caps: list[str] = []
    warnings: list[str] = []
    insufficient_evidence: bool = False
    covers: str


class RunReliability(BaseModel):
    incident_id: str | None
    overall: Level
    limiting_component: str
    components: dict[str, Component]
    warnings: list[str]
    causal_statement: str = CAUSAL_STATEMENT
    method_note: str = ("Evidence index from measured signals; weakest-link combination. Not a probability; see the calibration "
                        "evaluation for how levels relate to observed success.")


# ------------------------------------------------------------------------------------------------- helpers
def ramp(x: float | None, poor: float, good: float) -> float:
    if x is None or not np.isfinite(x):
        return 0.0
    if good == poor:
        return 1.0
    return float(np.clip((x - poor) / (good - poor), 0.0, 1.0))


def _sig(name: str, value: float | None, poor: float, good: float, basis: str) -> Signal:
    return Signal(name=name, value=None if value is None else round(float(value), 4), score=round(ramp(value, poor, good), 3), basis=basis)


def _component(name: str, signals: list[Signal], cfg: ReliabilityConfig, covers: str, caps: list[tuple[Level, str]] | None = None,
               warnings: list[str] | None = None, insufficient: bool = False) -> Component:
    if insufficient or not signals:
        return Component(component=name, level="insufficient", score=0.0, signals=signals, caps=[c for _, c in caps or []],
                         warnings=warnings or [], insufficient_evidence=True, covers=covers)
    score = float(np.exp(np.mean(np.log(np.clip([s.score for s in signals], 0.02, 1.0)))))
    level: Level = "high" if score >= cfg.high_at else "medium" if score >= cfg.medium_at else "low"
    for cap, _ in caps or []:
        if ORDER[cap] < ORDER[level]:
            level = cap
    return Component(component=name, level=level, score=round(score, 3), signals=signals, caps=[c for _, c in caps or []],
                     warnings=warnings or [], covers=covers)


def _overlap(start: str, end: str, a: pd.Timestamp, b: pd.Timestamp) -> bool:
    return pd.Timestamp(start) <= b and pd.Timestamp(end) >= a


# ------------------------------------------------------------------------------------------------- run level
def assess_run(*, incident: Incident | None, graph: CausalGraph, anomalies: AnomalyReport, sensors: SensorDiagnostics,
               frame: pd.DataFrame, context, guard: np.ndarray | None, cfg: ReliabilityConfig | None = None) -> RunReliability:
    cfg = cfg or ReliabilityConfig()
    comps: dict[str, Component] = {}
    warnings: list[str] = []
    if incident is None:
        comp = _component("data_quality", [], cfg, "No failure incident in this run.", insufficient=True,
                          warnings=["No incident to assess."])
        return RunReliability(incident_id=None, overall="insufficient", limiting_component="data_quality",
                              components={"data_quality": comp}, warnings=["No failure incident in this run."])
    a, b = pd.Timestamp(incident.start), pd.Timestamp(incident.end)
    involved = list(dict.fromkeys(incident.anomalous_variables + [h.root_variable for h in incident.hypotheses[:1]]))
    comps["data_quality"] = _data_quality(involved, a, b, graph, sensors, cfg)
    comps["anomaly_detection"] = _anomaly(incident, a, b, anomalies, frame, context, guard, cfg)
    comps["causal_structure"] = _causal(involved, graph, cfg)
    comps["root_cause"] = _root_cause(incident, a, b, sensors, cfg)
    for c in comps.values():
        warnings += c.warnings
    worst = min(comps.values(), key=lambda c: (ORDER[c.level], c.score))
    return RunReliability(incident_id=incident.id, overall=worst.level, limiting_component=worst.component, components=comps,
                          warnings=list(dict.fromkeys(warnings)))


def _data_quality(involved: list[str], a, b, graph: CausalGraph, sensors: SensorDiagnostics, cfg: ReliabilityConfig) -> Component:
    q = {v.variable: v for v in sensors.variables}
    rel = [q[v].reliability for v in involved if v in q]
    miss = [q[v].missing_fraction for v in involved if v in q]
    in_window = [f for f in sensors.flags if f.variable in involved and f.kind in ("frozen_or_filled", "spike", "missing")
                 and _overlap(f.start, f.end, a, b)]
    sigs = [
        _sig("min_sensor_reliability", min(rel) if rel else None, 0.8, 1.0, "1 - share of rows with frozen/missing/spike problems; worst involved sensor"),
        _sig("max_missing_fraction", 1 - max(miss) if miss else None, 0.9, 1.0, "1 - largest raw missing share among involved sensors"),
        _sig("history_rows", graph.n_baseline_rows, cfg.min_baseline_rows / 2, cfg.min_baseline_rows * 4, "clean baseline rows used for discovery"),
    ]
    warns, caps = [], []
    for f in in_window:
        warns.append(f"{f.variable}: {f.kind.replace('_', ' ')} during the incident ({f.evidence})")
        caps.append(("low", f"{f.variable} data problem inside the incident window"))
    insuff = graph.n_baseline_rows < cfg.min_baseline_rows
    if insuff:
        warns.append(f"Only {graph.n_baseline_rows} clean baseline rows (< {cfg.min_baseline_rows}): evidence is insufficient.")
    return _component("data_quality", sigs, cfg, "Whether the involved readings can be taken at face value.", caps, warns, insuff)


def _anomaly(incident: Incident, a, b, report: AnomalyReport, frame: pd.DataFrame, context, guard, cfg: ReliabilityConfig) -> Component:
    inc = [x for x in report.anomalies if x.variable in incident.anomalous_variables + ["multivariate"]
           and pd.Timestamp(x.onset_at) <= b and pd.Timestamp(x.end_at) >= a]
    methods = {x.method for x in inc}
    n_methods = len(report.methods)
    excess = max((x.score / x.threshold for x in inc if x.threshold > 0), default=None)
    duration = max((x.duration_steps for x in inc), default=0)
    exceed = _calibration_exceedance(frame, context, guard, report, incident.anomalous_variables)
    sigs = [
        _sig("detector_agreement", len(methods) / max(n_methods, 1), 1 / max(n_methods, 1) - 1e-9, 1.0,
             f"{len(methods)} of {n_methods} detection methods alarmed on this incident"),
        _sig("excess_over_threshold", excess, cfg.excess_poor, cfg.excess_good, "peak score / alarm threshold"),
        _sig("persistence_steps", duration, cfg.persistence_poor, cfg.persistence_good, "longest alarm episode (steps)"),
        _sig("calibration_exceedance_ratio", None if exceed is None else exceed, cfg.calibration_exceed_poor,
             cfg.calibration_exceed_good, "held-out normal rows: observed share of |z|>3 divided by the Gaussian expectation (0.27 %)"),
    ]
    warns, caps = [], []
    if len(methods) <= 1 and n_methods > 1:
        caps.append(("medium", "only one detection method alarmed"))
        warns.append("Only one anomaly detector confirmed this incident.")
    if exceed is not None and exceed > cfg.calibration_exceed_poor:
        warns.append(f"Residuals have heavy tails on held-out normal data ({exceed:.0f}x the Gaussian exceedance): alarm thresholds are less reliable.")
    if not inc:
        return _component("anomaly_detection", [], cfg, "Whether the anomaly signal itself is trustworthy.", insufficient=True,
                          warnings=["No detector alarm overlaps this incident."])
    return _component("anomaly_detection", sigs, cfg, "Whether the anomaly signal itself is trustworthy (not whether the cause is right).",
                      caps, warns)


def _calibration_exceedance(frame, context, guard, report: AnomalyReport, variables: list[str]) -> float | None:
    """|z|>3 share on the held-out calibration slice of the training window, relative to the Gaussian expectation."""
    if context is None:
        return None
    t = report.train_steps
    lo = int((1 - getattr(context, "calibration_fraction", 0.4)) * t)
    cols = [v for v in variables if v in getattr(context, "columns_", [])]
    if not cols or t - lo < 30:
        return None
    _, z = context.residual_z(frame[context.columns_].iloc[: t])
    seg = z[cols].iloc[lo:t].to_numpy(dtype=float)
    seg = seg[np.isfinite(seg)]
    if seg.size < 100:
        return None
    return float((np.abs(seg) > 3).mean() / 0.0027)


def _incident_edges(involved: list[str], graph: CausalGraph) -> list[CausalEdge]:
    s = set(involved)
    return [e for e in graph.edges if e.source in s and e.target in s]


def _causal(involved: list[str], graph: CausalGraph, cfg: ReliabilityConfig) -> Component:
    edges = _incident_edges(involved, graph)
    if not edges:
        return _component("causal_structure", [], cfg, "Stability of the discovered cause-effect links.", insufficient=True,
                          warnings=["No discovered edge connects the incident variables; no causal pathway can be assessed."])
    conf = [e.confidence for e in edges]
    sigs = [
        _sig("min_edge_bootstrap_frequency", min(conf), 0.3, 0.9, "least stable edge among the incident variables"),
        _sig("mean_edge_bootstrap_frequency", float(np.mean(conf)), 0.5, 0.95, "mean bootstrap frequency of those edges"),
        _sig("supported_share", float(np.mean([e.status == "supported" for e in edges])), 0.3, 1.0, "share of edges marked supported (not tentative)"),
        _sig("directed_share", float(np.mean([e.direction == "directed" for e in edges])), 0.3, 1.0, "share with a resolved direction"),
        _sig("mean_lag_stability", float(np.mean([e.lag_confidence for e in edges])), 0.4, 0.9, "bootstrap frequency of the same lag"),
    ]
    unstable = [e for e in edges if e.confidence < cfg.min_edge_confidence]
    warns = [f"Unstable relationship {e.source} -> {e.target} (appeared in {e.confidence:.0%} of resamples)." for e in unstable]
    undirected = [e for e in edges if e.direction != "directed"]
    warns += [f"Direction of {e.source} - {e.target} is unresolved." for e in undirected]
    caps: list[tuple[Level, str]] = [("medium", "at least one unstable edge")] if unstable else []
    insuff = graph.n_baseline_rows < cfg.min_baseline_rows
    return _component("causal_structure", sigs, cfg, "Stability of the discovered cause-effect links (structure only).", caps, warns, insuff)


def _root_cause(incident: Incident, a, b, sensors: SensorDiagnostics, cfg: ReliabilityConfig) -> Component:
    hyps = incident.hypotheses
    if not hyps:
        return _component("root_cause", [], cfg, "Confidence in the top root-cause hypothesis.", insufficient=True,
                          warnings=["No root-cause hypothesis was produced for this incident."])
    top = hyps[0]
    margin = (top.score - hyps[1].score) / top.score if len(hyps) > 1 and top.score > 0 else 1.0
    temporal = [d.temporally_consistent for d in top.downstream if d.temporally_consistent is not None]
    covered = {top.root_variable} | {d.variable for d in top.downstream}
    share = len(covered & set(incident.anomalous_variables)) / max(len(incident.anomalous_variables), 1)
    sigs = [
        _sig("score_margin_to_runner_up", margin, cfg.margin_poor, cfg.margin_good, "(top - second) / top hypothesis score"),
        _sig("phase4_hypothesis_confidence", top.confidence, 0.3, 0.9, "confidence reported by the root-cause ranking"),
        _sig("temporal_consistency", float(np.mean(temporal)) if temporal else None, 0.3, 1.0, "downstream effects that start after the root onset"),
        _sig("mechanism_shift_z", abs(top.mechanism_shift_z) if top.mechanism_shift_z is not None else None, 2.0, 6.0,
             "size of the shift of the root variable's own mechanism"),
        _sig("incident_explained_share", share, 0.3, 1.0, "share of the anomalous variables reached by the hypothesis"),
    ]
    warns = [CAUSAL_STATEMENT]
    caps: list[tuple[Level, str]] = []
    amb = [p for p in sensors.propagation if p.variable == top.root_variable and _overlap(p.start, p.end, a, b)]
    for p in amb:
        if p.verdict in ("ambiguous_leaf", "inconsistent_with_physical"):
            caps.append(("low", f"{top.root_variable}: {p.verdict}"))
            warns.append(f"{top.root_variable}: {p.explanation}")
    if len(hyps) > 1 and margin < 0.1:
        warns.append(f"{hyps[1].root_variable} is almost as likely a cause as {top.root_variable}; the ranking does not separate them.")
        caps.append(("medium", "runner-up hypothesis within 10 % of the top score"))
    return _component("root_cause", sigs, cfg, "Confidence that the top-ranked variable is the origin (a hypothesis, not a proof).", caps, warns)
```


## `backend/app/reliability/recommendation.py`

```python
"""Confidence in intervention predictions and in the optimizer's recommendation (needs the intervention engine)."""

import logging
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.intervention.engine import InterventionEngine
from app.intervention.model import ModelError
from app.intervention.optimizer import OptimizationResult
from app.intervention.results import ScenarioOutcome
from app.reliability.confidence import (CAUSAL_STATEMENT, ORDER, Component, Level, ReliabilityConfig, RunReliability, Signal,
                                         _component, _sig)

logger = logging.getLogger(__name__)
STATUS_SCORE = {"optimal": 1.0, "no_intervention_needed": 1.0, "partial": 0.3, "infeasible": 0.0}


class Backtest(BaseModel):
    n_anchors: int
    horizon: int
    model_mae_z: float | None
    persistence_mae_z: float | None
    skill: float | None
    note: str


class RecommendationReliability(BaseModel):
    overall: Level
    limiting_component: str
    run: RunReliability
    intervention_prediction: Component
    optimization: Component | None
    backtest: Backtest
    warnings: list[str]
    causal_statement: str = CAUSAL_STATEMENT


def backtest(engine: InterventionEngine, incidents: list, cfg: ReliabilityConfig) -> Backtest:
    """Free-run forecasts from earlier anchors in normal operation vs the observed future (and vs persistence).

    Coefficients were fitted on rows up to the final anchor, so this is an IN-SAMPLE check of the structure: the state
    and the hidden offsets at each earlier anchor use only data before that anchor. It detects a model that cannot even
    reproduce normal behaviour; it is not an out-of-sample guarantee.
    """
    frame, sc, H = engine.frame, engine.cfg.simulation, cfg.backtest_horizon
    index = pd.DatetimeIndex(frame.index)
    bad = np.zeros(len(frame), dtype=bool)
    for inc in incidents:
        lo, hi = int(index.searchsorted(pd.Timestamp(inc.start))), int(index.searchsorted(pd.Timestamp(inc.end)))
        bad[max(lo - 150, 0): hi + 150] = True
    first = sc.offset_window + engine.model.max_lag + 20
    last = engine.anchor_row - H - 1
    cand = [r for r in range(first, last, 25) if not bad[max(r - 50, 0): r + H + 1].any()]
    if len(cand) < cfg.backtest_anchors:
        return Backtest(n_anchors=len(cand), horizon=H, model_mae_z=None, persistence_mae_z=None, skill=None,
                        note="Too few quiet anchors before the incident for a backtest.")
    pick = [cand[int(i)] for i in np.linspace(0, len(cand) - 1, cfg.backtest_anchors)]
    cols = [engine.names.index(t) for t in engine.targets]
    scale = np.array([max(engine.model.equations[t].sigma, 1e-9) for t in engine.targets])
    m_err, p_err = [], []
    for r in pick:
        try:
            state = engine.model.anchor(frame, r, sc)
        except ModelError:
            continue
        traj = engine.model.simulate(state, [], H, ensemble=False).values[0][:, cols]
        actual = frame[engine.targets].iloc[r + 1: r + 1 + H].to_numpy(dtype=float)
        if actual.shape[0] < H or np.isnan(actual).any():
            continue
        last_obs = frame[engine.targets].iloc[r].to_numpy(dtype=float)
        m_err.append(np.mean(np.abs(traj - actual) / scale))
        p_err.append(np.mean(np.abs(last_obs[None] - actual) / scale))
    if not m_err:
        return Backtest(n_anchors=0, horizon=H, model_mae_z=None, persistence_mae_z=None, skill=None, note="No usable anchors.")
    m, p = float(np.mean(m_err)), float(np.mean(p_err))
    return Backtest(n_anchors=len(m_err), horizon=H, model_mae_z=round(m, 3), persistence_mae_z=round(p, 3),
                    skill=round(1 - m / max(p, 1e-9), 3),
                    note="In-sample structure check (coefficients fitted on these rows; states use only earlier data). "
                         "MAE in units of the equation residual sigma.")


def assess_intervention(engine: InterventionEngine, outcome: ScenarioOutcome, base: ScenarioOutcome, bt: Backtest,
                        cfg: ReliabilityConfig) -> Component:
    p = outcome.target_probability
    r_out = max(outcome.extrapolation.values(), default=0.0)
    r_base = max(base.extrapolation.values(), default=0.0)
    rel_extrap = r_out / max(r_base, 1.0)
    sigs = [
        _sig("decision_certainty", None if p is None else abs(2 * p - 1), 0.2, 0.9,
             "|2p-1| with p = share of bootstrap models in which the targets are met (0 = coin flip)"),
        _sig("extrapolation_vs_no_action", rel_extrap, 2.0, 1.0,
             "distance of simulated states from the training data, relative to the no-action forecast (<=1: the option moves "
             "towards the data; a fault state itself is usually outside the normal training range)"),
        _sig("backtest_skill", bt.skill, cfg.backtest_poor, cfg.backtest_good, f"1 - MAE(model)/MAE(persistence) over {bt.n_anchors} quiet anchors"),
        _sig("tentative_edge_share", 1 - float(np.mean([e["status"] != "supported" for e in engine.model.used_edges]))
             if engine.model.used_edges else None, 0.3, 1.0, "share of model edges that are 'supported'"),
    ]
    if outcome.kind != "baseline":
        b = base.targets
        better = [t.z_end <= bt_.z_end for t, bt_ in zip(outcome.targets, b)]
        sigs.append(_sig("effect_direction_consistent", float(np.mean(better)) if better else None, 0.3, 1.0,
                         "targets whose end deviation is lower than in the no-action forecast"))
    caps: list[tuple[Level, str]] = []
    warns: list[str] = []
    if outcome.extrapolation_flag:
        warns.append("Simulated states lie outside the normal training range (expected while the system is in a fault state); "
                     "treat the numbers as extrapolation.")
    if rel_extrap > 2.0:
        caps.append(("low", "the option pushes the system further outside the training data than doing nothing"))
    sus = [t for t in engine.suspects if t in engine.targets]
    if sus:
        caps.append(("low", "target deviation may be a measurement fault"))
        warns.append(f"{', '.join(sus)}: deviation could be a sensor fault; the predicted benefit would not be physical in that case.")
    if bt.skill is not None and bt.skill < 0:
        caps.append(("low", "model forecasts quiet periods worse than persistence"))
        warns.append("The structural model does not beat persistence on quiet historical periods.")
    if any(e["status"] != "supported" for e in engine.model.used_edges):
        caps.append(("medium", "tentative edges are part of the model"))
    warns += [w for w in outcome.warnings if w not in warns]
    return _component("intervention_prediction", sigs, cfg,
                      "Parameter uncertainty and fit quality of the structural simulation; not hidden confounders or model misspecification.",
                      caps, warns)


def assess_optimization(result: OptimizationResult, engine: InterventionEngine, cfg: ReliabilityConfig,
                        stability: float | None = None) -> Component:
    sel = result.selected
    sigs = [_sig("status", STATUS_SCORE[result.status], 0.0, 1.0, f"optimizer status '{result.status}'")]
    caps: list[tuple[Level, str]] = []
    warns: list[str] = []
    if sel is not None:
        sigs.append(_sig("robust_probability", sel.target_probability, engine.cfg.target.min_target_probability, 1.0,
                         "share of bootstrap models in which the selected option meets the target"))
        # NOT scored: the margin to the target and the gap to the runner-up. The optimizer returns the smallest effective option,
        # so both sit near zero by construction; scoring them made every optimal recommendation 'low' (Phase 9, round 1).
    if stability is not None:
        sigs.append(_sig("selection_stability", stability, 0.5, 1.0, "share of ensemble seeds that select the same interventions at similar cost"))
    if result.status == "partial":
        caps.append(("medium", "targets not jointly reachable"))
        warns.append("Not every target can be reached with the allowed actions: the recommendation is partial by construction. "
                     "Reachable targets were usually met in synthetic evaluation (evaluation/comparison_report.md), "
                     "but the unreachable ones stay unmet.")
    elif result.status == "infeasible":
        caps.append(("low", "no feasible intervention"))
    if sel is not None and sel.warnings:
        caps.append(("low", "compensating or measurement-suspect option"))
    return _component("optimization", sigs, cfg, "Whether the selected option is robustly the smallest effective one under the model.",
                      caps, warns)


def combine(run: RunReliability, interv: Component, opt: Component | None, bt: Backtest) -> RecommendationReliability:
    parts = {**run.components, "intervention_prediction": interv}
    if opt is not None:
        parts["optimization"] = opt
    worst = min(parts.values(), key=lambda c: (ORDER[c.level], c.score))
    warns = list(dict.fromkeys(run.warnings + interv.warnings + (opt.warnings if opt else [])))
    return RecommendationReliability(overall=worst.level, limiting_component=worst.component, run=run, intervention_prediction=interv,
                                     optimization=opt, backtest=bt, warnings=warns)
```


## `backend/app/reliability/sensors.py`

```python
"""Sensor / data-quality diagnostics: can a deviation be trusted as a *physical* change?

Detected per variable (all causal, observed data only):
  frozen / disconnected   exactly equal consecutive readings in a variable that normally never repeats exactly
                          (a forward-filled gap looks the same, so the kind is reported as ``frozen_or_filled``)
  spike                   isolated reading that jumps away and comes straight back
  level_shift / drift     sustained deviation from the operating-context expectation (fast vs gradual onset)
  missing                 share of missing values reported by ingestion (``raw_missing``)

A level shift or drift can be a real physical change OR a biased/drifting sensor. The only evidence available
without a second sensor is **propagation**: a physical change in v must reach the variables that v causes in the
discovered graph; a measurement fault stays in v. ``propagation`` records that check. For a variable with no
(reliable) children the question cannot be answered from this data, and the verdict says so (``ambiguous_leaf``).
This reduces, but does not remove, the confusion between sensor faults and physical faults.
"""

from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from app.anomaly.context import ContextModel, robust_scale
from app.causal.graph import CausalGraph
from app.data.variables import VARIABLE_BY_NAME

Kind = Literal["frozen_or_filled", "spike", "level_shift", "drift", "missing"]
Verdict = Literal["corroborated_physical", "inconsistent_with_physical", "ambiguous_leaf", "weakly_corroborated", "not_testable"]


class SensorConfig(BaseModel):
    frozen_min_steps: int = Field(8, ge=3, description="Equal consecutive readings that count as frozen.")
    natural_repeat_limit: float = Field(0.2, description="Variables repeating exactly more often than this in the training "
                                        "window are piecewise constant by nature and are not tested for freezing.")
    train_fraction: float = Field(0.1, description="Leading share of rows used as the 'normal' reference.")
    spike_sigma: float = Field(10.0, description="Jump size in robust sigmas of the first difference.")
    shift_window: int = Field(30, ge=5)
    shift_z: float = Field(3.0, description="Rolling mean residual z that opens a shift episode.")
    min_episode_steps: int = Field(40, ge=5)
    fast_onset_steps: int = Field(20, description="Onset (20%->80% of the final level) faster than this is a level shift.")
    child_min_confidence: float = Field(0.4, description="Only edges at least this stable are used as propagation evidence.")
    child_response_z: float = Field(1.5, description="A child 'responds' if its mean z moves this far in the expected direction.")
    missing_warn_fraction: float = Field(0.02, description="Missing share above which a variable is flagged.")
    gap_min_steps: int = Field(8, ge=2, description="Consecutive NaN steps left after cleaning that raise a gap flag.")


class SensorFlag(BaseModel):
    variable: str
    kind: Kind
    start: str
    end: str
    n_steps: int
    magnitude: float | None = Field(None, description="Level in sigma for shifts/spikes; share for missing.")
    evidence: str


class ChildResponse(BaseModel):
    child: str
    lag: int
    edge_sign: str
    edge_confidence: float
    mean_z_in_window: float
    expected_direction: int
    responded: bool


class PropagationCheck(BaseModel):
    variable: str
    kind: Kind
    start: str
    end: str
    shift_z: float
    children: list[ChildResponse]
    verdict: Verdict
    explanation: str


class VariableQuality(BaseModel):
    variable: str
    missing_fraction: float
    frozen_steps: int
    n_spikes: int
    spikes_corrected: int = Field(0, description="Spikes already replaced by ingestion before this analysis (not visible in the cleaned data).")
    reliability: float = Field(description="1 - share of rows affected by frozen/missing/spike problems (0-1).")
    flags: int


class SensorDiagnostics(BaseModel):
    variables: list[VariableQuality]
    flags: list[SensorFlag]
    propagation: list[PropagationCheck]
    warnings: list[str]
    limitations: list[str]


LIMITATIONS = [
    "A shift or drift in a variable with no reliable downstream variable cannot be classified as physical or "
    "sensor-related from this data; an independent measurement is needed.",
    "Propagation evidence depends on the discovered graph: missing or weak edges make a physical shift look like a sensor fault.",
    "Frozen detection assumes variables that normally change every step; forward-filled gaps look like frozen sensors.",
    "Thresholds are conventions, not calibrated error rates.",
]


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    out, start = [], None
    for i, m in enumerate(mask):
        if m and start is None:
            start = i
        if not m and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def _ts(index: pd.DatetimeIndex, i: int) -> str:
    return pd.Timestamp(index[i]).isoformat()


def diagnose(frame: pd.DataFrame, context: ContextModel | None, graph: CausalGraph | None,
             cfg: SensorConfig | None = None, raw_missing: dict[str, int] | None = None,
             guard: np.ndarray | None = None, spikes_corrected: dict[str, int] | None = None) -> SensorDiagnostics:
    cfg = cfg or SensorConfig()
    idx = pd.DatetimeIndex(frame.index)
    n = len(frame)
    n_ref = max(50, int(cfg.train_fraction * n))
    flags: list[SensorFlag] = []
    quality: list[VariableQuality] = []
    raw_missing = raw_missing or {}
    spikes_corrected = spikes_corrected or {}
    cols = [c for c in frame.columns if c in VARIABLE_BY_NAME]
    inputs = set(context.context_cols) if context is not None else {"load_setpoint_pct", "ambient_temp_c"}
    sensors = [c for c in cols if c not in inputs]  # plant inputs are commanded/external, not measured outputs

    affected = {c: np.zeros(n, dtype=bool) for c in cols}
    n_spikes = {c: 0 for c in cols}
    for c in cols:
        x = frame[c].to_numpy(dtype=float)
        d = np.diff(x)
        ref = d[:n_ref - 1]
        ref = ref[np.isfinite(ref)]
        p_zero = float((ref == 0).mean()) if ref.size else 1.0
        if c in sensors and p_zero <= cfg.natural_repeat_limit:
            for s, e in _runs(np.r_[False, d == 0]):
                if e - s + 1 >= cfg.frozen_min_steps:
                    affected[c][s - 1:e + 1] = True
                    miss = raw_missing.get(c, 0)
                    flags.append(SensorFlag(
                        variable=c, kind="frozen_or_filled", start=_ts(idx, s - 1), end=_ts(idx, e), n_steps=e - s + 2,
                        magnitude=None,
                        evidence=(f"{e - s + 2} identical consecutive readings; this variable normally changes every step."
                                  + (" Ingestion reported missing values for it, so this may be a forward-filled gap." if miss else
                                     " Consistent with a frozen or disconnected sensor."))))
        if c in sensors:  # long gaps that ingestion left unfilled (short ones are interpolated and cannot be seen here)
            for s, e in _runs(np.isnan(x)):
                if e - s + 1 >= cfg.gap_min_steps:
                    affected[c][s:e + 1] = True
                    flags.append(SensorFlag(variable=c, kind="missing", start=_ts(idx, s), end=_ts(idx, e), n_steps=e - s + 1,
                                            magnitude=None,
                                            evidence=f"{e - s + 1} consecutive readings are missing after cleaning (not filled). "
                                                     "Consistent with a disconnected sensor or a communication gap."))
        sd = 1.4826 * float(np.nanmedian(np.abs(ref - np.nanmedian(ref)))) if ref.size else 0.0
        if c in sensors and sd > 0:
            big = np.where(np.abs(d[:-1]) > cfg.spike_sigma * sd)[0]
            for i in big:  # d[i] = x[i+1]-x[i]; spike if x[i+2] returns near x[i]
                if abs(x[i + 2] - x[i]) < 0.5 * abs(d[i]):
                    n_spikes[c] += 1
                    affected[c][i + 1] = True
                    flags.append(SensorFlag(variable=c, kind="spike", start=_ts(idx, i + 1), end=_ts(idx, i + 1), n_steps=1,
                                            magnitude=round(float(abs(d[i]) / sd), 1),
                                            evidence=f"One reading jumps {abs(d[i]) / sd:.0f} robust sigmas and returns next step."))
        miss_frac = float(raw_missing.get(c, 0)) / max(n, 1)
        if miss_frac > cfg.missing_warn_fraction:
            flags.append(SensorFlag(variable=c, kind="missing", start=_ts(idx, 0), end=_ts(idx, n - 1), n_steps=int(raw_missing[c]),
                                    magnitude=round(miss_frac, 4),
                                    evidence=f"{miss_frac:.1%} of raw readings were missing before cleaning."))
        rel = float(np.clip(1.0 - affected[c].mean() - miss_frac, 0.0, 1.0))
        quality.append(VariableQuality(variable=c, missing_fraction=round(miss_frac, 4), frozen_steps=int(affected[c].sum()) - n_spikes[c],
                                       n_spikes=n_spikes[c], spikes_corrected=int(spikes_corrected.get(c, 0)), reliability=round(rel, 4),
                                       flags=sum(1 for f in flags if f.variable == c)))

    propagation: list[PropagationCheck] = []
    if context is not None and graph is not None:
        _, z = context.residual_z(frame[[c for c in context.columns_ if c in frame.columns]])
        if guard is not None:
            z = z.mask(pd.Series(np.asarray(guard, dtype=bool), index=z.index), np.nan)
        W = cfg.shift_window
        roll = z.rolling(W, min_periods=W // 2).mean()
        for c in sensors:
            if c not in roll.columns:
                continue
            m = roll[c].to_numpy(dtype=float)
            for sign in (1, -1):
                for s, e in _runs(np.nan_to_num(sign * m) > cfg.shift_z):
                    if e - s + 1 < cfg.min_episode_steps:
                        continue
                    seg = sign * m[s:e + 1]
                    final = float(np.nanmedian(seg[len(seg) // 2:]))
                    lo = int(np.argmax(seg >= 0.2 * final))
                    hi = int(np.argmax(seg >= 0.8 * final))
                    kind: Kind = "level_shift" if hi - lo <= cfg.fast_onset_steps else "drift"
                    flags.append(SensorFlag(variable=c, kind=kind, start=_ts(idx, s), end=_ts(idx, e), n_steps=e - s + 1,
                                            magnitude=round(sign * final, 2),
                                            evidence=f"Mean residual {sign * final:+.1f} sigma vs the operating-context expectation; "
                                                     f"onset took {hi - lo} steps."))
                    propagation.append(_propagation(c, kind, s, e, sign * final, z, graph, idx, cfg))
    warnings = []
    for c, k in spikes_corrected.items():
        if k and c in sensors:
            warnings.append(f"{c}: ingestion replaced {k} spike(s) before analysis; they are not visible in the cleaned data.")
    for p in propagation:
        if p.verdict in ("ambiguous_leaf", "inconsistent_with_physical"):
            warnings.append(f"{p.variable}: {p.explanation}")
    return SensorDiagnostics(variables=quality, flags=flags, propagation=propagation, warnings=warnings, limitations=LIMITATIONS)


def _propagation(var: str, kind: Kind, s: int, e: int, level: float, z: pd.DataFrame, graph: CausalGraph,
                 idx: pd.DatetimeIndex, cfg: SensorConfig) -> PropagationCheck:
    sgn = 1 if level > 0 else -1
    children: list[ChildResponse] = []
    for ed in graph.edges:
        if ed.source != var or ed.direction != "directed" or ed.confidence < cfg.child_min_confidence or ed.target not in z.columns:
            continue
        a, b = min(s + ed.lag, len(z) - 1), min(e + ed.lag, len(z) - 1)
        if b - a < 5:
            continue
        mean_z = float(np.nanmean(z[ed.target].to_numpy(dtype=float)[a:b + 1]))
        want = sgn * (1 if ed.sign == "+" else -1)
        children.append(ChildResponse(child=ed.target, lag=ed.lag, edge_sign=ed.sign, edge_confidence=round(ed.confidence, 3),
                                      mean_z_in_window=round(mean_z, 2), expected_direction=want,
                                      responded=bool(want * mean_z >= cfg.child_response_z)))
    if not children:
        verdict: Verdict = "ambiguous_leaf"
        text = (f"{kind.replace('_', ' ')} of {level:+.1f} sigma with no reliable downstream variable: it cannot be told apart "
                "from a biased or drifting sensor with this data. Confirm with an independent measurement.")
    else:
        k = sum(c.responded for c in children)
        if k == len(children):
            verdict, text = "corroborated_physical", (f"All {k} downstream variable(s) moved as the discovered edges predict, "
                                                      "which supports a physical change (not proof).")
        elif k == 0:
            verdict, text = "inconsistent_with_physical", (f"None of {len(children)} downstream variable(s) moved as expected; "
                                                           "a measurement fault in this sensor is suspected (or the edges are wrong).")
        else:
            verdict, text = "weakly_corroborated", f"{k} of {len(children)} downstream variables responded; evidence is mixed."
    return PropagationCheck(variable=var, kind=kind, start=_ts(idx, s), end=_ts(idx, e), shift_z=round(level, 2),
                            children=children, verdict=verdict, explanation=text)
```


## `backend/app/schemas/anomaly.py`

```python
"""Request/response schemas for the anomaly endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.anomaly.config import AnomalyConfig
from app.anomaly.evaluation import EvaluationReport
from app.anomaly.results import Anomaly


class DetectRequest(BaseModel):
    config: AnomalyConfig = Field(default_factory=AnomalyConfig, description="All detection parameters (see docs/anomaly_detection.md).")
    evaluate: bool = Field(True, description="Evaluate against ground-truth labels when the dataset has them.")


class AnomalyRunOut(BaseModel):
    run_id: str
    dataset_id: str
    status: str
    methods: list[str]
    train_steps: int
    n_anomalies: int
    has_evaluation: bool
    created_at: datetime


class AnomalyRunDetail(AnomalyRunOut):
    config: dict[str, Any]
    thresholds: dict[str, float]
    train_start: datetime
    train_end: datetime
    monitored_rows: int
    skipped_missing_rows: int
    out_of_context_rows: int
    notes: list[str]


class AnomalyRunList(BaseModel):
    items: list[AnomalyRunOut]


class AnomalyPage(BaseModel):
    run_id: str
    total: int
    limit: int
    offset: int
    items: list[Anomaly]


class MethodCount(BaseModel):
    method: str
    n_anomalies: int
    by_severity: dict[str, int]
    total_anomalous_steps: int


class AnomalyStatistics(BaseModel):
    run_id: str
    total: int
    by_severity: dict[str, int]
    by_method: list[MethodCount]
    by_variable: dict[str, int]
    by_type: dict[str, int]
    first_detected_at: datetime | None
    last_detected_at: datetime | None
    mean_duration_steps: float | None


EvaluationOut = EvaluationReport
```


## `backend/app/schemas/causal.py`

```python
"""Request/response schemas for the causal endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.causal.config import CausalConfig
from app.causal.graph import CausalEdge, CausalNode
from app.causal.rootcause import Incident


class CausalRunRequest(BaseModel):
    config: CausalConfig = Field(default_factory=CausalConfig, description="All discovery / ranking parameters.")
    anomaly_run_id: str | None = Field(None, description="Existing Phase 3 run to use; default: run Phase 3 with defaults.")
    evaluate: bool = Field(True, description="Compare with the Phase 2 ground truth when the dataset has it.")


class CausalRunOut(BaseModel):
    run_id: str
    dataset_id: str
    anomaly_run_id: str
    status: str
    n_edges: int
    n_incidents: int
    has_evaluation: bool
    created_at: datetime


class CausalRunDetail(CausalRunOut):
    config: dict[str, Any]
    n_baseline_rows: int
    parameters: dict[str, Any]
    assumptions: list[str]
    warnings: list[str]


class CausalRunList(BaseModel):
    items: list[CausalRunOut]


class EdgePage(BaseModel):
    run_id: str
    total: int
    limit: int
    offset: int
    items: list[CausalEdge]


class RootCausePage(BaseModel):
    run_id: str
    total: int
    limit: int
    offset: int
    weights: dict[str, float]
    method_note: str
    items: list[Incident]


class PathInfo(BaseModel):
    variable: str
    path: list[str]
    total_lag_steps: int
    path_confidence: float


class VariableRelations(BaseModel):
    run_id: str
    node: CausalNode
    parents: list[CausalEdge]
    children: list[CausalEdge]
    undirected: list[CausalEdge]
    ancestors: list[PathInfo]
    descendants: list[PathInfo]
    anomaly: dict[str, Any]
    root_cause_hypotheses: list[dict[str, Any]]


class EdgeEvidence(BaseModel):
    run_id: str
    edge: CausalEdge
    interpretation: str
    used_in_hypotheses: list[dict[str, Any]]
```


## `backend/app/schemas/common.py`

```python
"""Reusable response models."""

from typing import Any

from pydantic import BaseModel


class RootResponse(BaseModel):
    service: str
    version: str
    status: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ErrorResponse(BaseModel):
    error: str
    message: str
    detail: str | None = None
    issues: list[dict[str, Any]] | None = None
```


## `backend/app/schemas/dashboard.py`

```python
"""Dashboard summary contract. One response, built only from the engines' real outputs; the browser draws, it does not compute."""

from typing import Any

from pydantic import BaseModel, Field

from app.anomaly.results import Anomaly
from app.causal.viz import GraphView
from app.causal.rootcause import Incident
from app.intervention.explain import Explanation
from app.reliability.confidence import RunReliability
from app.reliability.recommendation import RecommendationReliability
from app.schemas.anomaly import AnomalyStatistics


class PipelineStage(BaseModel):
    stage: str = Field(description="data_input | data_quality | anomaly_detection | causal_discovery | root_cause | confidence | what_if | optimization | recommendation")
    status: str = Field(description="done | available | not_computed | unavailable")
    detail: str
    endpoint: str | None = None


class IncidentCard(BaseModel):
    id: str
    kind: str
    start: str
    end: str
    max_severity: str
    anomalous_variables: list[str]
    top_root_candidate: str | None
    top_root_confidence: float | None


class Overview(BaseModel):  # section A
    run_id: str
    dataset_id: str
    anomaly_run_id: str
    selected_incident_id: str | None
    n_edges: int
    n_incidents: int
    incidents: list[IncidentCard]
    reliability_overall: str
    reliability_limiting_component: str


class AnomalyMonitoring(BaseModel):  # section C
    statistics: AnomalyStatistics
    top_anomalies: list[Anomaly]


class ControlVariable(BaseModel):
    variable: str
    current_value: float
    min: float
    max: float


class WhatIfPanel(BaseModel):  # section D (the computation itself is POST /scenarios + /what-if)
    available: bool
    reason: str | None = None
    controllable: list[ControlVariable] = []
    targets: list[str] = []
    how_to_run: str = ("POST /api/v1/causal-runs/{run_id}/scenarios with interventions, then POST /api/v1/scenarios/{scenario_id}/what-if; "
                       "POST /api/v1/causal-runs/{run_id}/comparisons compares several scenarios.")


class OptimizationPanel(BaseModel):  # section E
    computed: bool
    reason: str | None = None
    status: str | None = None
    selected_interventions: list[dict[str, Any]] = []
    cost: float | None = None
    target_probability: float | None = None
    infeasibility: list[dict] = []
    n_evaluated: int | None = None
    recommendation_reliability: RecommendationReliability | None = None


class ExplanationPanel(BaseModel):  # section F
    root_cause_hypotheses: list[dict[str, Any]]
    reliability: RunReliability
    sensor_warnings: list[str]
    optimization_explanation: Explanation | None = None
    causal_statement: str
    limitations: list[str]


class Dashboard(BaseModel):
    pipeline: list[PipelineStage]
    overview: Overview
    causal_graph: GraphView  # section B
    anomaly_monitoring: AnomalyMonitoring
    what_if: WhatIfPanel
    optimization: OptimizationPanel
    explanation: ExplanationPanel
    notes: list[str]
```


## `backend/app/schemas/dataset.py`

```python
"""Request/response schemas for the dataset endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.data.generators.faults import SCENARIO_NAMES
from app.data.ingestion.quality import DataQualityReport


class GenerateRequest(BaseModel):
    name: str | None = Field(None, max_length=200)
    seed: int = Field(42, ge=0, le=2**32 - 1)
    n_steps: int = Field(10_000, ge=2_000, le=200_000)
    step_seconds: int = Field(60, ge=1, le=3_600)
    scenarios: list[str] | None = Field(
        None, description=f"Subset of {list(SCENARIO_NAMES)}; omit for all.")
    inject_quality_issues: bool = True

    @field_validator("scenarios")
    @classmethod
    def _known(cls, value: list[str] | None) -> list[str] | None:
        unknown = sorted(set(value or []) - set(SCENARIO_NAMES))
        if unknown:
            raise ValueError(f"Unknown scenarios {unknown}. Valid: {list(SCENARIO_NAMES)}")
        return value


class VariableOut(BaseModel):
    name: str
    role: str
    unit: str
    component: str
    min_value: float | None
    max_value: float | None
    nominal: float | None
    action_cost: float | None


class DatasetOut(BaseModel):
    id: str
    name: str
    source: str
    status: str
    seed: int | None
    n_rows: int
    n_variables: int
    n_events: int
    start: datetime | None
    end: datetime | None
    step_seconds: float | None
    has_ground_truth: bool
    created_at: datetime


class DatasetDetail(DatasetOut):
    variables: list[VariableOut]
    scenarios: list[dict[str, Any]] = []


class DatasetList(BaseModel):
    items: list[DatasetOut]


class PreviewOut(BaseModel):
    dataset_id: str
    source: str
    columns: list[str]
    rows: list[list[Any]]
    offset: int
    total_rows: int


class VariableStats(BaseModel):
    unit: str
    count: int
    missing: int
    mean: float | None
    std: float | None
    min: float | None
    p25: float | None
    median: float | None
    p75: float | None
    max: float | None


class StatisticsOut(BaseModel):
    dataset_id: str
    variables: dict[str, VariableStats]
    quality: DataQualityReport


class GroundTruthOut(BaseModel):
    dataset_id: str
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    episodes: list[dict[str, Any]]
    simplifications: list[str]
```


## `backend/app/schemas/intervention.py`

```python
"""Pydantic schemas of the intervention / what-if API."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.intervention.config import FullConfig
from app.intervention.explain import Explanation
from app.intervention.interventions import InterventionSpec
from app.intervention.optimizer import OptimizationResult
from app.intervention.results import ScenarioOutcome


class ScenarioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = Field(None, max_length=500)
    incident_id: str | None = Field(None, description="Incident to analyse; default: the most severe recent failure incident.")
    interventions: list[InterventionSpec] = Field(..., min_length=1, max_length=5)
    allow_hypothetical: bool = Field(False, description="Allow do() on non-actuator variables as a labelled hypothetical.")
    config: FullConfig = Field(default_factory=FullConfig)


class ScenarioOut(BaseModel):
    scenario_id: str
    causal_run_id: str
    dataset_id: str
    name: str
    description: str | None
    incident_id: str | None
    interventions: list[InterventionSpec]
    allow_hypothetical: bool
    created_at: datetime


class ScenarioDetail(ScenarioOut):
    config: FullConfig


class ScenarioList(BaseModel):
    items: list[ScenarioOut]


class WhatIfRequest(BaseModel):
    ensemble: bool = True
    horizon_steps: int | None = Field(None, ge=5, le=1000, description="Override the scenario's simulation horizon.")


class WhatIfResult(BaseModel):
    simulation_id: str
    scenario_id: str
    created_at: datetime
    baseline: ScenarioOutcome
    outcome: ScenarioOutcome
    explanation: Explanation


class CompareScenario(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    interventions: list[InterventionSpec] = Field(..., min_length=1, max_length=5)


class CompareRequest(BaseModel):
    incident_id: str | None = None
    scenarios: list[CompareScenario] = Field(default_factory=list, max_length=5)
    saved_scenario_ids: list[str] = Field(default_factory=list, max_length=5)
    include_combined: bool = True
    include_optimized: bool = True
    allow_hypothetical: bool = False
    config: FullConfig = Field(default_factory=FullConfig)


class ComparisonRow(BaseModel):
    name: str
    kind: Literal["baseline", "scenario", "combined", "optimized"]
    interventions: list[str]
    target_met: bool
    target_probability: float | None
    worst_target_z_now: float
    worst_target_z_end: float
    cost: float
    disruption: float
    residual_risk: float
    objective: float
    safety_ok: bool
    confidence: str
    extrapolation_flag: bool


class ComparisonResult(BaseModel):
    simulation_id: str
    causal_run_id: str
    created_at: datetime
    rows: list[ComparisonRow]
    outcomes: list[ScenarioOutcome]
    skipped: list[dict[str, Any]]
    explanations: dict[str, Explanation]
    best: str | None = Field(None, description="Lowest-objective option that meets the targets safely; null if none does.")


class OptimizeRequest(BaseModel):
    incident_id: str | None = None
    config: FullConfig = Field(default_factory=FullConfig)


class OptimizationOut(BaseModel):
    simulation_id: str
    causal_run_id: str
    created_at: datetime
    result: OptimizationResult
    explanation: Explanation


class SimulationOut(BaseModel):
    simulation_id: str
    kind: Literal["whatif", "comparison", "optimization"]
    status: str
    causal_run_id: str
    scenario_id: str | None
    summary: str
    created_at: datetime


class SimulationList(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[SimulationOut]


class SimulationDetail(SimulationOut):
    result: dict[str, Any]


class ExplanationOut(BaseModel):
    simulation_id: str
    kind: str
    explanation: Explanation
    explanations: dict[str, Explanation] | None = None
```


## `backend/app/schemas/reliability.py`

```python
"""Schemas of the reliability endpoints (Phase 6)."""

from pydantic import BaseModel, Field

from app.intervention.config import FullConfig
from app.intervention.interventions import InterventionSpec
from app.reliability.confidence import ReliabilityConfig


class RecommendationAssessRequest(BaseModel):
    incident_id: str | None = None
    config: FullConfig = Field(default_factory=FullConfig)
    scenario: list[InterventionSpec] | None = Field(
        None, description="Assess this user-defined scenario instead of the optimizer's recommendation.")
    stability_seeds: int = Field(0, ge=0, le=5, description="Re-run the optimizer with this many other ensemble seeds "
                                 "and measure whether the same option is selected (slower).")
    reliability: ReliabilityConfig = Field(default_factory=ReliabilityConfig)
```


## `backend/app/services/anomaly_service.py`

```python
"""Anomaly service: loads a dataset, runs the engine, persists and serves results.

The engine itself (app.anomaly) is pure; this class owns I/O, the run registry and the
only place where labels are read (for evaluation, after detection has finished).
"""

import logging
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import select

from app.anomaly.engine import AnomalyEngine, EngineError
from app.anomaly.evaluation import EvaluationReport, evaluate
from app.anomaly.results import AnomalyReport, Severity
from app.core.errors import BadRequestError, NotFoundError
from app.data.variables import TIMESTAMP_COLUMN
from app.models.orm import AnomalyRun
from app.schemas.anomaly import (
    AnomalyPage,
    AnomalyRunDetail,
    AnomalyRunList,
    AnomalyRunOut,
    AnomalyStatistics,
    DetectRequest,
    MethodCount,
)
from app.services.dataset_service import DatasetService

logger = logging.getLogger(__name__)
SORT_KEYS = ("time", "severity", "score")


class AnomalyService:
    def __init__(self, datasets: DatasetService) -> None:
        self.datasets = datasets
        self.storage = datasets.storage
        self.session_factory = datasets.session_factory

    # ------------------------------------------------------------------ loading
    def _load(self, dataset_id: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame | None, float | None]:
        detail = self.datasets.get(dataset_id)  # 404 if unknown / malformed id
        processed = self.storage.read_csv("processed", dataset_id)
        processed[TIMESTAMP_COLUMN] = pd.to_datetime(processed[TIMESTAMP_COLUMN])
        processed = processed.set_index(TIMESTAMP_COLUMN).sort_index()
        metric_cols = [v.name for v in detail.variables if v.name in processed.columns]
        frame, features = processed[metric_cols], processed.drop(columns=metric_cols)
        labels = None
        if detail.has_ground_truth and self.storage.exists("labels", dataset_id):
            raw = self.storage.read_csv("labels", dataset_id)
            raw[TIMESTAMP_COLUMN] = pd.to_datetime(raw[TIMESTAMP_COLUMN])
            aligned = raw.drop_duplicates(TIMESTAMP_COLUMN).set_index(TIMESTAMP_COLUMN).reindex(frame.index)
            labels = aligned if aligned["is_abnormal"].notna().all() else None
        return frame, features, labels, detail.step_seconds

    # --------------------------------------------------------------------- run
    def detect(self, dataset_id: str, request: DetectRequest) -> AnomalyRunDetail:
        frame, features, labels, step_seconds = self._load(dataset_id)
        engine = AnomalyEngine(request.config)
        try:
            engine.fit(frame)
            run = engine.run(frame, features)
        except EngineError as exc:
            raise BadRequestError(str(exc)) from exc

        evaluation: EvaluationReport | None = None
        if request.evaluate and labels is not None:  # labels enter only here, after detection
            evaluation = evaluate(run.row_alarms, labels.reset_index(drop=True), run.train_end, step_seconds,
                                  request.config.merge_gap)

        run_id = self.storage.new_run_id()
        config = request.config.model_copy(update={"train_steps": engine.train_steps})
        created = datetime.now(timezone.utc).replace(tzinfo=None)
        payload = {"report": run.report.model_dump(mode="json"),
                   "evaluation": evaluation.model_dump(mode="json") if evaluation else None,
                   "config": config.model_dump(mode="json")}
        self.storage.write_run(run_id, payload)
        with self.session_factory.begin() as session:
            session.add(AnomalyRun(
                id=run_id, dataset_id=dataset_id, status="completed", methods=",".join(run.report.methods),
                train_steps=engine.train_steps, n_anomalies=len(run.report.anomalies),
                has_evaluation=evaluation is not None, config_json=config.model_dump_json(), created_at=created))
        logger.info("Anomaly run %s on %s: %d anomalies", run_id, dataset_id, len(run.report.anomalies))
        return self.get_run(run_id)

    # -------------------------------------------------------------------- read
    def _record(self, run_id: str) -> AnomalyRun:
        self.storage.run_path(run_id)  # validates the id format
        with self.session_factory() as session:
            record = session.get(AnomalyRun, run_id)
            if record is None:
                raise NotFoundError(f"Anomaly run '{run_id}' was not found.")
            session.expunge(record)
            return record

    @staticmethod
    def _out(record: AnomalyRun) -> AnomalyRunOut:
        return AnomalyRunOut(run_id=record.id, dataset_id=record.dataset_id, status=record.status,
                             methods=record.methods.split(","), train_steps=record.train_steps,
                             n_anomalies=record.n_anomalies, has_evaluation=record.has_evaluation,
                             created_at=record.created_at)

    def list_runs(self, dataset_id: str) -> AnomalyRunList:
        self.datasets.get(dataset_id)
        with self.session_factory() as session:
            rows = session.scalars(select(AnomalyRun).where(AnomalyRun.dataset_id == dataset_id)
                                   .order_by(AnomalyRun.created_at.desc())).all()
            return AnomalyRunList(items=[self._out(r) for r in rows])

    def _report(self, run_id: str) -> tuple[AnomalyReport, dict]:
        self._record(run_id)
        data = self.storage.read_run(run_id)
        return AnomalyReport.model_validate(data["report"]), data

    def get_run(self, run_id: str) -> AnomalyRunDetail:
        record = self._record(run_id)
        report, data = self._report(run_id)
        return AnomalyRunDetail(
            **self._out(record).model_dump(), config=data["config"], thresholds=report.thresholds,
            train_start=report.train_start, train_end=report.train_end, monitored_rows=report.monitored_rows,
            skipped_missing_rows=report.skipped_missing_rows, out_of_context_rows=report.out_of_context_rows,
            notes=report.notes)

    def anomalies(self, run_id: str, *, severity: list[Severity] | None, min_severity: Severity | None,
                  variable: str | None, method: str | None, anomaly_type: str | None,
                  start: datetime | None, end: datetime | None, sort: str, limit: int, offset: int) -> AnomalyPage:
        if sort not in SORT_KEYS:
            raise BadRequestError(f"Unknown sort '{sort}'. Use one of {list(SORT_KEYS)}.")
        if start and end and start > end:
            raise BadRequestError("'start' must not be later than 'end'.")
        report, _ = self._report(run_id)
        items = report.anomalies
        if severity:
            items = [a for a in items if a.severity in severity]
        if min_severity:
            items = [a for a in items if a.severity.rank >= min_severity.rank]
        if variable:
            items = [a for a in items if a.variable == variable]
        if method:
            items = [a for a in items if a.method == method]
        if anomaly_type:
            items = [a for a in items if a.anomaly_type.value == anomaly_type]
        if start:
            items = [a for a in items if a.end_at >= start]
        if end:
            items = [a for a in items if a.onset_at <= end]
        if sort == "severity":
            items = sorted(items, key=lambda a: (-a.severity.rank, -a.score))
        elif sort == "score":
            items = sorted(items, key=lambda a: -a.score)
        else:
            items = sorted(items, key=lambda a: (a.detected_at, a.id))
        return AnomalyPage(run_id=run_id, total=len(items), limit=limit, offset=offset,
                           items=items[offset: offset + limit])

    def statistics(self, run_id: str) -> AnomalyStatistics:
        report, _ = self._report(run_id)
        items = report.anomalies
        by_method = []
        for m in report.methods:
            mine = [a for a in items if a.method == m]
            by_method.append(MethodCount(
                method=m, n_anomalies=len(mine),
                by_severity={s.value: sum(a.severity is s for a in mine) for s in Severity},
                total_anomalous_steps=int(sum(a.duration_steps for a in mine))))
        times = [a.detected_at for a in items]
        return AnomalyStatistics(
            run_id=run_id, total=len(items),
            by_severity={s.value: sum(a.severity is s for a in items) for s in Severity},
            by_method=by_method, by_variable=dict(Counter(a.variable for a in items).most_common()),
            by_type=dict(Counter(a.anomaly_type.value for a in items)),
            first_detected_at=min(times) if times else None, last_detected_at=max(times) if times else None,
            mean_duration_steps=float(np.mean([a.duration_steps for a in items])) if items else None)

    def evaluation(self, run_id: str) -> EvaluationReport:
        _, data = self._report(run_id)
        if not data.get("evaluation"):
            raise NotFoundError("This run has no evaluation: the dataset has no ground-truth labels, "
                                "or the run was started with evaluate=false.")
        return EvaluationReport.model_validate(data["evaluation"])
```


## `backend/app/services/causal_service.py`

```python
"""Causal service: orchestrates Phase 3 outputs -> discovery -> root-cause ranking -> evaluation -> persistence.

Inference never sees labels or the ground truth; the ground truth is read only in `_evaluate`, afterwards.
"""

import logging
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.anomaly.results import Anomaly, AnomalyReport
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import DiscoveryError, discover
from app.causal.evaluation import CausalEvaluation, evaluate_all
from app.causal.graph import CausalEdge, CausalGraph
from app.causal.rootcause import Incident, RootCauseReport, rank_root_causes
from app.causal.viz import GraphView, build_view
from app.core.errors import BadRequestError, NotFoundError
from app.models.orm import CausalRun
from app.schemas.anomaly import DetectRequest
from app.schemas.causal import (
    CausalRunDetail,
    CausalRunList,
    CausalRunOut,
    CausalRunRequest,
    EdgeEvidence,
    EdgePage,
    PathInfo,
    RootCausePage,
    VariableRelations,
)
from app.services.anomaly_service import AnomalyService

logger = logging.getLogger(__name__)
EDGE_SORTS = ("confidence", "strength", "lag")


class CausalService:
    def __init__(self, anomalies: AnomalyService) -> None:
        self.anomalies = anomalies
        self.datasets = anomalies.datasets
        self.storage = anomalies.storage
        self.session_factory = anomalies.session_factory

    # --------------------------------------------------------------------------------- run
    def run(self, dataset_id: str, request: CausalRunRequest) -> CausalRunDetail:
        frame, _features, _labels, _step = self.anomalies._load(dataset_id)  # labels are NOT used for inference
        cfg = request.config
        full_frame = frame
        if cfg.variables:
            unknown = [v for v in cfg.variables if v not in frame.columns]
            if unknown:
                raise BadRequestError(f"Unknown variables {unknown}. Available: {list(frame.columns)}.")
            frame = frame[cfg.variables]
        anomaly_run_id, report, a_cfg = self._anomaly_inputs(dataset_id, request.anomaly_run_id)

        engine = AnomalyEngine(a_cfg)
        try:
            engine.fit(full_frame)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        guard = engine.context.out_of_context(full_frame).to_numpy()
        index = pd.DatetimeIndex(frame.index)
        mask = baseline_mask(index, report.anomalies, guard, cfg.baseline_pad_steps)

        try:
            graph = discover(frame, mask, cfg)
            roots = rank_root_causes(frame, graph, report.anomalies, mask, cfg)
        except (DiscoveryError, ValueError) as exc:
            raise BadRequestError(str(exc)) from exc

        evaluation = self._evaluate(dataset_id, frame, mask, graph, roots, report.anomalies, cfg) if request.evaluate else None
        run_id = self.storage.new_causal_run_id()
        overlay = self._overlay(report.anomalies, roots)
        payload = {"graph": graph.model_dump(mode="json"), "root_causes": roots.model_dump(mode="json"),
                   "evaluation": evaluation.model_dump(mode="json") if evaluation else None,
                   "overlay": overlay, "config": cfg.model_dump(mode="json"), "anomaly_run_id": anomaly_run_id}
        self.storage.write_causal(run_id, payload)
        created = datetime.now(timezone.utc).replace(tzinfo=None)
        with self.session_factory.begin() as session:
            session.add(CausalRun(id=run_id, dataset_id=dataset_id, anomaly_run_id=anomaly_run_id, status="completed",
                                  n_edges=len(graph.edges), n_incidents=len(roots.incidents),
                                  has_evaluation=evaluation is not None, config_json=cfg.model_dump_json(),
                                  created_at=created))
        logger.info("Causal run %s on %s: %d edges, %d incidents", run_id, dataset_id, len(graph.edges), len(roots.incidents))
        return self.get_run(run_id)

    def _anomaly_inputs(self, dataset_id: str, anomaly_run_id: str | None) -> tuple[str, AnomalyReport, AnomalyConfig]:
        if anomaly_run_id:
            record = self.anomalies._record(anomaly_run_id)  # 404 when unknown or malformed
            if record.dataset_id != dataset_id:
                raise BadRequestError(f"Anomaly run '{anomaly_run_id}' belongs to a different dataset.")
        else:
            anomaly_run_id = self.anomalies.detect(dataset_id, DetectRequest(evaluate=False)).run_id
        report, data = self.anomalies._report(anomaly_run_id)
        return anomaly_run_id, report, AnomalyConfig.model_validate(data["config"])

    def _evaluate(self, dataset_id: str, frame: pd.DataFrame, mask: np.ndarray, graph: CausalGraph,
                  roots: RootCauseReport, anomalies: list[Anomaly], cfg: CausalConfig) -> CausalEvaluation | None:
        try:
            truth = self.datasets.ground_truth(dataset_id).model_dump(mode="json")  # evaluation only, after inference
        except NotFoundError:
            return None
        return evaluate_all(frame, mask, graph, roots, anomalies, truth, cfg)

    @staticmethod
    def _overlay(anomalies: list[Anomaly], roots: RootCauseReport) -> dict[str, dict[str, Any]]:
        overlay: dict[str, dict[str, Any]] = {}
        for a in anomalies:
            if a.variable == "multivariate":
                continue
            o = overlay.setdefault(a.variable, {"status": "anomalous", "count": 0, "max_severity": None, "incident_ids": []})
            o["count"] += 1
            if o["max_severity"] is None or a.severity.rank > _SEV[o["max_severity"]]:
                o["max_severity"] = a.severity.value
        for inc in roots.incidents:
            for v in inc.anomalous_variables:
                overlay.setdefault(v, {"status": "anomalous", "count": 0, "max_severity": None, "incident_ids": []})["incident_ids"].append(inc.id)
        return overlay

    # --------------------------------------------------------------------------------- read
    def _record(self, run_id: str) -> CausalRun:
        self.storage.causal_path(run_id)  # validates the id format
        with self.session_factory() as session:
            record = session.get(CausalRun, run_id)
            if record is None:
                raise NotFoundError(f"Causal run '{run_id}' was not found.")
            session.expunge(record)
            return record

    def _data(self, run_id: str) -> dict[str, Any]:
        self._record(run_id)
        return self.storage.read_causal(run_id)

    def _graph(self, run_id: str) -> tuple[CausalGraph, dict[str, Any]]:
        data = self._data(run_id)
        return CausalGraph.model_validate(data["graph"]), data

    @staticmethod
    def _out(r: CausalRun) -> CausalRunOut:
        return CausalRunOut(run_id=r.id, dataset_id=r.dataset_id, anomaly_run_id=r.anomaly_run_id, status=r.status,
                            n_edges=r.n_edges, n_incidents=r.n_incidents, has_evaluation=r.has_evaluation,
                            created_at=r.created_at)

    def get_run(self, run_id: str) -> CausalRunDetail:
        record = self._record(run_id)
        graph, data = self._graph(run_id)
        return CausalRunDetail(**self._out(record).model_dump(), config=data["config"], n_baseline_rows=graph.n_baseline_rows,
                               parameters=graph.parameters, assumptions=graph.assumptions, warnings=graph.warnings)

    def list_runs(self, dataset_id: str) -> CausalRunList:
        self.datasets.get(dataset_id)
        with self.session_factory() as session:
            rows = session.scalars(select(CausalRun).where(CausalRun.dataset_id == dataset_id)
                                   .order_by(CausalRun.created_at.desc())).all()
            return CausalRunList(items=[self._out(r) for r in rows])

    def graph_view(self, run_id: str, *, min_confidence: float, status: str | None, variables: list[str] | None,
                   only_anomalous: bool, include_contemporaneous: bool, incident_id: str | None,
                   max_lag: int | None) -> GraphView:
        graph, data = self._graph(run_id)
        roots = RootCauseReport.model_validate(data["root_causes"])
        if status and status not in ("supported", "tentative"):
            raise BadRequestError("status must be 'supported' or 'tentative'.")
        if variables:
            bad = [v for v in variables if v not in {n.id for n in graph.nodes}]
            if bad:
                raise BadRequestError(f"Unknown variables {bad}.")
        if incident_id and incident_id not in {i.id for i in roots.incidents}:
            raise NotFoundError(f"Incident '{incident_id}' was not found in this run.")
        return build_view(run_id, graph.nodes, graph.edges, roots.incidents, data["overlay"], min_confidence=min_confidence,
                          status=status, variables=variables, only_anomalous=only_anomalous,
                          include_contemporaneous=include_contemporaneous, incident_id=incident_id, max_lag=max_lag)

    def edges(self, run_id: str, *, source: str | None, target: str | None, status: str | None, min_confidence: float,
              lag: int | None, contemporaneous: bool | None, sort: str, limit: int, offset: int) -> EdgePage:
        if sort not in EDGE_SORTS:
            raise BadRequestError(f"Unknown sort '{sort}'. Use one of {list(EDGE_SORTS)}.")
        graph, _ = self._graph(run_id)
        items = [e for e in graph.edges if e.confidence >= min_confidence
                 and (source is None or e.source == source) and (target is None or e.target == target)
                 and (status is None or e.status == status) and (lag is None or e.lag == lag)
                 and (contemporaneous is None or e.contemporaneous == contemporaneous)]
        key = {"confidence": lambda e: (-e.confidence, -e.strength), "strength": lambda e: (-e.strength, -e.confidence),
               "lag": lambda e: (e.lag, -e.confidence)}[sort]
        items.sort(key=key)
        return EdgePage(run_id=run_id, total=len(items), limit=limit, offset=offset, items=items[offset: offset + limit])

    def root_causes(self, run_id: str, *, incident_id: str | None, kind: str | None, min_confidence: float,
                    limit: int, offset: int) -> RootCausePage:
        data = self._data(run_id)
        report = RootCauseReport.model_validate(data["root_causes"])
        items: list[Incident] = []
        for inc in report.incidents:
            if incident_id and inc.id != incident_id:
                continue
            if kind and inc.kind != kind:
                continue
            hyps = [h for h in inc.hypotheses if h.confidence >= min_confidence]
            items.append(inc.model_copy(update={"hypotheses": hyps}))
        if incident_id and not items:
            raise NotFoundError(f"Incident '{incident_id}' was not found in this run.")
        return RootCausePage(run_id=run_id, total=len(items), limit=limit, offset=offset, weights=report.weights,
                             method_note=report.method_note, items=items[offset: offset + limit])

    def variable(self, run_id: str, variable: str) -> VariableRelations:
        graph, data = self._graph(run_id)
        node = next((n for n in graph.nodes if n.id == variable), None)
        if node is None:
            raise NotFoundError(f"Variable '{variable}' is not part of this causal graph.")
        directed = [e for e in graph.edges if e.direction == "directed"]
        report = RootCauseReport.model_validate(data["root_causes"])
        hyps = [{"incident_id": i.id, "rank": h.rank, "score": h.score, "confidence": h.confidence}
                for i in report.incidents for h in i.hypotheses if h.root_variable == variable]
        return VariableRelations(
            run_id=run_id, node=node,
            parents=[e for e in directed if e.target == variable], children=[e for e in directed if e.source == variable],
            undirected=[e for e in graph.edges if e.direction == "undirected" and variable in (e.source, e.target)],
            ancestors=_reach(directed, variable, reverse=True), descendants=_reach(directed, variable, reverse=False),
            anomaly=data["overlay"].get(variable, {"status": "normal", "count": 0, "max_severity": None, "incident_ids": []}),
            root_cause_hypotheses=hyps)

    def edge_evidence(self, run_id: str, source: str, target: str) -> EdgeEvidence:
        graph, data = self._graph(run_id)
        edge = next((e for e in graph.edges if (e.source == source and e.target == target)
                     or (e.contemporaneous and e.source == target and e.target == source)), None)
        if edge is None:
            raise NotFoundError(f"No edge between '{source}' and '{target}' in this run.")
        report = RootCauseReport.model_validate(data["root_causes"])
        used = [{"incident_id": i.id, "root_variable": h.root_variable, "rank": h.rank}
                for i in report.incidents for h in i.hypotheses
                for d in h.downstream if any(a == edge.source and b == edge.target for a, b in zip(d.path, d.path[1:]))]
        if edge.contemporaneous:
            text = "A same-time association that survived conditioning; time order cannot say which variable acts on which."
        else:
            text = (f"{edge.source} {edge.lag} step(s) earlier helps predict {edge.target} beyond what the other discovered "
                    f"parents explain ({edge.status}, confidence {edge.confidence:.2f}). A hypothesis under the stated assumptions.")
        return EdgeEvidence(run_id=run_id, edge=edge, interpretation=text, used_in_hypotheses=used)

    def evaluation(self, run_id: str) -> CausalEvaluation:
        data = self._data(run_id)
        if not data.get("evaluation"):
            raise NotFoundError("This run has no evaluation: the dataset has no ground truth, or evaluate=false was used.")
        return CausalEvaluation.model_validate(data["evaluation"])


_SEV = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}


def _reach(edges: list[CausalEdge], start: str, reverse: bool) -> list[PathInfo]:
    from collections import deque
    adj: dict[str, list[CausalEdge]] = {}
    for e in edges:
        adj.setdefault(e.target if reverse else e.source, []).append(e)
    out: list[PathInfo] = []
    seen = {start}
    q = deque([(start, [start], 0, 1.0)])
    while q:
        node, path, lag, conf = q.popleft()
        for e in adj.get(node, []):
            nxt = e.source if reverse else e.target
            if nxt in seen:
                continue
            seen.add(nxt)
            p = path + [nxt]
            out.append(PathInfo(variable=nxt, path=p if not reverse else p[::-1], total_lag_steps=lag + e.lag,
                                path_confidence=round(conf * e.confidence, 3)))
            q.append((nxt, p, lag + e.lag, conf * e.confidence))
    return out
```


## `backend/app/services/dashboard_service.py`

```python
"""Dashboard summary: composes existing services into one response. No new computation beyond what they provide."""

import logging

from app.core.errors import BadRequestError
from app.data.variables import VARIABLE_BY_NAME
from app.intervention.config import FullConfig
from app.intervention.explain import explain_optimization
from app.intervention.interventions import InterventionError
from app.intervention.model import ModelError
from app.intervention.optimizer import optimize
from app.schemas.dashboard import (AnomalyMonitoring, ControlVariable, Dashboard, ExplanationPanel, IncidentCard, OptimizationPanel,
                                   Overview, PipelineStage, WhatIfPanel)
from app.schemas.reliability import RecommendationAssessRequest
from app.services.reliability_service import ReliabilityService

logger = logging.getLogger(__name__)
API = "/api/v1"


class DashboardService:
    def __init__(self, reliability: ReliabilityService) -> None:
        self.rel = reliability
        self.iv = reliability.iv
        self.causal = reliability.causal
        self.anomalies = reliability.anomalies

    def build(self, run_id: str, incident_id: str | None, include_optimization: bool, top_anomalies: int) -> Dashboard:
        record = self.causal._record(run_id)  # 404 on unknown run
        _, _, _, graph, roots = self.iv._inputs(run_id)
        incident = self.rel._incident(roots, incident_id)  # 400 on unknown incident id
        inc_id = incident.id if incident else None
        reliability = self.rel.run_reliability(run_id, inc_id)
        diag = self.rel.sensor_diagnostics(run_id)
        view = self.causal.graph_view(run_id, min_confidence=0.0, status=None, variables=None, only_anomalous=False,
                                      include_contemporaneous=True, incident_id=inc_id, max_lag=None)
        stats = self.anomalies.statistics(record.anomaly_run_id)
        page = self.anomalies.anomalies(record.anomaly_run_id, severity=None, min_severity=None, variable=None, method=None,
                                        anomaly_type=None, start=None, end=None, sort="severity", limit=top_anomalies, offset=0)
        cards = [IncidentCard(id=i.id, kind=i.kind, start=i.start.isoformat(), end=i.end.isoformat(), max_severity=str(i.max_severity),
                              anomalous_variables=i.anomalous_variables,
                              top_root_candidate=i.hypotheses[0].root_variable if i.hypotheses else None,
                              top_root_confidence=i.hypotheses[0].confidence if i.hypotheses else None) for i in roots.incidents]
        what_if, optimization, expl_opt = self._intervention_panels(run_id, inc_id, incident is not None, include_optimization)
        hyps = [h.model_dump(mode="json") for h in (incident.hypotheses if incident else [])]
        stages = self._pipeline(run_id, record.dataset_id, record.anomaly_run_id, incident is not None, optimization.computed)
        return Dashboard(
            pipeline=stages,
            overview=Overview(run_id=run_id, dataset_id=record.dataset_id, anomaly_run_id=record.anomaly_run_id, selected_incident_id=inc_id,
                              n_edges=len(graph.edges), n_incidents=len(roots.incidents), incidents=cards,
                              reliability_overall=reliability.overall, reliability_limiting_component=reliability.limiting_component),
            causal_graph=view,
            anomaly_monitoring=AnomalyMonitoring(statistics=stats, top_anomalies=page.items),
            what_if=what_if, optimization=optimization,
            explanation=ExplanationPanel(root_cause_hypotheses=hyps, reliability=reliability, sensor_warnings=diag.warnings,
                                         optimization_explanation=expl_opt, causal_statement=reliability.causal_statement,
                                         limitations=list(dict.fromkeys(diag.limitations + (expl_opt.limitations if expl_opt else [])))),
            notes=["Confidence levels are evidence indices, not probabilities; see evaluation/comparison_report.md for how they related to outcomes.",
                   "Optimization is computed only when include_optimization=true (first call about 2-3 s on 10,000 rows, then cached).",
                   "All data here is synthetic unless you supplied your own dataset."])

    def _pipeline(self, run_id: str, dataset_id: str, anomaly_run_id: str, has_incident: bool, opt_done: bool) -> list[PipelineStage]:
        R = f"{API}/causal-runs/{run_id}"
        return [
            PipelineStage(stage="data_input", status="done", detail="Dataset ingested, validated, cleaned.", endpoint=f"{API}/datasets/{dataset_id}"),
            PipelineStage(stage="data_quality", status="done", detail="Sensor diagnostics: frozen, gap, spike, shift/drift, propagation check.",
                          endpoint=f"{R}/sensor-diagnostics"),
            PipelineStage(stage="anomaly_detection", status="done", detail="Context-aware detectors and severity.",
                          endpoint=f"{API}/anomaly-runs/{anomaly_run_id}/anomalies"),
            PipelineStage(stage="causal_discovery", status="done", detail="Lagged causal graph (hypotheses, not proven).", endpoint=f"{R}/graph"),
            PipelineStage(stage="root_cause", status="done" if has_incident else "unavailable",
                          detail="Ranked root-cause hypotheses per incident." if has_incident else "No failure incident in this run.",
                          endpoint=f"{R}/root-causes"),
            PipelineStage(stage="confidence", status="done", detail="Separate evidence indices per component.", endpoint=f"{R}/reliability"),
            PipelineStage(stage="what_if", status="available" if has_incident else "unavailable",
                          detail="Run do()-style scenarios on the structural model.", endpoint=f"{R}/scenarios"),
            PipelineStage(stage="optimization", status="done" if opt_done else ("not_computed" if has_incident else "unavailable"),
                          detail="Smallest effective, safe intervention set.", endpoint=f"{R}/optimizations"),
            PipelineStage(stage="recommendation", status="done" if opt_done else ("not_computed" if has_incident else "unavailable"),
                          detail="Recommendation with its own confidence.", endpoint=f"{R}/reliability/recommendation"),
        ]

    def _intervention_panels(self, run_id: str, inc_id: str | None, has_incident: bool, include_opt: bool):
        if not has_incident:
            reason = "No failure incident in this run."
            return WhatIfPanel(available=False, reason=reason), OptimizationPanel(computed=False, reason=reason), None
        try:
            eng = self.iv.engine(run_id, FullConfig(), inc_id)
        except (BadRequestError, InterventionError, ModelError) as exc:
            reason = str(getattr(exc, "detail", exc))
            return WhatIfPanel(available=False, reason=reason), OptimizationPanel(computed=False, reason=reason), None
        ctrl = []
        for v, (lo, hi) in eng.cfg.safety.operating_ranges.items():
            spec = VARIABLE_BY_NAME.get(v)
            if spec is not None and spec.role == "controllable" and v in eng.current:
                ctrl.append(ControlVariable(variable=v, current_value=round(eng.current[v], 4), min=lo, max=hi))
        what_if = WhatIfPanel(available=True, controllable=ctrl, targets=list(eng.targets))
        if not include_opt:
            return what_if, OptimizationPanel(computed=False, reason="Pass include_optimization=true to compute it."), None
        try:
            result = optimize(eng)
            rec = self.rel.recommendation(run_id, RecommendationAssessRequest(incident_id=inc_id))
        except (InterventionError, ModelError, BadRequestError) as exc:
            return what_if, OptimizationPanel(computed=False, reason=str(getattr(exc, "detail", exc))), None
        sel = result.selected
        panel = OptimizationPanel(
            computed=True, status=result.status,
            selected_interventions=[i.model_dump(mode="json") for i in sel.interventions] if sel else [],
            cost=sel.cost.total if sel else None, target_probability=sel.target_probability if sel else None,
            infeasibility=result.infeasibility, n_evaluated=result.n_evaluated, recommendation_reliability=rec)
        return what_if, panel, explain_optimization(eng, result)
```


## `backend/app/services/dataset_service.py`

```python
"""Dataset service: generation, upload, storage and registration.

Orchestrates the pure pipeline (app.data.ingestion) with file storage and the
SQL registry. Routes and the CLI both call this class.
"""

import logging
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select, delete as sa_delete
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import BadRequestError, NotFoundError
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import PipelineResult, read_csv_bytes, run_pipeline
from app.data.ingestion.quality import DataQualityReport, to_jsonable
from app.data.preprocessing.scaling import finite_or_none
from app.data.storage.files import DatasetStorage
from app.models.orm import AnomalyRun, CausalRun, Dataset, InterventionScenario, SimulationRecord, SystemVariable
from app.schemas.dataset import (
    DatasetDetail,
    DatasetList,
    DatasetOut,
    GenerateRequest,
    GroundTruthOut,
    PreviewOut,
    StatisticsOut,
    VariableOut,
    VariableStats,
)

logger = logging.getLogger(__name__)

PREVIEW_SOURCES = ("raw", "processed", "events", "labels")
MAX_PREVIEW_ROWS = 500


class DatasetService:
    def __init__(self, storage: DatasetStorage, session_factory: sessionmaker[Session]) -> None:
        self.storage = storage
        self.session_factory = session_factory

    # ------------------------------------------------------------------ create
    def generate(self, request: GenerateRequest) -> DatasetDetail:
        try:
            config = GeneratorConfig(**request.model_dump(exclude={"name"}))
            generated = generate(config)
        except ValueError as exc:  # invalid config, or scenarios do not fit in n_steps
            raise BadRequestError(str(exc)) from exc
        result = run_pipeline(generated.metrics_raw, generated.events,
                              labels=generated.labels, label_columns=LABEL_COLUMNS)

        dataset_id = self.storage.new_id()
        self.storage.write_csv("metrics", dataset_id, generated.metrics_raw)
        self.storage.write_csv("events", dataset_id, generated.events)
        self.storage.write_csv("labels", dataset_id, generated.labels)
        name = request.name or f"Industrial synthetic (seed {config.seed})"
        extra = {"generator": generated.metadata, "ground_truth": generated.ground_truth}
        return self._register(dataset_id, name, "synthetic", config.seed, result, extra)

    def ingest_upload(self, name: str, metrics_bytes: bytes, events_bytes: bytes | None) -> DatasetDetail:
        metrics = read_csv_bytes(metrics_bytes, "metrics")
        events = read_csv_bytes(events_bytes, "events") if events_bytes else None
        result = run_pipeline(metrics, events)  # raises ValidationFailedError on bad input

        dataset_id = self.storage.new_id()
        self.storage.write_csv("metrics", dataset_id, metrics)
        if events is not None:
            self.storage.write_csv("events", dataset_id, events)
        return self._register(dataset_id, name, "upload", None, result, {})

    def _register(self, dataset_id: str, name: str, source: str, seed: int | None,
                  result: PipelineResult, extra: dict[str, Any]) -> DatasetDetail:
        self.storage.write_csv("processed", dataset_id, result.processed_table(), float_format="%.6g")
        quality = result.quality
        created = datetime.now(timezone.utc).replace(tzinfo=None)
        cov = quality.timestamp_coverage
        metadata = {
            "id": dataset_id, "name": name, "source": source, "seed": seed,
            "created_at": created.isoformat(),
            "variables": [self._variable_dict(s) for s in result.specs],
            "quality": to_jsonable(quality),
            "scaler": result.scaler.to_dict(),
            "cleaning": {k: v for k, v in vars(result.cleaning).items()},
            **extra,
        }
        self.storage.write_json(dataset_id, metadata)

        with self.session_factory.begin() as session:
            record = Dataset(
                id=dataset_id, name=name, source=source, status="ready", seed=seed,
                n_rows=quality.total_observations, n_variables=quality.n_variables,
                n_events=quality.n_events,
                start_ts=datetime.fromisoformat(cov.start) if cov.start else None,
                end_ts=datetime.fromisoformat(cov.end) if cov.end else None,
                step_seconds=cov.step_seconds, has_ground_truth="ground_truth" in extra,
                created_at=created,
                variables=[SystemVariable(**v) for v in metadata["variables"]],
            )
            session.add(record)
        logger.info("Registered dataset %s (%s, %d rows)", dataset_id, source, quality.total_observations)
        return self.get(dataset_id)

    @staticmethod
    def _variable_dict(spec: Any) -> dict[str, Any]:
        return {"name": spec.name, "role": spec.role, "unit": spec.unit, "component": spec.component,
                "min_value": finite_or_none(spec.plausible_min), "max_value": finite_or_none(spec.plausible_max),
                "nominal": finite_or_none(spec.nominal), "action_cost": spec.action_cost}

    # -------------------------------------------------------------------- read
    def _record(self, session: Session, dataset_id: str) -> Dataset:
        self.storage.check_id(dataset_id)
        record = session.get(Dataset, dataset_id)
        if record is None:
            raise NotFoundError(f"Dataset '{dataset_id}' was not found.")
        return record

    @staticmethod
    def _out(record: Dataset) -> DatasetOut:
        return DatasetOut(
            id=record.id, name=record.name, source=record.source, status=record.status,
            seed=record.seed, n_rows=record.n_rows, n_variables=record.n_variables,
            n_events=record.n_events, start=record.start_ts, end=record.end_ts,
            step_seconds=record.step_seconds, has_ground_truth=record.has_ground_truth,
            created_at=record.created_at,
        )

    def list_datasets(self) -> DatasetList:
        with self.session_factory() as session:
            rows = session.scalars(select(Dataset).order_by(Dataset.created_at.desc())).all()
            return DatasetList(items=[self._out(r) for r in rows])

    def get(self, dataset_id: str) -> DatasetDetail:
        with self.session_factory() as session:
            record = self._record(session, dataset_id)
            variables = [VariableOut(name=v.name, role=v.role, unit=v.unit, component=v.component,
                                     min_value=v.min_value, max_value=v.max_value,
                                     nominal=v.nominal, action_cost=v.action_cost)
                         for v in record.variables]
            out = self._out(record)
        scenarios = self.storage.read_json(dataset_id).get("generator", {}).get("scenarios", [])
        return DatasetDetail(**out.model_dump(), variables=variables, scenarios=scenarios)

    def preview(self, dataset_id: str, source: str, rows: int, offset: int) -> PreviewOut:
        if source not in PREVIEW_SOURCES:
            raise BadRequestError(f"source must be one of {list(PREVIEW_SOURCES)}.")
        with self.session_factory() as session:
            self._record(session, dataset_id)
        kind = {"raw": "metrics", "processed": "processed", "events": "events", "labels": "labels"}[source]
        if not self.storage.exists(kind, dataset_id):
            raise NotFoundError(f"Dataset '{dataset_id}' has no {source} data.")
        path = self.storage.path(kind, dataset_id)
        rows = max(1, min(rows, MAX_PREVIEW_ROWS))
        offset = max(0, offset)
        with path.open("r", encoding="utf-8") as fh:
            total = max(sum(1 for _ in fh) - 1, 0)
        frame = pd.read_csv(path, skiprows=range(1, offset + 1), nrows=rows)
        return PreviewOut(dataset_id=dataset_id, source=source, columns=list(frame.columns),
                          rows=self._json_rows(frame), offset=offset, total_rows=total)

    @staticmethod
    def _json_rows(frame: pd.DataFrame) -> list[list[Any]]:
        """JSON-safe rows: NaN/inf become null."""
        safe = frame.astype(object)
        for col in frame.columns:
            if pd.api.types.is_float_dtype(frame[col]):
                safe.loc[~np.isfinite(frame[col].to_numpy(dtype=float)), col] = None
        return safe.where(frame.notna(), None).values.tolist()

    def statistics(self, dataset_id: str) -> StatisticsOut:
        with self.session_factory() as session:
            record = self._record(session, dataset_id)
            variables = {v.name: v.unit for v in record.variables}
        metadata = self.storage.read_json(dataset_id)
        frame = self.storage.read_csv("processed", dataset_id, usecols=list(variables))
        stats: dict[str, VariableStats] = {}
        for col, unit in variables.items():
            x = frame[col]
            stats[col] = VariableStats(
                unit=unit, count=int(x.count()), missing=int(x.isna().sum()),
                mean=finite_or_none(x.mean()), std=finite_or_none(x.std()), min=finite_or_none(x.min()),
                p25=finite_or_none(x.quantile(0.25)), median=finite_or_none(x.median()),
                p75=finite_or_none(x.quantile(0.75)), max=finite_or_none(x.max()),
            )
        return StatisticsOut(dataset_id=dataset_id, variables=stats,
                             quality=DataQualityReport.model_validate(metadata["quality"]))

    def ground_truth(self, dataset_id: str) -> GroundTruthOut:
        with self.session_factory() as session:
            self._record(session, dataset_id)
        truth = self.storage.read_json(dataset_id).get("ground_truth")
        if truth is None:
            raise NotFoundError(f"Dataset '{dataset_id}' has no ground truth (it is not synthetic).")
        return GroundTruthOut(dataset_id=dataset_id, **truth)

    def delete(self, dataset_id: str) -> None:
        with self.session_factory.begin() as session:
            record = self._record(session, dataset_id)
            run_ids = [r.id for r in session.scalars(select(AnomalyRun).where(AnomalyRun.dataset_id == dataset_id))]
            causal_ids = [r.id for r in session.scalars(select(CausalRun).where(CausalRun.dataset_id == dataset_id))]
            iv_ids = [r.id for r in session.scalars(select(InterventionScenario).where(InterventionScenario.dataset_id == dataset_id))]
            iv_ids += [r.id for r in session.scalars(select(SimulationRecord).where(SimulationRecord.dataset_id == dataset_id))]
            for model in (InterventionScenario, SimulationRecord):  # no ORM cascade (and SQLite does not enforce FK cascades)
                session.execute(sa_delete(model).where(model.dataset_id == dataset_id))
            session.delete(record)
        for item_id in iv_ids:
            self.storage.delete_intervention(item_id)
        for run_id in run_ids:
            self.storage.delete_run(run_id)
        for run_id in causal_ids:
            self.storage.delete_causal(run_id)
        self.storage.delete(dataset_id)
```


## `backend/app/services/intervention_service.py`

```python
"""Intervention service: causal run -> structural model -> what-if / comparison / optimization -> persistence.

Inference uses only observed data up to the anchor time. Ground truth is never read here (only by evaluation).
"""

import hashlib
import logging
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import func, select

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.causal.graph import CausalGraph
from app.causal.rootcause import RootCauseReport
from app.core.errors import BadRequestError, NotFoundError
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.explain import Explanation, explain_optimization, explain_scenario
from app.intervention.interventions import InterventionError, InterventionSpec
from app.intervention.model import ModelError
from app.intervention.optimizer import optimize
from app.intervention.results import ScenarioOutcome
from app.models.orm import InterventionScenario, SimulationRecord
from app.schemas.intervention import (
    CompareRequest, ComparisonResult, ComparisonRow, ExplanationOut, OptimizationOut, OptimizeRequest, ScenarioCreate,
    ScenarioDetail, ScenarioList, ScenarioOut, SimulationDetail, SimulationList, SimulationOut, WhatIfRequest, WhatIfResult)
from app.services.causal_service import CausalService

logger = logging.getLogger(__name__)
KINDS = ("whatif", "comparison", "optimization")
ENGINE_CACHE = 8


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class InterventionService:
    def __init__(self, causal: CausalService) -> None:
        self.causal = causal
        self.anomalies = causal.anomalies
        self.storage = causal.storage
        self.session_factory = causal.session_factory
        self._base: dict[str, tuple[pd.DataFrame, Any, np.ndarray, CausalGraph, RootCauseReport]] = {}
        self._engines: "OrderedDict[str, InterventionEngine]" = OrderedDict()

    # ------------------------------------------------------------------------------------- engine
    def _inputs(self, run_id: str):
        if run_id in self._base:
            return self._base[run_id]
        record = self.causal._record(run_id)  # 404 on unknown / malformed id
        graph, data = self.causal._graph(run_id)
        roots = RootCauseReport.model_validate(data["root_causes"])
        frame, _f, _l, _s = self.anomalies._load(record.dataset_id)  # labels are NOT used
        _, adata = self.anomalies._report(record.anomaly_run_id)
        eng = AnomalyEngine(AnomalyConfig.model_validate(adata["config"]))
        try:
            eng.fit(frame)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        guard = eng.context.out_of_context(frame).to_numpy()
        self._base = {k: v for k, v in list(self._base.items())[-3:]}
        self._base[run_id] = (frame, eng.context, guard, graph, roots)
        return self._base[run_id]

    def engine(self, run_id: str, config: FullConfig, incident_id: str | None) -> InterventionEngine:
        key = hashlib.sha1(f"{run_id}|{incident_id}|{config.model_dump_json()}".encode()).hexdigest()
        if key in self._engines:
            self._engines.move_to_end(key)
            return self._engines[key]
        frame, context, guard, graph, roots = self._inputs(run_id)
        try:
            eng = InterventionEngine.build(frame, graph, roots.incidents, context, guard, config, incident_id)
        except (ModelError, ValueError) as exc:
            raise BadRequestError(str(exc)) from exc
        self._engines[key] = eng
        while len(self._engines) > ENGINE_CACHE:
            self._engines.popitem(last=False)
        return eng

    @staticmethod
    def _bad(exc: InterventionError) -> BadRequestError:
        return BadRequestError(str(exc), issues=exc.issues)

    # ----------------------------------------------------------------------------------- scenarios
    def create_scenario(self, run_id: str, req: ScenarioCreate) -> ScenarioDetail:
        eng = self.engine(run_id, req.config, req.incident_id)
        try:
            eng.resolve(req.interventions, req.allow_hypothetical)  # validates range / safety / combinations now
        except InterventionError as exc:
            raise self._bad(exc) from exc
        record = self.causal._record(run_id)
        sid = self.storage.new_intervention_id("scn")
        created = _now()
        payload = req.model_dump(mode="json")
        self.storage.write_intervention(sid, {"scenario_id": sid, "causal_run_id": run_id, "dataset_id": record.dataset_id,
                                              "created_at": created.isoformat(), **payload})
        with self.session_factory.begin() as session:
            session.add(InterventionScenario(id=sid, dataset_id=record.dataset_id, causal_run_id=run_id, name=req.name,
                                             incident_id=req.incident_id, created_at=created))
        return self.get_scenario(sid)

    def _scenario_data(self, scenario_id: str) -> dict[str, Any]:
        if not scenario_id.startswith("scn_"):
            raise NotFoundError(f"Scenario '{scenario_id}' was not found.")
        with self.session_factory() as session:
            if session.get(InterventionScenario, scenario_id) is None:
                raise NotFoundError(f"Scenario '{scenario_id}' was not found.")
        return self.storage.read_intervention(scenario_id)

    def get_scenario(self, scenario_id: str) -> ScenarioDetail:
        d = self._scenario_data(scenario_id)
        return ScenarioDetail(scenario_id=d["scenario_id"], causal_run_id=d["causal_run_id"], dataset_id=d["dataset_id"], name=d["name"],
                              description=d.get("description"), incident_id=d.get("incident_id"), interventions=d["interventions"],
                              allow_hypothetical=d["allow_hypothetical"], created_at=d["created_at"], config=d["config"])

    def list_scenarios(self, run_id: str) -> ScenarioList:
        self.causal._record(run_id)
        with self.session_factory() as session:
            ids = [r.id for r in session.scalars(select(InterventionScenario).where(InterventionScenario.causal_run_id == run_id)
                                                 .order_by(InterventionScenario.created_at.desc()))]
        return ScenarioList(items=[ScenarioOut(**self.get_scenario(i).model_dump(exclude={"config"})) for i in ids])

    # ------------------------------------------------------------------------------------- what-if
    def what_if(self, scenario_id: str, req: WhatIfRequest) -> WhatIfResult:
        d = self._scenario_data(scenario_id)
        cfg = FullConfig.model_validate(d["config"])
        if req.horizon_steps:
            cfg.simulation.horizon_steps = req.horizon_steps
        eng = self.engine(d["causal_run_id"], cfg, d.get("incident_id"))
        specs = [InterventionSpec.model_validate(s) for s in d["interventions"]]
        base = eng.outcome("no_intervention", "baseline", eng.baseline())
        try:
            resolved = eng.resolve(specs, d["allow_hypothetical"])
        except InterventionError as exc:
            raise self._bad(exc) from exc
        outcome = eng.outcome(d["name"], "scenario", eng.evaluate(resolved, ensemble=req.ensemble))
        expl = explain_scenario(eng, outcome, base)
        sim_id, created = self._save(d["causal_run_id"], d["dataset_id"], "whatif", scenario_id,
                                     {"baseline": base.model_dump(mode="json"), "outcome": outcome.model_dump(mode="json"),
                                      "explanation": expl.model_dump(mode="json")},
                                     f"{d['name']}: target {'met' if outcome.target_met else 'not met'}, cost {outcome.cost.total:g}")
        return WhatIfResult(simulation_id=sim_id, scenario_id=scenario_id, created_at=created, baseline=base, outcome=outcome, explanation=expl)

    # ----------------------------------------------------------------------------------- compare
    def compare(self, run_id: str, req: CompareRequest) -> ComparisonResult:
        record = self.causal._record(run_id)
        eng = self.engine(run_id, req.config, req.incident_id)
        named: list[tuple[str, list[InterventionSpec]]] = [(s.name, s.interventions) for s in req.scenarios]
        for sid in req.saved_scenario_ids:
            d = self._scenario_data(sid)
            if d["causal_run_id"] != run_id:
                raise BadRequestError(f"Scenario '{sid}' belongs to a different causal run.")
            named.append((d["name"], [InterventionSpec.model_validate(s) for s in d["interventions"]]))
        if not named and not req.include_optimized:
            raise BadRequestError("Give at least one scenario (or include_optimized) to compare.")
        names = [n for n, _ in named]
        if len(set(names)) != len(names):
            raise BadRequestError("Scenario names must be unique.", issues=[{"code": "duplicate_name", "message": "Duplicate scenario names."}])
        base = eng.outcome("no_intervention", "baseline", eng.baseline())
        outcomes: list[ScenarioOutcome] = [base]
        skipped: list[dict[str, Any]] = []
        valid: list[tuple[str, list[InterventionSpec]]] = []
        for name, specs in named:
            try:
                r = eng.resolve(specs, req.allow_hypothetical)
            except InterventionError as exc:
                skipped.append({"name": name, "reason": str(exc), "issues": exc.issues})
                continue
            outcomes.append(eng.outcome(name, "scenario", eng.evaluate(r, ensemble=True)))
            valid.append((name, specs))
        kinds = {base.name: "baseline", **{n: "scenario" for n, _ in valid}}
        if req.include_combined and len(valid) >= 2:
            merged: dict[str, InterventionSpec] = {}
            conflict = None
            for _, specs in valid:
                for s in specs:
                    if s.variable in merged and merged[s.variable] != s:
                        conflict = s.variable
                    merged.setdefault(s.variable, s)
            if conflict:
                skipped.append({"name": "combined", "reason": f"Scenarios propose different values for {conflict}; cannot combine.",
                                "issues": [{"code": "conflicting_values", "variable": conflict}]})
            else:
                try:
                    r = eng.resolve(list(merged.values()), req.allow_hypothetical)
                    outcomes.append(eng.outcome("combined", "combined", eng.evaluate(r, ensemble=True)))
                    kinds["combined"] = "combined"
                except InterventionError as exc:
                    skipped.append({"name": "combined", "reason": str(exc), "issues": exc.issues})
        opt = None
        if req.include_optimized:
            opt = optimize(eng)
            if opt.selected is not None and opt.status != "no_intervention_needed":
                outcomes.append(opt.selected)
                kinds["optimized"] = "optimized"
            else:
                skipped.append({"name": "optimized", "reason": f"Optimizer status: {opt.status}.", "issues": opt.infeasibility})
        kinds["optimized"] = "optimized"
        rows = [self._row(o, kinds.get(o.name, "scenario"), eng) for o in outcomes]
        ok = [r for r in rows if r.kind != "baseline" and r.target_met and r.safety_ok and (r.target_probability or 0) >= req.config.target.min_target_probability]
        best = min(ok, key=lambda r: r.objective).name if ok else None
        expls = {o.name: explain_scenario(eng, o, base) for o in outcomes if o.kind != "baseline"}
        if opt is not None and opt.selected is not None:
            expls["optimized"] = explain_optimization(eng, opt)
        sim_id, created = self._save(run_id, record.dataset_id, "comparison", None,
                                     {"rows": [r.model_dump(mode="json") for r in rows], "outcomes": [o.model_dump(mode="json") for o in outcomes],
                                      "skipped": skipped, "best": best, "explanations": {k: v.model_dump(mode="json") for k, v in expls.items()}},
                                     f"{len(rows) - 1} option(s) compared; best: {best or 'none meets the target safely'}")
        return ComparisonResult(simulation_id=sim_id, causal_run_id=run_id, created_at=created, rows=rows, outcomes=outcomes,
                                skipped=skipped, explanations=expls, best=best)

    @staticmethod
    def _row(o: ScenarioOutcome, kind: str, eng: InterventionEngine) -> ComparisonRow:
        return ComparisonRow(
            name=o.name, kind=kind, interventions=[f"{i.variable} {i.current_value:g}->{i.proposed_value:g}" for i in o.interventions],  # type: ignore[arg-type]
            target_met=o.target_met, target_probability=o.target_probability,
            worst_target_z_now=max((t.z_now_observed for t in o.targets), default=0.0),
            worst_target_z_end=max((t.z_end for t in o.targets), default=0.0), cost=o.cost.total, disruption=o.disruption,
            residual_risk=o.residual_risk, objective=o.objective, safety_ok=o.safety.ok, confidence=o.confidence.level,
            extrapolation_flag=o.extrapolation_flag)

    # --------------------------------------------------------------------------------- optimize
    def optimize(self, run_id: str, req: OptimizeRequest) -> OptimizationOut:
        record = self.causal._record(run_id)
        eng = self.engine(run_id, req.config, req.incident_id)
        try:
            result = optimize(eng)
        except InterventionError as exc:
            raise self._bad(exc) from exc
        expl = explain_optimization(eng, result)
        sel = result.selected
        summary = (f"{result.status}: " + (", ".join(f"{i.variable} {i.current_value:g}->{i.proposed_value:g}" for i in sel.interventions)
                                           if sel and sel.interventions else "no intervention"))
        sim_id, created = self._save(run_id, record.dataset_id, "optimization", None,
                                     {"result": result.model_dump(mode="json"), "explanation": expl.model_dump(mode="json")}, summary,
                                     status=result.status)
        return OptimizationOut(simulation_id=sim_id, causal_run_id=run_id, created_at=created, result=result, explanation=expl)

    # ------------------------------------------------------------------------------- persistence
    def _save(self, run_id: str, dataset_id: str, kind: str, scenario_id: str | None, result: dict[str, Any], summary: str,
              status: str = "completed") -> tuple[str, datetime]:
        sim_id = self.storage.new_intervention_id("sim")
        created = _now()
        self.storage.write_intervention(sim_id, {"simulation_id": sim_id, "kind": kind, "causal_run_id": run_id, "scenario_id": scenario_id,
                                                 "created_at": created.isoformat(), "result": result})
        with self.session_factory.begin() as session:
            session.add(SimulationRecord(id=sim_id, dataset_id=dataset_id, causal_run_id=run_id, scenario_id=scenario_id, kind=kind,
                                         status=status, summary=summary[:500], created_at=created))
        return sim_id, created

    @staticmethod
    def _sim_out(r: SimulationRecord) -> SimulationOut:
        return SimulationOut(simulation_id=r.id, kind=r.kind, status=r.status, causal_run_id=r.causal_run_id,  # type: ignore[arg-type]
                             scenario_id=r.scenario_id, summary=r.summary, created_at=r.created_at)

    def _sim_record(self, sim_id: str) -> SimulationRecord:
        self.storage.intervention_path(sim_id)  # validates id format
        if not sim_id.startswith("sim_"):
            raise NotFoundError(f"Simulation '{sim_id}' was not found.")
        with self.session_factory() as session:
            r = session.get(SimulationRecord, sim_id)
            if r is None:
                raise NotFoundError(f"Simulation '{sim_id}' was not found.")
            session.expunge(r)
            return r

    def history(self, run_id: str, *, kind: str | None, limit: int, offset: int) -> SimulationList:
        self.causal._record(run_id)
        if kind is not None and kind not in KINDS:
            raise BadRequestError(f"Unknown kind '{kind}'. Use one of {list(KINDS)}.")
        q = select(SimulationRecord).where(SimulationRecord.causal_run_id == run_id)
        if kind:
            q = q.where(SimulationRecord.kind == kind)
        with self.session_factory() as session:
            total = session.scalar(select(func.count()).select_from(q.subquery())) or 0
            rows = session.scalars(q.order_by(SimulationRecord.created_at.desc(), SimulationRecord.id).limit(limit).offset(offset)).all()
            return SimulationList(total=total, limit=limit, offset=offset, items=[self._sim_out(r) for r in rows])

    def get_simulation(self, sim_id: str) -> SimulationDetail:
        r = self._sim_record(sim_id)
        data = self.storage.read_intervention(sim_id)
        return SimulationDetail(**self._sim_out(r).model_dump(), result=data["result"])

    def explanation(self, sim_id: str) -> ExplanationOut:
        r = self._sim_record(sim_id)
        res = self.storage.read_intervention(sim_id)["result"]
        if r.kind == "comparison":
            ex = {k: Explanation.model_validate(v) for k, v in res["explanations"].items()}
            main = ex.get(res["best"] or "") or ex.get("optimized") or next(iter(ex.values()), None)
            if main is None:
                raise NotFoundError("This comparison has no explanation (no option was simulated).")
            return ExplanationOut(simulation_id=sim_id, kind=r.kind, explanation=main, explanations=ex)
        return ExplanationOut(simulation_id=sim_id, kind=r.kind, explanation=Explanation.model_validate(res["explanation"]))
```


## `backend/app/services/reliability_service.py`

```python
"""Reliability service: sensor diagnostics and confidence assessments for a causal run (Phase 6)."""

import logging

from app.core.errors import BadRequestError
from app.intervention.config import FullConfig
from app.intervention.interventions import InterventionError
from app.intervention.model import ModelError
from app.intervention.optimizer import optimize
from app.reliability.confidence import ReliabilityConfig, RunReliability, assess_run
from app.reliability.recommendation import (RecommendationReliability, assess_intervention, assess_optimization, backtest, combine)
from app.reliability.sensors import SensorConfig, SensorDiagnostics, diagnose
from app.schemas.reliability import RecommendationAssessRequest
from app.services.intervention_service import InterventionService

logger = logging.getLogger(__name__)


class ReliabilityService:
    def __init__(self, interventions: InterventionService) -> None:
        self.iv = interventions
        self.causal = interventions.causal
        self.anomalies = interventions.anomalies
        self._diag: dict[tuple, SensorDiagnostics] = {}

    # ----------------------------------------------------------------------------------- inputs
    def _raw_missing(self, dataset_id: str) -> dict[str, int]:
        try:  # metadata JSON only: no need to load and summarise the whole dataset on every request
            return dict(self.anomalies.datasets.storage.read_json(dataset_id)["quality"]["missing_values_raw"])
        except Exception:  # quality info is optional context
            return {}

    def _spikes_corrected(self, dataset_id: str) -> dict[str, int]:
        try:
            return dict(self.anomalies.datasets.storage.read_json(dataset_id)["quality"]["spikes_corrected"])
        except Exception:
            return {}

    def _diagnostics(self, run_id: str, dataset_id: str, cfg: SensorConfig | None) -> SensorDiagnostics:
        key = (run_id, cfg.model_dump_json() if cfg else "")
        if key not in self._diag:  # deterministic function of the (immutable) run: safe to reuse
            frame, context, guard, graph, _ = self.iv._inputs(run_id)
            self._diag[key] = diagnose(frame, context, graph, cfg, self._raw_missing(dataset_id), guard,
                                         self._spikes_corrected(dataset_id))
            while len(self._diag) > 16:
                self._diag.pop(next(iter(self._diag)))
        return self._diag[key]

    def sensor_diagnostics(self, run_id: str, cfg: SensorConfig | None = None) -> SensorDiagnostics:
        record = self.causal._record(run_id)  # 404 on unknown run (also after the dataset was deleted)
        return self._diagnostics(run_id, record.dataset_id, cfg)

    def _incident(self, roots, incident_id: str | None):
        cands = [i for i in roots.incidents if i.kind in ("failure", "unexplained")]
        if incident_id:
            inc = next((i for i in roots.incidents if i.id == incident_id), None)
            if inc is None:
                raise BadRequestError(f"Incident '{incident_id}' was not found in this causal run.")
            return inc
        if not cands:
            return None
        rank = {"CRITICAL": 3, "HIGH": 2, "MEDIUM": 1, "LOW": 0}
        return max(cands, key=lambda i: (rank.get(str(i.max_severity).upper(), 0), i.end))

    def run_reliability(self, run_id: str, incident_id: str | None = None, cfg: ReliabilityConfig | None = None) -> RunReliability:
        record = self.causal._record(run_id)
        frame, context, guard, graph, roots = self.iv._inputs(run_id)
        report, _ = self.anomalies._report(record.anomaly_run_id)
        diag = self._diagnostics(run_id, record.dataset_id, None)
        return assess_run(incident=self._incident(roots, incident_id), graph=graph, anomalies=report, sensors=diag, frame=frame,
                          context=context, guard=guard, cfg=cfg)

    def recommendation(self, run_id: str, req: RecommendationAssessRequest) -> RecommendationReliability:
        run = self.run_reliability(run_id, req.incident_id, req.reliability)
        eng = self.iv.engine(run_id, req.config, req.incident_id)
        _, _, _, _, roots = self.iv._inputs(run_id)
        base = eng.outcome("no_intervention", "baseline", eng.baseline())
        bt = backtest(eng, roots.incidents, req.reliability)
        opt_comp = None
        try:
            if req.scenario is not None:
                outcome = eng.outcome("scenario", "scenario", eng.evaluate(eng.resolve(req.scenario, False), ensemble=True))
            else:
                result = optimize(eng)
                outcome = result.selected or base
                stability = self._stability(run_id, req, result) if req.stability_seeds else None
                opt_comp = assess_optimization(result, eng, req.reliability, stability)
        except (InterventionError, ModelError) as exc:
            raise BadRequestError(str(exc)) from exc
        interv = assess_intervention(eng, outcome, base, bt, req.reliability)
        return combine(run, interv, opt_comp, bt)

    def _stability(self, run_id: str, req: RecommendationAssessRequest, ref) -> float:
        def key(res) -> tuple[frozenset, float]:
            s = res.selected
            return (frozenset(i.variable for i in s.interventions), s.cost.total) if s else (frozenset(), 0.0)
        ref_vars, ref_cost = key(ref)
        same = 0
        for k in range(req.stability_seeds):
            cfg = FullConfig.model_validate(req.config.model_dump())
            cfg.simulation.seed = cfg.simulation.seed + 1000 * (k + 1)
            res = optimize(self.iv.engine(run_id, cfg, req.incident_id))
            v, c = key(res)
            same += int(v == ref_vars and abs(c - ref_cost) <= 0.1 * max(ref_cost, 1e-9))
        return same / req.stability_seeds
```
