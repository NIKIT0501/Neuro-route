# Causal summary over 6 seeds (42, 7, 2024, 1001, 2002, 3003)

Development seeds: min_strength/screening were tuned on 42, 7, 2024 and the shift gate, exogenous rule and transient rule after inspecting 1001, 2002, 6006 and 7007 (3003 was a smoke test). Optimistic; see the fresh-seed summary.

Mean [min - max].

| Graph method | Edges | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction acc | Lag acc | Lag +-1 |
|---|---|---|---|---|---|---|---|---|---|
| pcmci_lite | 12.0 [11.0 - 13.0] | 0.83 [0.75 - 0.91] | 0.91 [0.82 - 1.00] | 0.87 [0.78 - 0.92] | 0.87 [0.78 - 0.92] | 3.0 [2.0 - 5.0] | 1.00 [1.00 - 1.00] | 1.00 [1.00 - 1.00] | 1.00 [1.00 - 1.00] |
| pcmci_lite (supported only) | 11.0 [10.0 - 12.0] | 0.86 [0.82 - 0.91] | 0.86 [0.82 - 0.91] | 0.86 [0.82 - 0.91] | 0.86 [0.82 - 0.91] | 3.0 [2.0 - 4.0] | 1.00 [1.00 - 1.00] | 1.00 [1.00 - 1.00] | 1.00 [1.00 - 1.00] |
| granger (pairwise baseline) | 52.2 [51.0 - 56.0] | 0.33 [0.31 - 0.34] | 1.00 [1.00 - 1.00] | 0.50 [0.47 - 0.51] | 0.35 [0.33 - 0.35] | 27.8 [26.0 - 31.0] | 0.66 [0.65 - 0.69] | 0.91 [0.82 - 1.00] | 0.94 [0.91 - 1.00] |
| correlation >= 0.6 (baseline) | 31.0 [31.0 - 31.0] | 0.32 [0.32 - 0.32] | 0.91 [0.91 - 0.91] | 0.48 [0.48 - 0.48] | 0.00 [0.00 - 0.00] | 32.0 [32.0 - 32.0] | - | - | - |

| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |
|---|---|---|---|---|
| This engine | 0.93 [0.80 - 1.00] | 1.00 [1.00 - 1.00] | 0.97 [0.90 - 1.00] | 0.91 [0.78 - 1.00] |
| Most anomalous sensor | 0.93 [0.60 - 1.00] | - | 0.97 [0.80 - 1.00] | 0.53 [0.47 - 0.57] |
| Earliest onset | 0.77 [0.60 - 1.00] | - | 0.88 [0.80 - 1.00] | 0.53 [0.47 - 0.57] |

Fault-group recall@3: 0.99 [0.93 - 1.00]. False failure incidents per dataset: 0.0 [0.0 - 0.0].
