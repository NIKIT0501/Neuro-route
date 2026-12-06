# Phase 5 — Intervention Engine & What-If Simulation

Answers: *what happens if we intervene on a variable, which intervention reduces the detected failure, what does it
cost, what is the smallest effective one, and how sure are we?* Every number is a **model estimate under stated
assumptions**, never a guarantee. Phase 6 (frontend / final integration) is **not** implemented.
Code: `backend/app/intervention/`, `services/intervention_service.py`, `api/routes/interventions.py`, `schemas/intervention.py`.

## 1. Architecture

```
Phase 3 (anomaly run, ContextModel)      Phase 4 (CausalGraph, incidents, hypotheses)
              │                                        │
              └─────────────┬──────────────────────────┘
                            ▼
   InterventionEngine.build(frame, graph, incidents, context, guard, config, incident_id)
        1. anchor row  = incident start + 0.75 x duration  (or `anchor_at`)      -- "now"; later rows are never read
        2. StructuralModel.fit(rows <= anchor)  -- one lagged equation per node, on Phase 4 directed edges
        3. AnchorState  = recent history + hidden fault offsets + held inputs
        4. bootstrap ensemble of the coefficients (uncertainty)
                            │
   ┌────────────────────────┼─────────────────────────────┐
   ▼                        ▼                             ▼
 evaluate(do(...))      optimize()                    outcome()/explain
 (simulate, score)      (search + constraints)        (JSON for the API / a frontend)
        └────────── persisted as scenarios / simulations (SQLite + interventions/*.json) ──────────┘

 evaluation.py / run.py  <- the ONLY code that reads the true equations, true states or labels (after the engine answered)
```

| Module | Role |
|---|---|
| `config.py` | `FullConfig` = `SimulationConfig`, `SafetyConfig`, `CostModel`, `TargetSpec`, `OptimizerConfig`/`ObjectiveWeights` — all configurable, validated, illustrative |
| `model.py` | `StructuralModel`: equations, ensemble, hidden offsets, do-operator simulation |
| `fitting.py` | which rows may fit which equation (label-free: Phase 3 guard + Phase 4 incidents) |
| `interventions.py` | `InterventionSpec`, validation (ranges, move size, duplicates, incompatible pairs), resolution, cost |
| `risk.py` | anomaly score via the Phase 3 `ContextModel`, severity, residual risk |
| `engine.py` | facade: build, evaluate, outcome (series, targets, downstream, cost, confidence), safety |
| `optimizer.py` | smallest effective, cheapest, safe option; partial / infeasible handling |
| `explain.py` | templated explanations filled only from simulation outputs |
| `evaluation.py`, `run.py` | oracle scoring vs the known true equations; CLI |

Variables are **only** those of the project catalogue. Three are actuators: `load_setpoint_pct`, `coolant_flow_lpm`,
`hydraulic_pressure_bar`. Internal sensors accept `do()` only as an explicitly labelled *hypothetical*
(`allow_hypothetical`) and are never optimised or recommended; `ambient_temp_c` and the latent fault nodes cannot be
intervened on. No lubrication (or any other) variable is invented.

## 2. Causal simulation methodology

* **Structure** comes from the Phase 4 graph (directed, lag >= 1, supported or tentative edges). Coefficients are
  re-estimated here by ridge regression on rows up to the anchor; a variable's equation excludes incident windows where
  it is a hypothesised root cause (its mechanism changed), downstream equations keep them.
* **do-operator.** `do(X = x)` *replaces* the equation of X (its incoming edges and its hidden offset are cut) and the
  change travels only along the **outgoing** edges of X, with their lags. Intervening on a descendant does not move its
  ancestors (tested). Values are never edited downstream by hand and correlations are never "changed".
* **Held inputs.** Plant inputs (`ambient_temp_c`) and the operator-set load stay at their current level unless
  intervened on. Interventions may start later (`start_step`) and ramp (`ramp_steps`).
* **Hidden mechanism shifts.** If the last 20 one-step residuals of a node are significantly non-zero (t >= 3) they are
  treated as a persistent offset (e.g. a developing fault), kept over the horizon, and removed only if that node is
  itself intervened on. This is how `do(coolant_flow)` removes the cooling fault while `do(load)` does not.
* **Three kinds of values are kept apart:** *observed* (data up to now), *model-estimated* (the no-intervention
  forecast) and *simulated counterfactual* (under do()). Every series carries a `provenance` field.
* **Time horizon.** Default 120 steps (60 s each), checkpoints at 10/30/60/120 and a settling step.
* **Uncertainty.** A block-bootstrap ensemble (default 30 models, seeded) gives 5-95 % bands, the share of models that
  meet the target, paired effects vs the baseline, and an extrapolation flag when simulated states leave the training
  range. The bands cover **parameter** uncertainty only.
* **Anomaly score / "failure".** Phase 3 context-conditioned residual z-scores, measured against what is normal for the
  operating conditions at the anchor and in the direction of the observed failure (`target.context = frozen`; otherwise
  an anomaly could be "cured" merely by moving the operating point). Severity uses the Phase 3 thresholds. This is a
  deviation score, **not** a failure probability.

## 3. Structural equations

Per non-input variable `v` (noise-free expectation):

```
v[t] = c_v + a_v * v[t-1] + sum_p b_{v,p} * p[t - lag_{p->v}] + delta_v
```

`p, lag` = the discovered parents; `delta_v` = hidden offset (0 unless significant). Example fit (seed 1001, 6 of 9 shown;
"true" = (1 - ar) x generator coefficient, used only to check, never by the engine):

| Target | Parents (lag) | Fitted slopes | True slopes |
|---|---|---|---|
| motor_rpm | load (1) | 8.77 | 8.5 |
| coolant_temp_c | flow (1), ambient (1) | -0.22, 0.22 | -0.2, 0.2 |
| motor_temp_c | coolant_temp (2), rpm (1) | 0.71, 0.0061 | 0.56, 0.0048 |
| hydraulic_pressure_bar | rpm (1), load (2) | 0.046, 0.27 | 0.056, - |
| conveyor_speed_mps | pressure (1) | 0.0052 | 0.005 |
| production_output_upm | conveyor (1), pressure (3) | 7.98, 0.067 | 12.0, - |

Slopes are close, but autoregressive terms are attenuated by measurement noise (e.g. 0.49 fitted vs 0.7 true for
coolant flow) and weak or spurious extra edges exist (pressure <- load, output <- pressure). These are the sources of the
model error reported in section 8.

## 4. Optimization formulation

```
minimise   J = w_cost * cost / cost_scale + w_disruption * disruption + w_risk * residual_risk
over       a set of at most K interventions  { do(actuator_i = value_i) }
subject to operating range of every actuator                      (illustrative, configurable)
           |move| <= max_change_fraction x range                  (default 60 %)
           no duplicate variable; at most K interventions         (default K = 2, hard cap 3)
           no incompatible pair (e.g. load up + coolant flow down)
           predicted settled values within illustrative limits    (a limit already exceeded without action is
                                                                    reported as pre-existing, not blamed on the option)
           every target's settled excess deviation <= z_target    (default 3.0) in >= 80 % of the bootstrap models
```

* **cost** = per intervention `fixed + unit_cost x |move| / range / 0.1` — *synthetic effort points*, labelled as such;
  `unit_cost` defaults to the catalogue `action_cost` (load 1, coolant 2, pressure 3) and can be overridden.
* **disruption** = mean production shortfall caused by the intervention vs the no-intervention forecast, as a fraction
  of nominal output.
* **residual risk** = `0.5 max_t r_t + 0.5 mean_t r_t`, `r_t = 1 - exp(-(z_t - z_target)+ / (z_sat - z_target))`: 0 when the
  target is met, strictly increasing otherwise (so a bad option can be told from a worse one).
* **Search** is deterministic: do-nothing; per actuator and direction a 41-point grid towards the bound (point model);
  the smallest feasible magnitude is then widened in 10 % steps until the bootstrap criterion holds; combinations on a
  coarse grid, the best few verified with the ensemble. The result is **not** the largest improvement: once the target is
  met, cost and disruption only grow with the move, so the smallest robust move has the lowest `J`.
* **Infeasible / partial.** If no option meets every target the optimizer finds the largest jointly reachable target set,
  returns the cheapest option for it (`status = partial`) and lists every unreachable target with `z_best`, the actuators
  that have a causal path to it, and a reason (e.g. *a persistent shift in its own mechanism is not removable by any
  allowed actuator*; *reachable alone but not together within K interventions*). With nothing reachable: `infeasible`.

## 5. Scenario comparison

`POST /causal-runs/{id}/comparisons` returns, for **no intervention, scenario A, B, ... , combined, optimized**: predicted
series (central + band, per variable), anomaly-score change per target (now -> end, severity now -> end), downstream impact
with the causal edges used, cost, disruption, residual risk, objective, safety, confidence. Invalid options are listed in
`skipped` with the reason (impossible combinations are prevented, not simulated). `best` = lowest-objective option that
meets the targets safely and robustly, or `null`.

## 6. API (`/api/v1`, errors use the shared envelope `error / message / detail / issues`)

| Method | Path | Purpose |
|---|---|---|
| POST | `/causal-runs/{run_id}/scenarios` | create + validate a scenario (400 with `issues` codes if invalid) |
| GET | `/causal-runs/{run_id}/scenarios`, `/scenarios/{scenario_id}` | list / read scenarios |
| POST | `/scenarios/{scenario_id}/simulations` | what-if (`ensemble`, `horizon_steps`) -> baseline + outcome + explanation |
| POST | `/causal-runs/{run_id}/comparisons` | compare A/B (inline or saved), combined, optimized |
| POST | `/causal-runs/{run_id}/optimizations` | find the smallest effective safe option, or explain why none exists |
| GET | `/causal-runs/{run_id}/simulations` | history (`kind=whatif\|comparison\|optimization`, `limit`, `offset`) |
| GET | `/simulations/{simulation_id}` | stored result |
| GET | `/simulations/{simulation_id}/explanation` | explanation sections |

Issue codes: `empty`, `unknown_variable`, `not_intervenable`, `not_actuatable`, `outside_operating_range`,
`change_too_large`, `duplicate_variable`, `too_many_interventions`, `incompatible_combination`, `conflicting_values`.
Persistence: tables `intervention_scenarios`, `simulation_records`; payloads in `datasets/interventions/{scn_*,sim_*}.json`;
both are removed when the dataset is deleted.

## 7. Explainability

`explain.py` fills fixed templates with numbers taken from the simulation outputs: what was selected, the objective
split, the smallest-effective-move argument (point-model minimum, largest failing move, robustness margin), the
rejected alternatives with reason codes, the causal edges used, expected change per target (with band and severity),
constraints, uncertainty, the limitations list and a disclaimer. If an option only *compensates* for a persistent
hidden shift instead of removing it, the text says so. If a target is a leaf variable with a persistent shift (nothing
downstream to corroborate it), a **sensor-fault warning** is attached and confidence is lowered one level.

## 8. Evaluation (true equations used only for scoring)

**Oracle.** `evaluation.Oracle` re-simulates the *true* equations (noise-free) from the true physical state at the anchor, with
the true fault severities frozen at their anchor level and the same plant inputs as the engine. It is read only after the
engine has answered (enforced by a source-scan test). **Model performance** (engine vs oracle under identical assumptions)
is reported separately from **simulator assumptions** (oracle vs what actually happened next: load changes, fault growth, noise).
Incidents are the failure incidents Phase 4 finds (anchor at 75 % of the incident). Commands are in section 11; full per-incident
tables: `evaluation/intervention_tuned_summary.md`, `evaluation/intervention_fresh_summary.md` (+ `*_results.json`).

Seeds: **tuned** = 1001 (Phase 5 was developed looking at it; 5 incidents); **fresh** = 2002, 3003, 7007, 8008, 9009 (25 incidents; no Phase 5
setting was tuned on them, but Phase 4 discovery was developed on 2002/7007 and 8008/9009 were its held-out seeds).

| Metric | Tuned (1 seed) | Fresh (5 seeds) |
|---|---|---|
| Incidents: optimal / partial / infeasible | 3 / 2 / 0 | 12 / 10 / 3 |
| Real physical deviation / measurement-only artefact (oracle) | 4 / 1 | 20 / 5 |
| **Optimization feasibility** (status optimal), real problems | 50% | 50% |
| Oracle-feasible (some candidate truly meets every target), real problems | 50% | 50% |
| **Target achievement** of recommendations with status optimal (oracle) | 100% | 100% |
| False assurance, status optimal | 0% | 0% |
| **Target achievement of status partial** (reachable targets, oracle) | 100% | 40% |
| Partial: mean reduction of the worst true deviation | 94% | 79% |
| Measurement artefacts: unnecessary action / no action | 1 / 0 | 2 / 3 |
| **Cost vs restore-all-to-nominal** (ratio; both meet target) | 0.40 | 0.42 |
| Cost vs best-improvement-ignoring-cost (ratio) | 0.48 | 0.53 |
| Restore-all-to-nominal meets the target (oracle) | 50% | 35% |
| **Intervention effect error**, mean abs, % of nominal | 3.02 | 1.68 |
| Intervention effect error, median abs, residual-sigma units | 0.06 | 0.08 |
| Effect sign accuracy | 90% | 91% |
| **Prediction error**: engine vs oracle baseline, % of nominal (model error) | 2.65 | 1.85 |
| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | 3.40 | 3.65 |
| Baseline forecast MAE vs actual data, 30 steps: engine / persistence | 3.08 / 3.06 | 3.20 / 3.31 |
| **Stability**: same selected variables across 3 ensemble seeds / cost range | 100% / 0.2 % | 100% / 0.4 % |

Reading the numbers honestly:

* **Cooling and pressure incidents work** in every case: the recommended move meets the target in the oracle, at about 40 % of the
  cost of restoring everything to nominal (which itself reaches the target in only ~35% of real problems), and the optimizer is
  stable across ensemble seeds. The pressure-loss incident is usually handled by a *cheap load increase* (it lifts pressure
  through rpm) rather than by restoring the faulty actuator - a valid mitigation in the model that the oracle confirms, but it
  treats the symptom, not the fault (stated in the explanation).
> **Update (Phase 7):** the 40 % / 79 % figures in the next bullet describe the Phase 5 fixed-offset engine. With the adaptive offset, reachable targets were met in 95 % of partial cases on fresh seeds (39/41; fixed 33/42) and the worst true deviation fell by 91 % (fixed 87 %). The explanation given in that bullet (slope bias) turned out to be wrong: the cause was the 20-step window used to estimate the persistent offset. See `docs/optimization_engine.md`.

* **Bearing-wear / multi-fault incidents are not fully fixable** by the three actuators (vibration has no actuator path): the engine
  says so (`partial`) and lists what is unreachable. The partial option reduces the worst true deviation by ~79% on average, but reaches the
  threshold on the reachable targets in only 40% of fresh cases (the engine predicted success): the size of an *offsetting* move
  (derating load to cancel a persistent shift) depends on slope estimates that are biased by measurement noise, and the
  bootstrap band does not cover bias. Such options are therefore capped at confidence `low` and carry a warning.
* **Sensor malfunction** (measurement-only) cannot be told from a physical shift on a leaf variable: in 5 fresh incidents
  the physical state was already normal; the engine recommended an unnecessary action in 2 and took no action in 3. A sensor-fault warning and lower
  confidence are attached.
* **Forecast.** The no-intervention forecast is about as accurate as persistence over the real future (assumption gap
  dominates); the value of the engine is in the *effects of interventions*, which are estimated to ~1.68 % of nominal with the right sign 91% of the time.
* Limits of this evidence: synthetic data, 25 + 5 incidents, one oracle, a fixed anchor rule, and the assumption that faults stay at
  their anchor severity.

### Scenario comparison example (live API run, seed 11, incident_1 = cooling degradation)

| Option | Interventions | Target met (P) | Worst deviation now -> end | Cost | Disruption | Residual risk | Confidence |
|---|---|---|---|---|---|---|---|
| no_intervention | - | no (0.00) | 9.2 -> 9.2 | 0 | 0.0% | 0.50 | low |
| A restore cooling | coolant_flow_lpm 24.5882->40 | yes (1.00) | 9.2 -> 0.6 | 6.137 | 0.0% | 0.00 | medium |
| B derate load | load_setpoint_pct 85.4805->75.4805 | no (0.00) | 9.2 -> 9.2 | 2.25 | 13.4% | 0.50 | low |
| combined | coolant_flow_lpm 24.5882->40, load_setpoint_pct 85.4805->75.4805 | yes (1.00) | 9.2 -> 0.6 | 8.387 | 13.4% | 0.00 | medium |
| optimized | coolant_flow_lpm 24.5882->36.2882 | yes (1.00) | 9.2 -> 2.7 | 4.9 | 0.0% | 0.00 | medium |

`best` = optimized. The combined option adds a load cut that costs 13 % production for no extra benefit; scenario B alone does
not address the cooling fault (it lowers load, but the deviation is relative to the operating conditions at the anchor).


## 9. Limitations

* Linear, lagged, estimated from observational data with the Phase 4 structure; valid near conditions seen in training.
* Measurement noise attenuates autoregressive terms; weak/spurious edges survive discovery (see section 3).
* Hidden offsets are estimated from ~20 recent rows and assumed constant over the horizon; they may grow or heal.
* Plant inputs are held constant; load changes or fault growth after "now" are not forecast (see the assumption gap).
* A physical fault and a **sensor fault** on a leaf variable look the same (observed once: bearing-style recommendation
  for a sensor malfunction). The engine warns but cannot tell them apart.
* Do-interventions on a faulty actuator are read as *restoring* that variable (repair / bypass); whether that is physically
  possible is outside the model.
* Residual risk and severity are deviation scores, not failure probabilities. Bands cover parameter uncertainty only
  (no structural or confounding error). Ensemble size and seed affect the bands slightly.
* Costs, operating ranges, safety limits and incompatibility rules are illustrative placeholders; none is plant data.
* Synthetic data only: no claim is made for real plants. The hidden-confounder and weak-edge limits of Phase 4 carry over.

## 10. Dependencies and environment

No new dependencies (numpy, pandas, pydantic, SQLAlchemy, FastAPI, already required). Pure Python / numpy, so it works
on Python 3.14 and Windows wherever those wheels do. Nothing was run on Windows by the author: the Code Integrity block on
the pandas `.pyd` in the user's environment is untouched and no security policy is changed.

## 11. How to run

```powershell
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload            # then see /docs
.venv\Scripts\python.exe -m app.intervention.run --seeds 1001 --out-dir ..\evaluation --name intervention_tuned --stability
.venv\Scripts\python.exe -m app.intervention.run --seeds 2002 3003 7007 8008 9009 --out-dir ..\evaluation --name intervention_fresh --stability
.venv\Scripts\python.exe -m pytest tests\intervention
```

Typical flow: generate dataset -> `POST /datasets/{id}/causal-runs` -> `POST /causal-runs/{run}/optimizations` (or create
scenarios, simulate, compare) -> read `/simulations/{id}/explanation`.
