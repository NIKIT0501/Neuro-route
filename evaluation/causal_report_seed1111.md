# Causal discovery evaluation (seed 1111, 10000 steps)

| Method | Edges | Skel P | Skel R | Skel F1 | Dir F1 | SHD | Dir acc | Lag acc | Lag ±1 |
|---|---|---|---|---|---|---|---|---|---|
| pcmci_lite | 12 | 0.92 | 1.00 | 0.96 | 0.96 | 1 | 1.00 | 1.00 | 1.00 |
| pcmci_lite (supported only) | 11 | 1.00 | 1.00 | 1.00 | 1.00 | 0 | 1.00 | 1.00 | 1.00 |
| granger (pairwise baseline) | 54 | 0.32 | 1.00 | 0.49 | 0.34 | 29 | 0.65 | 0.82 | 0.91 |
| correlation >= 0.6 (baseline) | 31 | 0.32 | 0.91 | 0.48 | 0.00 | 32 | - | - | - |

| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |
|---|---|---|---|---|
| This engine | 1.00 | 1.00 | 1.00 | 1.00 |
| Most anomalous sensor | 1.00 | - | 1.00 | 0.57 |
| Earliest onset | 1.00 | - | 1.00 | 0.57 |

Episodes with a matching incident: 5/5; false incidents: 0.

| Episode | True roots | Ranked | RR |
|---|---|---|---|
| cooling_degradation | coolant_flow_lpm | coolant_flow_lpm | 1.00 |
| hydraulic_pressure_loss | hydraulic_pressure_bar | hydraulic_pressure_bar | 1.00 |
| bearing_degradation | motor_temp_c, motor_vibration_mm_s | motor_vibration_mm_s, motor_temp_c | 1.00 |
| sensor_malfunction | motor_temp_c | motor_temp_c | 1.00 |
| multi_fault | coolant_flow_lpm, hydraulic_pressure_bar, motor_temp_c, motor_vibration_mm_s | coolant_flow_lpm, hydraulic_pressure_bar, motor_vibration_mm_s, motor_temp_c | 1.00 |
