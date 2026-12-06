# Intervention engine evaluation (heldout_fixed)

Seeds: [21212, 31313, 41414, 51515, 61616]. Synthetic data; the true equations are used only for scoring.

## Summary

| Metric | Value |
|---|---|
| Incidents evaluated | 26 (optimal 14, partial 10, infeasible 2) |
| ...with a real physical deviation / measurement-only artefact (oracle) | 21 / 5 |
| Measurement artefacts: engine recommended an unnecessary action / took no action | 3 / 2 |
| Optimization feasibility rate, status optimal (all incidents) | 54% |
| ...real physical problems only | 52% |
| Oracle-feasible rate, real problems (a candidate truly meets every target) | 52% |
| **Target achievement, status optimal (oracle-verified)** | 91% |
| False-assurance rate, status optimal (engine says met, oracle says not) | 9% |
| **Target achievement, status partial (reachable targets, oracle-verified)** | 60% |
| Partial: mean reduction of the worst true deviation | 87% |
| Infeasible claims on real problems confirmed by the oracle | - |
| Baseline forecast MAE, 30 steps, % of nominal (engine) | 2.64 |
| Baseline forecast MAE, 30 steps, % of nominal (persistence) | 2.80 |
| Engine vs oracle baseline error, % of nominal (model error) | 1.59 |
| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | 3.03 |
| Intervention effect error, mean abs, % of nominal | 1.81 |
| Intervention effect error, median abs, residual-sigma units | 0.12 |
| Effect sign accuracy | 91% |
| Cost vs restore-all-to-nominal (ratio, both meet target) | 0.43 |
| Cost vs best-improvement-ignoring-cost (ratio) | 0.54 |
| Restore-all-to-nominal meets target (oracle, real problems) | 47% |
| Stability: same selected variables across ensemble seeds | - |
| Stability: cost range across ensemble seeds, % | - |

## Per incident

| Incident | Root candidates | Status | Selected | Cost | Pred. met | P(met) | Oracle met | Oracle feasible | Real physical problem | Effect err (%nom) | Sign acc |
|---|---|---|---|---|---|---|---|---|---|---|---|
| seed21212/incident_2 | coolant_flow_lpm | optimal | coolant_flow_lpm | 7.6 | True | 1.00 | True | True | True | 3.37 | 90% |
| seed21212/incident_3 | hydraulic_pressure_bar, power_kw | optimal | hydraulic_pressure_bar | 13.2 | True | 1.00 | True | True | True | 3.35 | 90% |
| seed21212/incident_5 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 7.8 | False | 0.00 | True | False | True | 3.04 | 91% |
| seed21212/incident_6 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 13.7 | True | 1.00 | True | True | False | 2.44 | 91% |
| seed21212/incident_7 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 15.0 | False | 0.00 | True | False | True | 2.77 | 90% |
| seed31313/incident_2 | coolant_flow_lpm | optimal | coolant_flow_lpm | 2.8 | True | 1.00 | True | True | True | 1.33 | 91% |
| seed31313/incident_3 | coolant_flow_lpm | optimal | coolant_flow_lpm | 11.3 | True | 0.97 | True | True | True | 0.68 | 90% |
| seed31313/incident_5 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.4 | True | 1.00 | True | True | True | 0.96 | 90% |
| seed31313/incident_8 | motor_vibration_mm_s | partial | load_setpoint_pct, coolant_flow_lpm | 6.5 | False | 0.00 | True | False | True | 0.95 | 91% |
| seed31313/incident_9 | motor_temp_c | optimal | coolant_flow_lpm | 4.7 | True | 0.80 | True | True | False | 0.92 | 91% |
| seed31313/incident_11 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 11.5 | False | 0.00 | False | False | True | 0.85 | 91% |
| seed41414/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 9.0 | True | 1.00 | True | True | True | 3.72 | 81% |
| seed41414/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.4 | True | 1.00 | True | True | True | 3.94 | 79% |
| seed41414/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, coolant_flow_lpm | 4.5 | False | 0.00 | False | False | True | 2.96 | 82% |
| seed41414/incident_4 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 2.91 | 82% |
| seed41414/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 9.8 | False | 0.00 | False | False | True | 3.39 | 81% |
| seed51515/incident_1 | coolant_flow_lpm | optimal | coolant_flow_lpm | 8.5 | True | 1.00 | True | True | True | 0.09 | 100% |
| seed51515/incident_2 | hydraulic_pressure_bar | optimal | load_setpoint_pct | 3.2 | True | 0.83 | True | True | True | 0.13 | 100% |
| seed51515/incident_3 | motor_vibration_mm_s, motor_temp_c | partial | load_setpoint_pct, hydraulic_pressure_bar | 7.7 | False | 0.00 | True | False | True | 0.08 | 100% |
| seed51515/incident_4 | motor_temp_c | optimal | load_setpoint_pct, coolant_flow_lpm | 13.6 | True | 1.00 | True | True | False | 0.10 | 100% |
| seed51515/incident_5 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 15.2 | False | 0.00 | True | False | True | 0.17 | 100% |
| seed61616/incident_1 | coolant_flow_lpm, coolant_temp_c | optimal | coolant_flow_lpm | 11.8 | True | 0.83 | True | True | True | 2.09 | 90% |
| seed61616/incident_2 | hydraulic_pressure_bar, load_setpoint_pct | optimal | load_setpoint_pct | 3.0 | True | 0.97 | False | True | True | 2.12 | 89% |
| seed61616/incident_4 | motor_vibration_mm_s, power_kw | partial | load_setpoint_pct, coolant_flow_lpm | 4.9 | False | 0.00 | False | False | True | 1.71 | 91% |
| seed61616/incident_5 | motor_temp_c | infeasible | - | - | None | - | None | True | False | 1.71 | 91% |
| seed61616/incident_7 | coolant_flow_lpm, hydraulic_pressure_bar | partial | load_setpoint_pct, coolant_flow_lpm | 12.4 | False | 0.00 | True | False | True | 1.33 | 91% |
