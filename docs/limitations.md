# Known limitations

Grouped by how much they matter. Numbers refer to `evaluation/*_report.md` (round 2: seeds 75757, 76767, 77777, 78787, 20 runs, 10,000 rows each).

## Applies to everything
* **Synthetic data only.** Every result - including all "oracle-verified" ones - is on a simulator whose equations are linear AR(1)-type with additive Gaussian noise, which is also close to the form of the structural model that is being fitted. Real plants will be harder. No real-plant data was used.
* **Nothing was run on the target machine** (Windows 11, Python 3.14). All development, tests and evaluations ran on a Linux sandbox (Python 3.13, 2 vCPU). A Windows Application Control policy blocking the pandas native module on that machine was not changed and was not tested around.
* **Causal claims are hypotheses.** Hidden confounders, feedback loops and non-linear or regime-dependent effects are not modelled; the structural model is linear per variable.
* **Illustrative constraints.** Operating ranges, safety limits, incompatibility rules and costs are placeholders, labelled as such in every response.

## Confidence engine
* Evidence indices, not probabilities; **no calibration was achieved**. At recommendation level the index is almost always `low` (72/108) or `insufficient` (35/108); only 1 was `high`. Of the 68 `low` recommendations made, 66 met their targets, so the level under-states reliability. Cause identified (stale "compensating option" cap, partial score) and not re-tuned after the final evaluation.
* Run-level confidence is not monotonic with root-cause correctness (31/31 high, 8/12 medium, 28/29 low).
* Backtest skill is in-sample.

## Root cause
* The engine (top-1 92 %, top-3 100 %) is **no better than the "most anomalous sensor" baseline overall (92 %)** on this simulator; it is better only on multi-fault episodes (19/20 vs 16/20), equal on cooling and hydraulics (16/20, 20/20), and slightly worse on bearing (18/20 vs 20/20) and sensor malfunction (19/20 vs 20/20); cooling is the weakest scenario for both (16/20). Ties between sibling hypotheses (e.g. coolant flow vs a downstream temperature) are possible.
* 10 false incidents over 20 runs, all in the `sensor_faults` condition (injected sensor faults look like failures).

## Anomaly detection
* Mean detection delay about 26 steps; recall ~0.90. Frozen and disconnected sensors are **not** alarmed by the anomaly engine (1/8 and 0/7); the diagnostics layer catches them instead.
* A sudden +6 C ambient shift lowered F1 to 0.85 (from 0.94) and cut recall; the context model adapts only through its operating-context inputs.
* Injected sensor faults raise the false-positive rate from 0.3 % to 3.8 %.

## Data-quality layer
* Cannot tell a biased or drifting **leaf** sensor from a real change (`ambiguous_leaf`); one injected bias was called `corroborated_physical`. Spikes are replaced by ingestion before diagnosis (7/7 corrected, 0/7 flagged afterwards). Gaps shorter than 8 steps are interpolated and invisible. See `data_quality.md`.

## Optimization
* One-step set-point moves only; **no multi-step (staged) planning**; **no adaptive grid refinement** (considered, rejected as risky for the partial/infeasible logic).
* Wrong `infeasible` verdicts happen (real problems: 2 of 3 confirmed by the oracle). A `partial` recommendation can let a true state leave an illustrative limit (1 of 90 recommendations, noise condition).
* Effect sign accuracy 89 %, mean effect error 2.6 % of nominal.
* The adaptive offset window was designed after studying seeds 7007 and 8008; its fresh-seed evidence is Phase 7's held-out seeds and the Phase 9 seeds, not those two.

## System
* Optimization is 2.4 s mean per incident on first call (10,000 rows, 2 vCPU); repeats ~6 ms. The API benchmark is a single in-process client: **no concurrent-load or multi-user test**, no authentication, SQLite storage.
* No frontend exists; the dashboard contract was verified only through the API tests, not in a browser.
