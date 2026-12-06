# Confidence and reliability engine (Phase 6)

Code: `backend/app/reliability/` (`sensors.py`, `confidence.py`, `recommendation.py`). Endpoints: `GET /causal-runs/{id}/reliability`, `POST /causal-runs/{id}/reliability/recommendation`, `GET /causal-runs/{id}/sensor-diagnostics`.

## What it is - and is not
An **evidence index**, not a probability. Each signal is a measured quantity mapped to 0-1 by a documented piecewise-linear ramp (`ramp(x, poor, good)`). A component's score is the geometric mean of its signals (one terrible signal pulls the score down), hard caps can only lower the level, and the **overall level is the weakest component**. Levels: `high` >= 0.75, `medium` >= 0.5, `low`, and `insufficient` when the evidence needed does not exist (for example, no discovered edge connects the incident's variables - 35 of the 108 incidents in the evaluation - or fewer than 500 healthy baseline rows). Causal statements are always labelled hypotheses.

## Components (assessed separately, never averaged away)
| Component | Signals (examples) | Typical caps |
|---|---|---|
| `data_quality` | share of affected rows on the incident's variables, frozen/gap/spike flags, propagation verdicts | sensor-fault suspicion -> low |
| `anomaly_detection` | alarm persistence, excess over threshold, held-out calibration exceedance ratio | - |
| `causal_structure` | edge bootstrap confidence, lag confidence, `supported` share, baseline rows | no edge among the incident variables, or < 500 baseline rows -> insufficient; an unstable edge -> medium |
| `root_cause` | score margin to the runner-up, persistence, sensor-fault verdict | near-tie between hypotheses -> low/medium |
| `intervention_prediction` | decision certainty (bootstrap share meeting the target), extrapolation vs the no-action forecast, in-sample backtest skill vs persistence, share of tentative edges, direction consistency | model worse than persistence -> low; tentative edges -> medium; measurement-suspect target -> low |
| `optimization` | optimizer status, robust probability, (optional) selection stability across ensemble seeds | partial -> medium; compensating or measurement-suspect option -> low; infeasible -> low |

## What the evaluation showed (`evaluation/comparison_report.md`, seeds 75757-78787, oracle-verified)
* **Run-level confidence separates root-cause correctness only weakly**: top-1 correct in 31/31 `high`, 8/12 `medium`, 28/29 `low`, 25/28 `insufficient`. Not monotonic; do not read it as calibrated.
* **Recommendation-level confidence is conservative and not discriminating**: of 108 incidents, 1 was `high`, 0 `medium`, 72 `low`, 35 `insufficient`. Of the 68 `low` recommendations that were actually made (the other 4 `low` were `infeasible` incidents), 66 met their targets in the oracle. The level therefore under-states how often recommendations work on this simulator. It produced **no false assurance** (the single `high` met its target), but a level that is almost always `low` carries little information.
* Why: the remaining `low` is driven by the "compensating option" cap, which fires whenever an option offsets a persistent shift through other variables - nearly always in a fault state - and by the partial-status score. That cap's wording dates from the fixed-offset engine (Phase 5), whose over-optimism was fixed in Phase 7 (`optimization_engine.md`). It was **not** re-tuned after the final evaluation.
* History (`evaluation/phase9/round1_confidence_finding.md`): round 1 showed *no* `high`/`medium` at all; the margin and runner-up signals were removed from the score because the optimizer returns the smallest effective option, so both are near zero by construction. Round 2 on new seeds is what is reported above.

## Known limits
* Levels are evidence indices; no probability calibration was achieved. The backtest is in-sample and labelled as such.
* Hidden confounders and model misspecification are not covered. Thresholds are conventions.
* Suggested next step (not done): replace the stale cap by a check against the measured offset reliability, then re-evaluate on fresh seeds.
