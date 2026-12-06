# Intervention engine evaluation (intervention_fresh)

Seeds: [2002, 3003, 7007, 8008, 9009]. No Phase 5 setting was tuned on these seeds. Caveat: the Phase 4 graph discovery was developed while inspecting 2002 and 7007 (3003 was a smoke test); 8008 and 9009 were Phase 4 held-out seeds.

## Summary

| Metric | Value |
|---|---|
| Incidents evaluated | 25 (optimal 12, partial 10, infeasible 3) |
| ...with a real physical deviation / measurement-only artefact (oracle) | 20 / 5 |
| Measurement artefacts: engine recommended an unnecessary action / took no action | 2 / 3 |
| Optimization feasibility rate, status optimal (all incidents) | 48% |
| ...real physical problems only | 50% |
| Oracle-feasible rate, real problems (a candidate truly meets every target) | 50% |
| **Target achievement, status optimal (oracle-verified)** | 100% |
| False-assurance rate, status optimal (engine says met, oracle says not) | 0% |
| **Target achievement, status partial (reachable targets, oracle-verified)** | 40% |
| Partial: mean reduction of the worst true deviation | 79% |
| Infeasible claims on real problems confirmed by the oracle | - |
| Baseline forecast MAE, 30 steps, % of nominal (engine) | 3.20 |
| Baseline forecast MAE, 30 steps, % of nominal (persistence) | 3.31 |
| Engine vs oracle baseline error, % of nominal (model error) | 1.85 |
| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | 3.65 |
| Intervention effect error, mean abs, % of nominal | 1.68 |
| Intervention effect error, median abs, residual-sigma units | 0.08 |
| Effect sign accuracy | 91% |
| Cost vs restore-all-to-nominal (ratio, both meet target) | 0.42 |
| Cost vs best-improvement-ignoring-cost (ratio) | 0.53 |
| Restore-all-to-nominal meets target (oracle, real problems) | 35% |
| Stability: same selected variables across ensemble seeds | 100% |
| Stability: cost range across ensemble seeds, % | 0.4 |

## Per incident

| Incident | Root candidates | Status | Selected | Cost | Pred. met | P(met) | Oracle met | Oracle feasible | Real physical problem | Effect err (%nom) | Sign acc |
|---|---|---|---|---|---|---|---|---|---|---|---|
| seed2002/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 7.6 | True | 1.00 | True | True | True | 0.71 | 100% |
| seed2002/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.4 | True | 1.00 | True | True | True | 0.12 | 100% |
| seed2002/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 6.6 | False | 0.00 | True | False | True | 0.12 | 100% |
| seed2002/incident_4 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 13.0 | True | 0.80 | True | True | False | 0.13 | 100% |
| seed2002/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 13.1 | False | 0.00 | True | False | True | 0.12 | 100% |
| seed3003/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 8.5 | True | 1.00 | True | True | True | 4.23 | 90% |
| seed3003/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.2 | True | 1.00 | True | True | True | 3.45 | 89% |
| seed3003/incident_4 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 8.8 | False | 0.00 | True | False | True | 2.45 | 91% |
| seed3003/incident_6 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 13.8 | True | 1.00 | True | True | False | 2.39 | 92% |
| seed3003/incident_8 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 15.3 | False | 0.00 | True | False | True | 2.53 | 91% |
| seed7007/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 11.0 | True | 0.93 | True | True | True | 3.83 | 80% |
| seed7007/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.2 | True | 0.90 | True | True | True | 4.02 | 79% |
| seed7007/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 4.3 | False | 0.00 | False | False | True | 3.00 | 82% |
| seed7007/incident_4 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 3.06 | 82% |
| seed7007/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.7 | False | 0.00 | False | False | True | 3.49 | 83% |
| seed8008/incident_1 | coolant_flow_lpm, motor_temp_c | optimal | coolant_flow_lpm | 7.6 | True | 0.80 | True | True | True | 1.15 | 90% |
| seed8008/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.0 | True | 0.90 | True | True | True | 0.94 | 90% |
| seed8008/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 3.8 | False | 0.00 | False | False | True | 0.92 | 91% |
| seed8008/incident_5 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 0.76 | 91% |
| seed8008/incident_7 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.7 | False | 0.00 | False | False | True | 0.87 | 91% |
| seed9009/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 11.7 | True | 1.00 | True | True | True | 0.81 | 90% |
| seed9009/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.0 | True | 0.93 | True | True | True | 0.79 | 90% |
| seed9009/incident_3 | motor_vibration_mm_s, power_kw | partial | load_setpoint_pct, coolant_flow_lpm | 4.3 | False | 0.00 | False | False | True | 0.62 | 91% |
| seed9009/incident_4 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 0.68 | 91% |
| seed9009/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.8 | False | 0.00 | False | False | True | 0.72 | 91% |
