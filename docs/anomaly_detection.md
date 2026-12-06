# Phase 3 — Anomaly Detection Engine

Detects *that* and *when* a sensor misbehaves. It does **not** say *why* (root cause is Phase 4).
Code: `backend/app/anomaly/` (engine), `services/anomaly_service.py`, `api/routes/anomalies.py`.

## 1. Architecture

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

## 2. Algorithms and why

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

## 3. Feature usage (Phase 2 pipeline)

The engine reads the processed CSV. Alarms use clean metric values; Phase 2 features enrich each anomaly's `related_features`: `{var}__roll_mean_10`, `{var}__roc_1`, `health__*`, and the `{var}__ma_60` baseline before onset.

## 4. No-leakage guarantees

- Trailing windows only; alarms are emitted only after the training window.
- `AnomalyEngine` has no label parameter; labels are read by the service after detection.
- Scalers/models fit on the training window only.
- Tests: truncating the future changes no past alarm; data after the training window does not affect fitting; seeds give identical output.

## 5. Out-of-context guard

If a context variable leaves its training range ± 6 training std (e.g. planned shutdown), alarms are suppressed, plus a 60-step settle. A report note appears when > 25% of rows are suppressed.

## 6. Anomaly types

`spike`/`drop` (≤ 2 steps), `level_shift` (< 60 steps), `drift` (plateau reached after ≥ 25% of duration), `persistent_deviation` (≥ 60 steps), `collective` (multivariate). `contextual = true` when the raw value is in normal range (|global z| < 4) but the residual is not.

## 7. Severity (not failure probability)

`ratio = peak evidence / alarm threshold` (univariate: |residual z| / 4; multivariate: distance / threshold).

| Severity | Ratio (configurable) |
|---|---|
| LOW | < 2 |
| MEDIUM | ≥ 2 |
| HIGH | ≥ 4 |
| CRITICAL | ≥ 8 |

Episodes lasting ≥ 60 steps are escalated one level (cap CRITICAL). Set via `config.severity`.

## 8. API (`/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| POST | `/datasets/{dataset_id}/anomaly-runs` | run detection (201; body optional: `config`, `evaluate`) |
| GET | `/datasets/{dataset_id}/anomaly-runs` | list runs |
| GET | `/anomaly-runs/{run_id}` | run summary + report notes |
| GET | `/anomaly-runs/{run_id}/anomalies` | filter: `severity`, `min_severity`, `variable`, `method`, `anomaly_type`, `start`, `end`; `sort`=time\|severity\|score; `limit` 1–500, `offset` |
| GET | `/anomaly-runs/{run_id}/statistics` | counts by severity / method / sensor / type |
| GET | `/anomaly-runs/{run_id}/evaluation` | method comparison (404 if not evaluated) |

Errors use the existing envelope `{error, message, detail, issues}`: 400 (engine error), 404 (unknown dataset/run), 422 (validation).

## 9. Evaluation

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

## 10. Limitations

- Synthetic, linear-Gaussian generator resembles the engine's assumptions; real data will score lower.
- Only 5 fault episodes per dataset; per-scenario numbers are noisy.
- Injected measurement spikes are labelled normal, so correct flags count as false positives.
- Latency is measured against the label threshold, not the physical onset.
- Defaults were tuned on 8 seeds; use held-out numbers.
- Needs ~300+ clean training rows; short windows reduce recall.
- Context variables are an explicit config list (load, ambient), not discovered.
- IsolationForest is weak here. Co-occurring sensors in explanations are **not** causal statements.

## 11. Python 3.14 / Windows notes

- Default install needs only numpy/pandas (already in `requirements.txt`). `requirements-optional.txt` adds scikit-learn for `iforest` only; verify a cp314 wheel installs before relying on it.
- Change-point libraries (`ruptures`) lack Python 3.14 support and were not used.
- The Windows Code Integrity block on `pandas/_libs/tslibs/fields.cp314-win_amd64.pyd` is an environment issue. It was not touched or bypassed; resolve with your administrator or an allowed Python build. **Nothing in Phase 3 was run on your Windows machine** — all test numbers come from a Linux sandbox (Python 3.13).

## 12. How to run

```powershell
cd backend
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m app.anomaly.run --seed 42 --out-dir ..\evaluation
.venv\Scripts\python.exe -m app.anomaly.run --seed 1001 2002 3003 --out-dir ..\evaluation
.venv\Scripts\python.exe -m uvicorn app.main:app --reload   # then /docs
```
