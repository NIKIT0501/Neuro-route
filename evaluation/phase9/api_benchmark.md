# Performance report

Run on seed 73737 as part of Phase 9 (final code). Linux sandbox, 2 vCPU, Python 3.13.

## Environment

- Python 3.13.18 on Linux-6.18.44-fc-v1252-x86_64-with-glibc2.39, 2 CPU(s)
- numpy 2.5.5, pandas 3.1.2
- Dataset: synthetic, seed 73737, 10000 rows; incident benchmarked: incident_1; optimizer status `partial` after 784 simulations
- Process peak RSS at the end: 227 MB (Linux `ru_maxrss`; None on Windows)

## Stage timings (single run, wall clock)

| Stage | Seconds (no tracing) | Peak Python allocation (MB, separate traced pass) | RSS after (MB) |
|---|---|---|---|
| data generation + processing (validate, clean, features) | 0.223 | 19.2 | 138.0 |
| anomaly detection: fit baseline | 0.018 | 4.0 | 138.0 |
| anomaly detection: detect (3 methods) | 0.127 | 9.5 | 139.0 |
| causal discovery (20 bootstrap resamples) | 0.557 | 10.9 | 143.0 |
| root-cause ranking | 0.027 | 1.5 | 143.0 |
| structural model fit + anchor (30-member bootstrap) | 0.033 | 0.5 | 143.0 |
| simulation: baseline (point + 30-member ensemble) | 0.01 | 0.7 | 143.0 |
| simulation: one what-if (point + ensemble) | 0.007 | 0.7 | 143.0 |
| optimization (full search) | 2.273 | 17.7 | 148.0 |
| sensor diagnostics | 0.027 | 3.8 | 148.0 |

Timings and memory come from two separate passes of the same code, because tracemalloc slows allocation-heavy stages several-fold.

## API latency and throughput (in-process TestClient, no network)

| Endpoint | Cold (s) | n | Mean (ms) | P95 (ms) | Max (ms) | Throughput (req/s) |
|---|---|---|---|---|---|---|
| POST /datasets/generate | 0.87 |  |  |  |  |  |
| POST /datasets/{id}/anomaly-runs | 0.21 |  |  |  |  |  |
| POST /datasets/{id}/causal-runs | 1.11 |  |  |  |  |  |
| POST /causal-runs/{id}/optimizations (first call: engine build + search; repeats served from the engine cache) | 2.32 | 3 | 6.2 | 6.7 | 6.7 | 162.1 |
| POST /causal-runs/{id}/comparisons |  | 3 | 18.0 | 18.4 | 18.4 | 55.5 |
| POST /causal-runs/{id}/reliability/recommendation (first call, after the optimization above) | 0.06 | 3 | 31.1 | 31.4 | 31.4 | 32.2 |
| GET /causal-runs/{id}/reliability |  | 30 | 9.1 | 10.4 | 10.9 | 109.7 |
| GET /causal-runs/{id}/sensor-diagnostics |  | 30 | 4.4 | 5.2 | 5.5 | 226.9 |
| GET /causal-runs/{id}/dashboard (optimization memoised) |  | 30 | 41.6 | 52.3 | 58.8 | 24.1 |
| GET /causal-runs/{id}/graph |  | 30 | 5.3 | 6.1 | 8.8 | 188.6 |
| GET /causal-runs/{id}/root-causes |  | 30 | 4.7 | 5.7 | 6.0 | 211.6 |
| GET /causal-runs/{id}/simulations (DB query) |  | 30 | 4.4 | 5.1 | 6.8 | 229.1 |
| GET /datasets (DB query) |  | 30 | 3.4 | 3.9 | 4.0 | 297.1 |
| GET /health |  | 30 | 2.7 | 2.8 | 3.1 | 375.1 |
| API failure rate over 30 GETs | | 30 | | | | failures: 0 |
