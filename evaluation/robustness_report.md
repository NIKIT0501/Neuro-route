# Robustness report

**Scope.** Synthetic data only; a plant simulator with known structural equations produced both the data and the ground truth. Results say how the methods behave on this simulator, not on a real plant. 
Seeds: 75757, 76767, 77777, 78787 (new seeds, not used for tuning or diagnosis in earlier phases). 20 of 20 runs completed. Rows per run: 10000. Per-seed raw outputs: `evaluation/phase9/raw/`. Cells show mean [min - max] across runs unless stated.

Each condition degrades the same family of runs differently; ground truth always comes from the generator, never from the degraded data.

- **base**: Default generator settings (0.4% missing, 0.1% spikes).
- **noise_high**: Extra Gaussian noise added to every non-input sensor, sd = the sensor's own robust one-step noise level (roughly doubles the short-term noise variance). Ground truth and true states untouched.
- **missing_10pct**: 10% of values missing at random plus longer gaps (3, 5, 10, 30 steps).
- **sensor_faults**: 10 injected sensor faults in normal periods (2 each: frozen, spike, drift, bias, disconnect) on non-input sensors.
- **ambient_shift**: Sudden persistent +6 C shift of the true ambient temperature half-way through the series (distribution shift).

## Headline metrics by condition

| Condition | Runs | Anomaly F1 | Anomaly FPR | Detection delay (steps) | Edge F1 (skeleton) | SHD | Root cause top-1 | Partial/optimal target met (oracle) | Safety violations |
|---|---|---|---|---|---|---|---|---|---|
| base | 4 | 0.94 [0.90 - 0.98] | 0.0026 [0.0000 - 0.0078] | 26.1 [13.8 - 45.2] | 0.90 [0.86 - 0.95] | 2.5 [2.0 - 3.0] | 95% | 17/18 (94%) | 0/18 |
| noise_high | 4 | 0.94 [0.90 - 0.97] | 0.0026 [0.0000 - 0.0079] | 35.0 [21.2 - 47.0] | 0.77 [0.70 - 0.83] | 5.5 [4.0 - 7.0] | 90% | 15/15 (100%) | 1/15 |
| missing_10pct | 4 | 0.94 [0.90 - 0.98] | 0.0023 [0.0000 - 0.0076] | 26.8 [16.2 - 44.8] | 0.82 [0.73 - 0.87] | 4.5 [3.0 - 6.0] | 90% | 18/18 (100%) | 0/18 |
| sensor_faults | 4 | 0.90 [0.83 - 0.95] | 0.0377 [0.0217 - 0.0648] | 26.1 [13.8 - 45.2] | 0.88 [0.83 - 0.92] | 3.0 [2.0 - 5.0] | 100% | 20/21 (95%) | 0/21 |
| ambient_shift | 4 | 0.85 [0.80 - 0.89] | 0.0012 [0.0002 - 0.0022] | 29.1 [15.4 - 46.2] | 0.90 [0.76 - 1.00] | 2.2 [0.0 - 5.0] | 85% | 18/18 (100%) | 0/18 |

Failed runs (exceptions), if any:

- none

## Condition: base

Default generator settings (0.4% missing, 0.1% spikes).

### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 0.99 [0.98 - 1.00] | 0.90 [0.83 - 0.97] | 0.94 [0.90 - 0.98] | 0.0026 [0.0000 - 0.0078] | 1.00 [1.00 - 1.00] | 26.1 [13.8 - 45.2] | 2.8 |
| threshold_3sigma (baseline) | 0.37 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.54 [0.53 - 0.54] | 0.7419 [0.7279 - 0.7523] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.0] | 68.0 |

### Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 95% | 100% | 0.97 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 85% | - | 0.93 |
| Baseline: correlation hub | 35% | 95% | 0.62 |


## Condition: noise_high

Extra Gaussian noise added to every non-input sensor, sd = the sensor's own robust one-step noise level (roughly doubles the short-term noise variance). Ground truth and true states untouched.

### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 0.99 [0.98 - 1.00] | 0.89 [0.82 - 0.96] | 0.94 [0.90 - 0.97] | 0.0026 [0.0000 - 0.0079] | 1.00 [1.00 - 1.00] | 35.0 [21.2 - 47.0] | 2.8 |
| threshold_3sigma (baseline) | 0.37 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.54 [0.53 - 0.54] | 0.7418 [0.7283 - 0.7512] | 1.00 [1.00 - 1.00] | 0.6 [0.0 - 1.4] | 83.8 |

### Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 90% | 100% | 0.95 |
| Baseline: most anomalous sensor | 100% | - | 1.00 |
| Baseline: earliest onset | 80% | - | 0.90 |
| Baseline: correlation hub | 35% | 95% | 0.63 |


## Condition: missing_10pct

10% of values missing at random plus longer gaps (3, 5, 10, 30 steps).

### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 0.99 [0.98 - 1.00] | 0.90 [0.83 - 0.97] | 0.94 [0.90 - 0.98] | 0.0023 [0.0000 - 0.0076] | 1.00 [1.00 - 1.00] | 26.8 [16.2 - 44.8] | 3.0 |
| threshold_3sigma (baseline) | 0.37 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.54 [0.53 - 0.54] | 0.7424 [0.7290 - 0.7526] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.0] | 64.0 |

### Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 90% | 100% | 0.94 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 90% | - | 0.95 |
| Baseline: correlation hub | 35% | 95% | 0.61 |


## Condition: sensor_faults

10 injected sensor faults in normal periods (2 each: frozen, spike, drift, bias, disconnect) on non-input sensors.

### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 0.91 [0.85 - 0.95] | 0.90 [0.83 - 0.97] | 0.90 [0.83 - 0.95] | 0.0377 [0.0217 - 0.0648] | 1.00 [1.00 - 1.00] | 26.1 [13.8 - 45.2] | 5.5 |
| threshold_3sigma (baseline) | 0.36 [0.36 - 0.37] | 1.00 [1.00 - 1.00] | 0.53 [0.53 - 0.54] | 0.7525 [0.7344 - 0.7617] | 1.00 [1.00 - 1.00] | 0.3 [0.0 - 1.0] | 71.5 |

### Root-cause ranking

20 fault episodes pooled over 4 runs; 10 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 100% | 100% | 1.00 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 85% | - | 0.93 |
| Baseline: correlation hub | 30% | 95% | 0.60 |

### Sensor-fault diagnostics

| Injected fault | Injected | Corrected by ingestion | Flagged by diagnostics | Right kind | Anomaly engine alarmed | Threshold baseline alarmed | Propagation verdicts on matches |
|---|---|---|---|---|---|---|---|
| frozen | 8 | - | 8/8 | 8/8 | 1/8 | 7/8 | - |
| spike | 7 | 7 | 0/7 | 0/7 | 0/7 | 6/7 | - |
| drift | 7 | - | 5/7 | 5/7 | 6/7 | 7/7 | ambiguous_leaf: 3, inconsistent_with_physical: 2 |
| bias | 8 | - | 7/8 | 5/8 | 5/8 | 8/8 | inconsistent_with_physical: 2, ambiguous_leaf: 2, corroborated_physical: 1 |
| disconnect | 7 | - | 7/7 | 7/7 | 0/7 | 7/7 | - |

Spurious flags (not near an injection, lying wholly in healthy rows): 4 over 27680 healthy rows (0.14 per 1000).

Read with `docs/data_quality.md`: only some faults are distinguishable from a physical change; the table shows how many the diagnostics caught here, not a guarantee.


## Condition: ambient_shift

Sudden persistent +6 C shift of the true ambient temperature half-way through the series (distribution shift).

### Anomaly detection

| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |
|---|---|---|---|---|---|---|---|
| ensemble | 1.00 [0.99 - 1.00] | 0.75 [0.67 - 0.80] | 0.85 [0.80 - 0.89] | 0.0012 [0.0002 - 0.0022] | 1.00 [1.00 - 1.00] | 29.1 [15.4 - 46.2] | 1.8 |
| threshold_3sigma (baseline) | 0.33 [0.32 - 0.34] | 1.00 [1.00 - 1.00] | 0.49 [0.49 - 0.50] | 0.8752 [0.8492 - 0.9019] | 1.00 [1.00 - 1.00] | 0.0 [0.0 - 0.0] | 22.8 |

### Root-cause ranking

20 fault episodes pooled over 4 runs; 0 false incidents.

| Ranker | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Engine (rank_root_causes) | 85% | 100% | 0.93 |
| Baseline: most anomalous sensor | 90% | - | 0.95 |
| Baseline: earliest onset | 85% | - | 0.93 |
| Baseline: correlation hub | 45% | 95% | 0.69 |
