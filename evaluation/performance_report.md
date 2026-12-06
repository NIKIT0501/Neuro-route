# Performance report

Measured by `python -m app.perf.benchmark --seed 42 --n-steps 10000` on the Linux sandbox (2 CPUs), synthetic data. Before the Phase 8 changes the same optimizer search on a 6,000-row dataset (seed 11) took 10.7-11.2 s per incident; after them 2.2 s with a bit-identical result (SHA-256 of the full serialised result equal; see tests/intervention/test_performance_equivalence.py). The before-numbers were measured earlier in this session on the same machine; the old code is not kept, so they cannot be re-run.

## Environment

- Python 3.13.18 on Linux-6.18.44-fc-v1252-x86_64-with-glibc2.39, 2 CPU(s)
- numpy 2.5.5, pandas 3.1.2
- Dataset: synthetic, seed 42, 10000 rows; incident benchmarked: incident_1; optimizer status `optimal` after 783 simulations
- Process peak RSS at the end: 225 MB (Linux `ru_maxrss`; None on Windows)

## Stage timings (single run, wall clock)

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

## API latency and throughput (in-process TestClient, no network)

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
