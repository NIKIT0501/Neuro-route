# Data quality and sensor-fault layer (Phase 6)

Code: `backend/app/reliability/sensors.py`; endpoint `GET /causal-runs/{id}/sensor-diagnostics`. Ingestion (`docs/data_pipeline.md`) cleans first (short gaps interpolated, spikes replaced); this layer looks at what remains.

## What it checks
| Check | Rule | Notes |
|---|---|---|
| Frozen / filled | >= 8 identical consecutive readings on a variable that normally changes every step | variables that repeat exactly > 20 % of the time in the reference slice are skipped; forward-filled gaps look the same |
| Gap | >= 8 consecutive NaNs still present after cleaning (new in Phase 9) | shorter gaps are interpolated by ingestion and cannot be seen here |
| Spike | step > 10 robust sigma that returns next step | **ingestion already replaces most spikes**, so the cleaned data rarely shows one; the count ingestion corrected is reported per variable (`spikes_corrected`) with a warning |
| Level shift / drift | rolling mean (30 rows) of the context-residual z > 3 for >= 40 rows; onset <= 20 steps = shift, else drift | needs the operating-context model |
| Missing share | raw missing fraction > 2 % | from ingestion metadata |
| Propagation check | do the discovered children of the shifted variable move as the edges predict? | verdicts below |

Plant inputs (`load_setpoint_pct`, `ambient_temp_c`) are not treated as sensors.

## Propagation verdicts - and what they cannot tell you
* `corroborated_physical`: all downstream variables moved as predicted. Supports a physical change; **not proof**.
* `inconsistent_with_physical`: none moved. A sensor fault is suspected **or the edges are wrong**.
* `weakly_corroborated`: mixed.
* `ambiguous_leaf`: no reliable downstream variable. **A biased or drifting sensor cannot be told apart from a real change with this data**; an independent measurement is required. The API says so in the explanation text.

Not distinguishable (explicit): a calibration bias or drift in a leaf sensor vs a real change; faults present during the reference period; the same fault on several sensors at once; slow drift shared by all sensors; frozen vs forward-filled gaps.

## Measured (`evaluation/robustness_report.md`, condition `sensor_faults`, 4 new seeds, 10 injected faults per run)
| Injected | n | Corrected by ingestion | Flagged by diagnostics | Right kind | Anomaly engine alarmed | 3-sigma threshold alarmed |
|---|---|---|---|---|---|---|
| frozen | 8 | - | 8/8 | 8/8 | 1/8 | 7/8 |
| spike | 7 | 7/7 | 0/7 | 0/7 | 0/7 | 6/7 |
| drift | 7 | - | 5/7 | 5/7 | 6/7 | 7/7 |
| bias | 8 | - | 7/8 | 5/8 | 5/8 | 8/8 |
| disconnect | 7 | - | 7/7 | 7/7 | 0/7 | 7/7 |

Spurious flags in healthy rows: 4 over 27,680 rows. Take-aways: freezing and disconnection are caught by diagnostics but **missed by the anomaly engine** (by design it monitors values, not repetition); drift/bias are alarmed by the anomaly engine and propagation verdicts were mostly `ambiguous_leaf` or `inconsistent_with_physical`, with one `corroborated_physical` on an injected bias - a wrong "physical" call is possible. Sensor-fault injections lowered anomaly precision (FPR 3.8 % vs 0.3 % base) and produced 10 false incidents over 4 runs.
