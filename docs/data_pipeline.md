# Phase 2 — Data Engineering & Pipeline

Reliable, reproducible data foundation for the causal-AI system. **No anomaly detection or causal discovery lives here** — labels and ground truth exist only for later evaluation.

## 1. Synthetic industrial system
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

## 2. Scenarios
`cooling_degradation`, `hydraulic_pressure_loss`, `bearing_degradation`, `sensor_malfunction`, `multi_fault` (cooling + bearing interacting), `preventive_maintenance` (shutdown = do(load=0) for 30 steps, faults reset). Default schedule places them at fractions 0.07 / 0.24 / 0.40 / 0.58 / 0.72 / 0.93 of the run; the rest is normal operation.

## 3. Ground truth & labels (evaluation only)
- `GET /datasets/{id}/ground-truth`: edges (source, target, lag, coefficient, kind), fault effects, episodes with start/end, root cause, affected variables, recommended fix, and documented simplifications.
- Labels file: `episode_id, scenario, is_abnormal, fault_*_severity`. Never used as a feature; `leakage_checks` in the quality report enforces this.

## 4. Injected data-quality issues (default on)
Missing cells (0.4%), gaps of 3/4/5/20 steps, isolated spikes (10–20× the std of the first difference), 5 duplicate rows. Disable with `inject_quality_issues=false` / `--clean-data`.

## 5. Pipeline
1. **Validate** (`validation/`): required `timestamp`, parseable and sorted timestamps, duplicates, non-numeric / infinite / out-of-range values, constant / all-missing columns, irregular sampling, high missing rate. Errors reject the dataset (HTTP 422 with `issues`); warnings are reported.
2. **Clean** (`preprocessing/cleaning.py`): sort, drop duplicate timestamps, nullify physically impossible values, regularise the time grid, forward-fill gaps ≤ 5 steps (longer gaps stay missing and are reported). Outliers are flagged with a centred Hampel filter; **only isolated (≤ 2 step), extreme (z > 12) spikes whose neighbours agree are corrected**. Step changes, sustained shifts and genuine failures are preserved.
3. **Features** (`preprocessing/features.py`): strictly causal (trailing windows, positive shifts). Per variable: `roll_mean_10`, `roll_std_10`, `ma_60`, `roc_1`, `lag_1..3`; plus health indicators `health__cooling|hydraulic|bearing|thermal` (NaN while the motor is stopped). 81 feature columns.
4. **Scaling** (`preprocessing/scaling.py`): invertible median/MAD `RobustScaler`; the processed table keeps original units, scaler parameters are stored in metadata.
5. **Quality report** (`ingestion/quality.py`): counts, missing, duplicates, coverage, normal/abnormal/maintenance/transition split, scenario and event distributions, cleaning actions, leakage checks.

## 6. Storage (`backend/datasets/`, git-ignored)
```
raw/{id}_metrics.csv  raw/{id}_events.csv  raw/{id}_labels.csv
processed/{id}_processed.csv      # cleaned metrics + features
metadata/{id}.json                # quality report, ground truth, scenarios, scaler, config
metadata/neuroroute.db            # SQLite registry (datasets, system_variables)
```
IDs match `^ds_[0-9a-f]{12}$` (path-traversal guard). CSV is used; Parquet was not added to avoid a `pyarrow` dependency on Python 3.14.

## 7. API (`/api/v1/datasets`)
`POST /generate`, `POST /upload` (multipart, `metrics_file` + optional `events_file`, 25 MB limit), `GET /`, `GET /{id}`, `GET /{id}/preview?source=raw|processed|events|labels&rows&offset`, `GET /{id}/statistics` (includes quality report), `GET /{id}/ground-truth`.
Errors use one envelope: `{error, message, detail, issues}` — 400, 404, 413, 422.

## 8. Commands (from `backend/`, Windows)
```
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m app.data.generate --seed 42 --n-steps 10000
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## 9. Limitations
- Linear Gaussian SCM; real plants have non-linearities and non-stationarity.
- Lags are in steps, not seconds; changing `step_seconds` does not rescale physics.
- Processed CSVs are large (81 feature columns).
- Phase 2 tests ran on Python 3.13 in the sandbox; target runtime is 3.14.
- DoWhy 0.14 and ruptures require Python < 3.14 and causal-learn / tigramite list no 3.14 support — a Phase 3 decision.
