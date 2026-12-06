# Phase 4 — Causal Discovery & Root-Cause Intelligence

Answers *what drives what* (a lagged causal graph) and *which variable is the likely root cause of an incident*, with
evidence and honest uncertainty. Everything is a **hypothesis under stated assumptions**, never proof. Phase 5
(intervention simulation, what-if, recommendations) is **not** implemented.
Code: `backend/app/causal/`, `services/causal_service.py`, `api/routes/causal.py`.

## 1. Architecture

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

## 2. Algorithms, assumptions, suitability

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

## 3. Graph representation

`CausalEdge`: `source, target, direction` (`directed|undirected`), `lag`, `contemporaneous`, `sign`, `strength`
(|partial correlation|), `partial_correlation`, `p_value`, `confidence` (bootstrap frequency), `lag_confidence`,
`status` (`supported` ≥ 0.7 and lagged / `tentative` ≥ 0.4; below 0.4 not reported), `method`, `other_lags`, `evidence[]`,
`causal_claim`. Without bootstrap nothing can be `supported`. Edges below the tentative confidence are dropped.

`GET /graph` returns `nodes` (metadata, `anomaly` overlay, `root_cause`, `downstream_impact`, `explained_effect`) and `edges`
(`style` solid/dashed/dotted, `weight`, `on_root_path`, `evidence`), plus `legend` and applied `filters`.

## 4. Root-cause scoring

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

## 5. API (`/api/v1`)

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

## 6. Evaluation (ground truth used only for scoring)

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

## 7. Limitations

- Synthetic, linear, Gaussian, acyclic data close to the method's assumptions; real plants will score lower.
- Hidden confounders cannot be excluded; a latent fault hitting two sensors appears as two roots (flagged as uncertainty).
- Weak true edges (effect ≪ noise, collinear through a slow input) are missed; slow inputs make lags ambiguous.
- Bootstrap confidence measures stability, not truth; stable wrong edges are possible.
- Needs enough clean baseline rows (default ≥ 400 after excluding anomalies and shutdowns); short datasets give a sparser graph.
- Depends on Phase 3: anomalies Phase 3 misses cannot be ranked; its onset errors affect temporal evidence.
- Only 5 fault episodes per dataset; defaults were tuned on a few seeds; fresh-seed numbers are the least biased.
- Not implemented (Phase 5): interventions, counterfactuals, treatment effects, maintenance recommendations.

## 8. Dependencies and environment

No new dependencies: numpy, pandas, pydantic, SQLAlchemy only (`requirements.txt` unchanged). Nothing compiled beyond what Phase 2 already needs.
The Windows Code Integrity block on `pandas/_libs/tslibs/fields.cp314-win_amd64.pyd` is an environment issue; it was not touched or bypassed
(do not disable the policy; ask your administrator or use an allowed Python build). **All results above come from a Linux sandbox (Python 3.13), not from your Windows machine.**

## 9. How to run

```powershell
cd backend
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m app.causal.run --seed 8008 9009 --out-dir ..\evaluation
.venv\Scripts\python.exe -m uvicorn app.main:app --reload   # POST /api/v1/datasets/generate, then /datasets/{id}/causal-runs
```
