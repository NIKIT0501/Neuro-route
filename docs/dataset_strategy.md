# Dataset Strategy

> Status: **PROPOSED**. No dataset or generator exists yet.

## Approach

**Synthetic-first.** Real systems never publish their true causal graph, so we cannot score discovery on them. We generate data from a **known structural causal model (SCM)**, then inject faults. Ground truth is exact and the dataset is reproducible from a seed. Public data is a secondary, illustrative check only.

## Demo scenario: cloud web service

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

### Ground-truth edges (lag in steps)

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

### Built-in traps

- **Confounder:** `cpu_util` and `db_queue_depth` correlate strongly through `request_rate` but have no edge.
- **Downstream symptom:** `error_rate` is the most anomalous variable but not a cause.

### Injected failures (labelled)

| ID | Fault | True root cause | Best minimal fix |
|---|---|---|---|
| F1 | Bad deploy introduces memory leak (growing `memory_usage` slope) | `deploy_event → memory_usage` | Restart service, modelled as `do(memory_usage = baseline)` |
| F2 | Cache invalidation (`cache_hit_ratio` drops) | `cache_hit_ratio` | Increase `db_pool_size` (mitigation) |
| F3 | Traffic surge (`request_rate` ×2.5) | `request_rate` | Increase `replica_count` |

Events table logs deploys, scaling and config actions, including a few past interventions used for held-out validation.

## Reproducibility

- Generator signature: `generate(scenario, seed, n_steps) → (metrics_df, events_df, metadata, truth)`.
- `truth` = JSON with edges (source, target, lag, sign, coefficient), fault windows, root causes and the best intervention.
- Same seed → byte-identical CSVs. Seeds and config stored in the AnalysisRun.
- Generated files go to `datasets/` (git-ignored if large); only the generator and the seed list are committed.

## Evaluation protocol

1. **Calibration scenario** (separate seed/scenario) to tune score weights and thresholds.
2. **Test scenarios** (F1–F3 with unseen seeds) for reported numbers.
3. **Robustness runs:** vary noise level, series length, and add one mildly non-linear edge to show degradation honestly.
4. Metrics: edge precision/recall/F1, SHD, root-cause top-1/top-3, recommendation success in the true simulator, and the same for the correlation baseline.

## Secondary datasets (optional, illustrative)

Use only if time permits; each must be checked for licence and format before use: SKAB (industrial anomaly benchmark), Tennessee Eastman process, RCAEval (microservice RCA benchmarks), NAB (generic anomaly series). They have labels for anomalies but little or no true causal graph, so they support the anomaly stage and qualitative RCA, not graph scoring.
