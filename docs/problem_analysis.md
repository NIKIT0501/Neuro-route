# Problem Analysis — SNH-AI-01 CausalTwin

> Status: **PROPOSED** (Phase 1 planning). Nothing here is implemented yet.

## 1. Core problem

Operators of complex systems get alerts (what is abnormal) but not explanations (why it is abnormal) or actions (what to change). Correlated metrics all light up at once; the loudest one is rarely the cause. NeuroRoute must find the **root cause**, simulate **what-if interventions**, and recommend the **smallest effective fix**, with an explanation a human can check.

## 2. Technical challenges

| Challenge | Why it is hard |
|---|---|
| Correlation ≠ causation | Shared drivers (e.g. traffic) make unrelated metrics move together |
| Time and lags | Causes precede effects by unknown delays; instant effects are ambiguous in direction |
| Heterogeneous data | Continuous metrics, binary/categorical events, different sampling rates |
| Non-stationarity | Failures change the system's behaviour, so "normal" statistics shift |
| Hidden variables | Unobserved confounders can fake edges |
| Little interventional data | Real systems rarely give clean experiments |
| Uncertainty | Discovered graphs on short noisy data are unstable |
| Trust | Output must say what is assumed and how sure it is |

## 3. Expected inputs

- **Metrics**: multivariate time series (CSV): `timestamp`, one column per variable.
- **Events** (optional CSV): `timestamp`, `event_type`, `target`, `value` (deploys, config changes, restarts, scaling actions).
- **Variable metadata** (optional JSON/CSV): role (`kpi`, `controllable`, `exogenous`), unit, allowed range, action cost.
- **User query**: which KPI is failing and the time window (or auto-detected).

## 4. Expected outputs

1. Detected anomaly windows with per-variable onset times.
2. Causal graph (directed, lagged edges with strength, lag, confidence).
3. Ranked root causes with evidence.
4. What-if results: KPI trajectory with vs without an intervention, with uncertainty band.
5. Recommended minimal intervention(s) with predicted recovery.
6. Plain-language explanation plus an assumptions list.

## 5. Functional requirements

- FR1 Upload/ingest metrics (+ optional events and metadata); validate schema.
- FR2 Preprocess: align timestamps, resample, impute small gaps, normalise.
- FR3 Detect anomalies per variable and for the KPI.
- FR4 Discover a lag-aware causal graph with edge confidence.
- FR5 Rank root causes using causal evidence, not correlation alone.
- FR6 Simulate `do(variable = value)` and report effect on KPI.
- FR7 Recommend the cheapest intervention that restores the KPI.
- FR8 Explain results in plain language and show the evidence.
- FR9 Generate reproducible synthetic data with known ground truth.

## 6. Non-functional requirements

- **Reproducibility**: every run is seeded and stores its config.
- **Honesty**: every causal claim carries confidence and listed assumptions.
- **Performance**: analysis of ≤15 variables × ≤10k rows in under ~60 s on a laptop.
- **Modularity**: each engine is testable without the web server.
- **Portability**: runs on Windows 11, Python 3.14, no GPU, no external services.
- **Simplicity**: SQLite, no Docker or message queue needed for the MVP.

## 7. Real-world use cases

- Cloud infrastructure: latency spike after a deploy (memory leak vs traffic vs cache).
- Manufacturing: scrap-rate rise (tool wear vs temperature vs raw-material batch).
- Energy: grid frequency drift (generation dip vs demand surge).
- Industrial IoT: sensor chain failures with cascading alarms.

## 8. Limitations and assumptions

- Causal conclusions are **conditional on assumptions** (listed in `causal_ai_strategy.md`): mainly no major unobserved confounders, correct lag range, and approximately stable mechanisms in normal operation.
- MVP models linear/additive relations; strong non-linearity is a known gap.
- Evaluation is mainly on synthetic data with known ground truth; real-data results are illustrative.
- The system recommends; it does not execute actions.

## 9. How NeuroRoute differs from anomaly detection / predictive maintenance

| Conventional | NeuroRoute |
|---|---|
| Flags *that* something is abnormal | Explains *why* via a causal graph |
| Ranks by deviation size or correlation | Ranks by **mechanism change + counterfactual recovery** |
| Predicts the future from the past | Answers "what if we change X?" (interventions) |
| Output: alert / risk score | Output: root cause + minimal action + uncertainty |
| Black-box score | Graph, evidence and assumptions shown to the user |
