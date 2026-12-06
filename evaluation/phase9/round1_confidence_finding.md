# Round 1 finding: the recommendation confidence level did not separate outcomes

Round 1 ran the full Phase 9 evaluation (seeds 71717, 72727, 73737, 74747; 5 conditions; 20 runs) with the Phase 6 confidence engine as first built. Oracle-verified outcomes showed the **recommendation-level** confidence was uninformative:

- No incident out of 109 received `high` or `medium`; 77 were `low` and 32 `insufficient` (no recommendation possible).
- Cause: the optimization component scored the margin to the target and the gap to the runner-up. The optimizer returns the *smallest effective* option, so both are near zero by construction, which forced `low` even when the oracle confirmed the recommendation (31 of 37 `optimal` recommendations were `low`). `partial` was capped at `low`, although reachable targets were met in most cases.

Result table (round 1, original code):

| Overall level | Incidents | Recommendation met target (oracle) | Recommendation made (not infeasible) | Root cause top-1 correct |
|---|---|---|---|---|
| high | 0 | - | - | - |
| medium | 0 | - | - | - |
| low | 77 | 64/68 (94%) | 68/77 | 67/77 (87%) |
| insufficient | 32 | 8/8 (100%) | 8/32 | 21/23 (91%) |

Run-level reliability (data quality + anomaly + causal + root cause) against root-cause correctness:

| Run level | Incidents | Root cause top-1 correct |
|---|---|---|
| high | 28 | 26/28 (93%) |
| medium | 9 | 6/9 (67%) |
| low | 40 | 35/40 (88%) |
| insufficient | 23 | 21/23 (91%) |

## Change made after seeing this

Removed `robust_margin` and `runner_up_objective_gap` from the optimization score and changed the `partial` cap from `low` to `medium` (the recommendation is incomplete by construction, not unreliable). The partial-case warning text no longer quotes the obsolete ~40 % figure.

Because these changes were made after looking at the round 1 seeds, round 1 cannot be used to judge the fixed engine. Round 2 (seeds 75757, 76767, 77777, 78787; no further changes after launch) is the evaluation reported in `benchmark_report.md`, `robustness_report.md` and `comparison_report.md`.
