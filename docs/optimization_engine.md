# Optimization engine (Phase 5, improved in Phase 7)

Full design of the structural model, do-operator, ensemble and optimizer: `docs/intervention_engine.md`. This page covers what changed in Phase 7 and what was measured.

## Phase 7 diagnosis (before changing anything)
Phase 5 reported that partial recommendations met their reachable targets in only ~40 % of oracle-checked cases. Inspecting the failing incidents (seeds 7007 and 8008) showed the cause was **not slope bias** (the first theory) but the *anchor offset*: the persistent shift of a variable is estimated from the last 20 one-step residuals, whose statistical power scales with (1 - a) * sqrt(n) for an AR coefficient `a`. For slow variables (a ~ 0.98) a 20-step window misses a persistent shift (t = 1.57 at 20 steps, 4.5 at 200 for motor temperature in the example), so the model "saw" a smaller problem than existed.

## Change
`SimulationConfig.offset_mode = "adaptive"` (default): candidate windows 20, 40, 80, 120, 200; the shortest window whose offset has t >= 3.3 wins; the offset's standard error (autocorrelation-adjusted effective sample size) is drawn per ensemble member, so the bootstrap bands now include offset uncertainty. `"fixed"` reproduces Phase 5 exactly (kept, selectable via `--offset-mode fixed` and in the API config). The grid search is unchanged; adaptive grid refinement was considered and **not** implemented (risk to the partial/infeasible logic); multi-step (staged) planning is **not implemented**.

## Evidence (oracle-verified, held-out seeds)
| | Phase 5 fixed | Phase 7 adaptive |
|---|---|---|
| Phase 7 held-out (5 seeds), partial: reachable targets met | 60 % | 90 % |
| Phase 9 round 2 (4 new seeds x 5 conditions, 108 incidents): partial met | 33/42 (78 %) | 39/41 (95 %) |
| Phase 9 round 2: false assurance (optimal) | 1/50 | 0/49 |
| Phase 9 round 2: worst-deviation reduction, partial | 87 % | 91 % |
| Phase 9 round 2: 30-step forecast MAE, % nominal (persistence 3.61) | 3.61 | 3.45 |

Weak spots, not fixed: of 3 `infeasible` claims on real problems, 2 were confirmed by the oracle (1 wrong; fixed mode: 1 of 2); one `partial` recommendation (noise condition) let the true motor temperature leave the illustrative limit in both modes; the optimizer only plans one-step set-point moves.

## Speed (Phase 8, bit-identical results; `evaluation/performance_report.md`)
Full search 10.7-11.2 s -> 2.2 s per incident on 6,000 rows (identical SHA-256 of the serialized result on 3 incidents). Round 2 measured 2.4 s mean / 2.7 s P95 per incident on 10,000 rows (2 vCPU sandbox, first call, uncached); repeats are served from a per-engine memo in ~6 ms. Determinism is preserved: same seed, same output.
