# Causal summary over 5 seeds (8008, 9009, 1111, 12121, 13131)

Seeds never inspected during development: the least biased estimate available (still synthetic data from the same generator).

Mean [min - max].

| Graph method | Edges | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction acc | Lag acc | Lag +-1 |
|---|---|---|---|---|---|---|---|---|---|
| pcmci_lite | 11.8 [11.0 - 14.0] | 0.85 [0.79 - 0.92] | 0.91 [0.82 - 1.00] | 0.88 [0.82 - 0.96] | 0.88 [0.82 - 0.96] | 2.8 [1.0 - 4.0] | 1.00 [1.00 - 1.00] | 0.98 [0.89 - 1.00] | 1.00 [1.00 - 1.00] |
| pcmci_lite (supported only) | 11.0 [10.0 - 13.0] | 0.91 [0.85 - 1.00] | 0.91 [0.82 - 1.00] | 0.91 [0.86 - 1.00] | 0.91 [0.86 - 1.00] | 2.0 [0.0 - 3.0] | 1.00 [1.00 - 1.00] | 0.98 [0.89 - 1.00] | 1.00 [1.00 - 1.00] |
| granger (pairwise baseline) | 51.8 [47.0 - 55.0] | 0.33 [0.28 - 0.34] | 1.00 [1.00 - 1.00] | 0.49 [0.44 - 0.51] | 0.35 [0.33 - 0.38] | 28.2 [25.0 - 32.0] | 0.68 [0.61 - 0.73] | 0.84 [0.82 - 0.91] | 0.91 [0.91 - 0.91] |
| correlation >= 0.6 (baseline) | 31.0 [31.0 - 31.0] | 0.32 [0.32 - 0.32] | 0.91 [0.91 - 0.91] | 0.48 [0.48 - 0.48] | 0.00 [0.00 - 0.00] | 32.0 [32.0 - 32.0] | - | - | - |

| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |
|---|---|---|---|---|
| This engine | 1.00 [1.00 - 1.00] | 1.00 [1.00 - 1.00] | 1.00 [1.00 - 1.00] | 0.96 [0.88 - 1.00] |
| Most anomalous sensor | 0.96 [0.80 - 1.00] | - | 0.98 [0.90 - 1.00] | 0.56 [0.55 - 0.57] |
| Earliest onset | 0.88 [0.80 - 1.00] | - | 0.94 [0.90 - 1.00] | 0.56 [0.55 - 0.57] |

Fault-group recall@3: 1.00 [1.00 - 1.00]. False failure incidents per dataset: 0.0 [0.0 - 0.0].
