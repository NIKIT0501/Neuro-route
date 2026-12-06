# Benchmark report (base condition)

**Scope.** Synthetic data only; a plant simulator with known structural equations produced both the data and the ground truth. Results say how the methods behave on this simulator, not on a real plant. 
Seeds: 75757, 76767, 77777, 78787 (new seeds, not used for tuning or diagnosis in earlier phases). 4 of 4 runs completed. Rows per run: 10000. Per-seed raw outputs: `evaluation/phase9/raw/`. Cells show mean [min - max] across runs unless stated.

## 1. Anomaly detection

Precision, recall, F1 and false-positive rate are per row on monitored (post-training) data; detection delay is the mean number of steps from fault onset to the first alarm. The threshold row is a baseline (any variable beyond 3 sd of the training mean; not context-aware).

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| cusum | 1.00 [0.99 - 1.00] | 0.89 [0.83 - 0.96] | 0.94 [0.90 - 0.98] | 0.0011 [0.0000 - 0.0026] | 1.00 [1.00 - 1.00] | 28.3 [20.0 - 50.4] | 0.8 |
| ensemble | 0.99 [0.98 - 1.00] | 0.90 [0.83 - 0.97] | 0.94 [0.90 - 0.98] | 0.0026 [0.0000 - 0.0078] | 1.00 [1.00 - 1.00] | 26.1 [13.8 - 45.2] | 2.8 |
| mahalanobis | 0.99 [0.97 - 1.00] | 0.90 [0.82 - 0.99] | 0.94 [0.90 - 0.98] | 0.0042 [0.0000 - 0.0134] | 1.00 [1.00 - 1.00] | 28.9 [6.2 - 41.6] | 1.5 |
| robust_z | 0.99 [0.98 - 1.00] | 0.90 [0.83 - 0.98] | 0.94 [0.90 - 0.98] | 0.0040 [0.0000 - 0.0079] | 1.00 [1.00 - 1.00] | 23.6 [13.6 - 40.0] | 3.5 |
| threshold_3sigma (baseline) | 0.37 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.54 [0.53 - 0.54] | 0.7419 [0.7279 - 0.7523] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.0] | 68.0 |

## 2. Causal discovery

| Method | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction accuracy |
|---|---|---|---|---|---|---|
| pcmci_lite | 0.89 [0.83 - 1.00] | 0.91 [0.82 - 1.00] | 0.90 [0.86 - 0.95] | 0.89 [0.86 - 0.92] | 2.5 [2.0 - 3.0] | 1.00 [1.00 - 1.00] |
| pcmci_lite (supported only) | 0.89 [0.83 - 1.00] | 0.86 [0.73 - 1.00] | 0.87 [0.80 - 0.92] | 0.87 [0.80 - 0.92] | 2.8 [2.0 - 4.0] | 1.00 [1.00 - 1.00] |
| granger (pairwise baseline) | 0.31 [0.28 - 0.34] | 1.00 [1.00 - 1.00] | 0.47 [0.44 - 0.51] | 0.34 [0.33 - 0.37] | 30.0 [25.0 - 33.0] | 0.68 [0.61 - 0.73] |
| correlation >= 0.6 (baseline) | 0.32 [0.32 - 0.32] | 0.91 [0.91 - 0.91] | 0.48 [0.48 - 0.48] | 0.00 [0.00 - 0.00] | 32.0 [32.0 - 32.0] | - |

## 3. Root-cause ranking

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

## 4. Intervention and optimization (oracle-verified)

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

## 5. System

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

### API (separate benchmark run)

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
