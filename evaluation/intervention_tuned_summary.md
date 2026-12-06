# Intervention engine evaluation (intervention_tuned)

Seeds: [1001]. Seed 1001 is the development seed of Phase 5: every design decision was made while looking at it, so these numbers are optimistic.

## Summary

| Metric | Value |
|---|---|
| Incidents evaluated | 5 (optimal 3, partial 2, infeasible 0) |
| ...with a real physical deviation / measurement-only artefact (oracle) | 4 / 1 |
| Measurement artefacts: engine recommended an unnecessary action / took no action | 1 / 0 |
| Optimization feasibility rate, status optimal (all incidents) | 60% |
| ...real physical problems only | 50% |
| Oracle-feasible rate, real problems (a candidate truly meets every target) | 50% |
| **Target achievement, status optimal (oracle-verified)** | 100% |
| False-assurance rate, status optimal (engine says met, oracle says not) | 0% |
| **Target achievement, status partial (reachable targets, oracle-verified)** | 100% |
| Partial: mean reduction of the worst true deviation | 94% |
| Infeasible claims on real problems confirmed by the oracle | - |
| Baseline forecast MAE, 30 steps, % of nominal (engine) | 3.08 |
| Baseline forecast MAE, 30 steps, % of nominal (persistence) | 3.06 |
| Engine vs oracle baseline error, % of nominal (model error) | 2.65 |
| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | 3.40 |
| Intervention effect error, mean abs, % of nominal | 3.02 |
| Intervention effect error, median abs, residual-sigma units | 0.06 |
| Effect sign accuracy | 90% |
| Cost vs restore-all-to-nominal (ratio, both meet target) | 0.40 |
| Cost vs best-improvement-ignoring-cost (ratio) | 0.48 |
| Restore-all-to-nominal meets target (oracle, real problems) | 50% |
| Stability: same selected variables across ensemble seeds | 100% |
| Stability: cost range across ensemble seeds, % | 0.2 |

## Per incident

| Incident | Root candidates | Status | Selected | Cost | Pred. met | P(met) | Oracle met | Oracle feasible | Real physical problem | Effect err (%nom) | Sign acc |
|---|---|---|---|---|---|---|---|---|---|---|---|
| seed1001/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 8.8 | True | 1.00 | True | True | True | 3.09 | 90% |
| seed1001/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 2.6 | True | 0.93 | True | True | True | 3.41 | 89% |
| seed1001/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 7.9 | False | 0.00 | True | False | True | 3.02 | 91% |
| seed1001/incident_5 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 14.1 | True | 0.90 | True | True | False | 2.95 | 91% |
| seed1001/incident_7 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 14.9 | False | 0.00 | True | False | True | 2.61 | 91% |
