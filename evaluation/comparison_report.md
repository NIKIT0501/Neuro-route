# Comparison report: engine vs baselines

**Scope.** Synthetic data only; a plant simulator with known structural equations produced both the data and the ground truth. Results say how the methods behave on this simulator, not on a real plant. 
Seeds: 75757, 76767, 77777, 78787 (new seeds, not used for tuning or diagnosis in earlier phases). 20 of 20 runs completed. Rows per run: 10000. Per-seed raw outputs: `evaluation/phase9/raw/`. Cells show mean [min - max] across runs unless stated.

All conditions and seeds pooled (runs: base 4, noise_high 4, missing_10pct 4, sensor_faults 4, ambient_shift 4). The same table restricted to the base condition is in `benchmark_report.md`.

## Anomaly detection vs simple threshold

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| cusum | 0.98 [0.81 - 1.00] | 0.86 [0.68 - 0.97] | 0.91 [0.81 - 0.98] | 0.0101 [0.0000 - 0.0832] | 1.00 [1.00 - 1.00] | 28.9 [19.2 - 51.4] | 1.1 |
| ensemble | 0.98 [0.85 - 1.00] | 0.87 [0.67 - 0.97] | 0.92 [0.80 - 0.98] | 0.0093 [0.0000 - 0.0648] | 1.00 [1.00 - 1.00] | 28.6 [13.8 - 47.0] | 3.1 |
| mahalanobis | 0.97 [0.84 - 1.00] | 0.87 [0.67 - 0.99] | 0.92 [0.80 - 0.98] | 0.0110 [0.0000 - 0.0651] | 1.00 [1.00 - 1.00] | 30.5 [6.2 - 47.0] | 1.9 |
| robust_z | 0.97 [0.84 - 1.00] | 0.87 [0.68 - 0.98] | 0.92 [0.81 - 0.98] | 0.0105 [0.0000 - 0.0687] | 1.00 [1.00 - 1.00] | 26.2 [13.6 - 45.8] | 4.0 |
| threshold_3sigma (baseline) | 0.36 [0.32 - 0.37] | 1.00 [1.00 - 1.00] | 0.53 [0.49 - 0.54] | 0.7708 [0.7279 - 0.9019] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.4] | 62.0 |

## Causal graph vs correlation and Granger baselines

| Method | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction accuracy |
|---|---|---|---|---|---|---|
| pcmci_lite | 0.83 [0.67 - 1.00] | 0.88 [0.73 - 1.00] | 0.85 [0.70 - 1.00] | 0.85 [0.70 - 1.00] | 3.5 [0.0 - 7.0] | 1.00 [0.91 - 1.00] |
| pcmci_lite (supported only) | 0.87 [0.73 - 1.00] | 0.83 [0.64 - 1.00] | 0.85 [0.70 - 1.00] | 0.85 [0.70 - 1.00] | 3.3 [0.0 - 6.0] | 0.99 [0.90 - 1.00] |
| granger (pairwise baseline) | 0.32 [0.28 - 0.34] | 1.00 [1.00 - 1.00] | 0.49 [0.44 - 0.51] | 0.35 [0.32 - 0.39] | 28.6 [25.0 - 34.0] | 0.68 [0.61 - 0.73] |
| correlation >= 0.6 (baseline) | 0.33 [0.32 - 0.38] | 0.90 [0.82 - 0.91] | 0.48 [0.48 - 0.51] | 0.00 [0.00 - 0.00] | 31.7 [26.0 - 32.0] | - |

## Root-cause ranking vs baselines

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

## Optimizer: Phase 7 vs Phase 5 vs naive actions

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

## Does the confidence level mean anything? (oracle-verified outcomes)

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
