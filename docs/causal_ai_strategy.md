# Causal AI Strategy

> Status: **PROPOSED**. This is the design for the MVP causal engine; none of it is implemented.

## 1. Principles

1. **Never claim proof.** Output is "a causal hypothesis supported by evidence under stated assumptions", with confidence.
2. **Time is evidence.** A cause must precede its effect; edges only point forward in time.
3. **Mechanisms, not magnitudes.** A root cause is a variable whose *behaviour given its parents* changed, not simply the one that moved most.
4. **Verify by intervention.** A candidate cause is only promoted if simulating its repair restores the KPI.

## 2. Observational vs interventional data

- Most input is **observational**: it reveals associations; edge direction is only partly identifiable.
- **Interventional signals** come from the event log (scaling actions, config changes, deploys). They are the closest thing to experiments: where an event sets a variable externally, the variable's incoming edges are ignored for that period (the standard "mutilated graph" idea).
- MVP use: (a) events mark exogenous nodes and fix edge orientation; (b) a few logged interventions are **held out** to validate the simulator's predictions.

## 3. Causal graph design

- Nodes: variables at time *t*; parents are variables at *t−1…t−L* (L ≤ 3) plus optional same-time parents.
- Edge attributes: `lag`, `strength` (standardised coefficient), `sign`, `confidence` (bootstrap frequency).
- Constraints: no edges into `exogenous` nodes; no backward-in-time edges; optional `tier` ordering for same-time edges (e.g. infrastructure → application → KPI).

## 4. Discovery algorithm (MVP: PCMCI-lite)

1. Build a lag-expanded matrix `[X_t, X_{t-1}, …, X_{t-L}]` on the **baseline (normal) period**.
2. **Parent screening (PC1-style):** for each target `X_t^j`, start with all lagged candidates; drop candidates that are conditionally independent given the strongest remaining candidates (Fisher-z test on partial correlation), increasing conditioning-set size until stable.
3. **Momentary conditional independence (MCI):** re-test each surviving link `X_{t-τ}^i → X_t^j` conditioning on the parents of both ends. This removes spurious links caused by shared drivers and autocorrelation.
4. Orient same-time links using tiers/roles; leave unresolved ones undirected and flag them.
5. **Block bootstrap** (blocks preserve autocorrelation) ×50: edge `confidence` = fraction of resamples containing the edge. Show edges with confidence ≥ 0.6 as solid, 0.3–0.6 as dashed, below as hidden.
6. Baselines for comparison: (a) |correlation| > threshold, (b) VAR/Granger from statsmodels.

## 5. Confounding

Example: `request_rate` drives both `cpu_util` and `db_queue_depth`, so those two correlate strongly. Conditioning on `request_rate` in step 3 removes the `cpu_util – db_queue_depth` link. The demo dataset includes this trap so the correlation baseline visibly fails. **Limit:** unobserved confounders cannot be removed; we report this as an assumption and run a "random common cause" sensitivity check.

## 6. Root cause ranking

For each variable `v` inside the anomaly window:

1. **Mechanism shift** `S_v`: fit `v ~ parents(v)` on baseline; measure the standardised shift of residuals in the anomaly window (a large shift means the mechanism changed, even if parents look normal).
2. **Onset precedence** `P_v`: earlier CUSUM onset than its descendants raises the score; later onset than its parents lowers it.
3. **Counterfactual recovery** `C_v`: re-simulate the anomaly window with `v`'s mechanism restored to baseline; `C_v` = fraction of KPI deviation removed.
4. **Score** = weighted combination of `S_v`, `P_v`, `C_v` (weights fixed and documented; tuned only on a separate calibration scenario, not the demo). Output the top-k with each component shown.

Why this beats correlation ranking: downstream symptoms (e.g. `error_rate`) deviate most but have `C_v ≈ 0` and a late onset, so they rank low.

## 7. Intervention simulation (`do`)

- Fit one ridge-regression structural equation per node on the graph: `X_t^j = Σ β · parents + ε`.
- To simulate `do(X = x)`: remove incoming edges of X, set it to `x` for the chosen steps, roll the system forward, compare KPI to the factual trajectory.
- **Uncertainty:** refit on 50 bootstrap samples → ensemble of trajectories → median and 5–95% band.

## 8. Counterfactual reasoning

Abduction–action–prediction on the additive-noise model: (1) infer residuals `ε_t` from the observed anomaly window, (2) apply the intervention, (3) re-predict with the same residuals. Answers "what would the KPI have been *in this specific episode* if we had done X?" Valid only under the additive-noise, linear-approximation assumption.

## 9. Minimal-intervention search

Candidates = controllable variables with allowed ranges and costs from metadata. Evaluate single actions, then pairs. Choose the action set with the lowest `cost × normalised change` such that ≥90% of ensemble trajectories bring the KPI inside its normal band within the horizon. Ties → fewer variables, then smaller magnitude.

## 10. Confidence and uncertainty

| Quantity | Source |
|---|---|
| Edge confidence | Block-bootstrap frequency |
| Effect size interval | Bootstrap ensemble percentiles |
| Root-cause confidence | Score margin to next candidate + stability across bootstraps |
| Recommendation confidence | Fraction of ensemble members meeting the recovery goal |

## 11. Validation and refutation (guards against over-claiming)

- **Ground truth** (synthetic): edge precision/recall/F1, structural Hamming distance, root-cause top-k, intervention correctness in the true simulator.
- **Placebo test:** shuffle a candidate cause in time; its effect should vanish.
- **Random common cause:** add a random confounder; edges should stay stable.
- **Held-out intervention test:** predicted effect of a logged action vs the observed effect.
- **Baselines:** correlation threshold, Granger/VAR; show they rank the wrong variable on the trap scenarios.

## 12. Assumptions shown in the UI

1. No major unobserved confounders (causal sufficiency).
2. Causal Markov and faithfulness hold approximately.
3. Mechanisms are stable during the baseline period.
4. Lag window L covers true delays; sampling is fine enough.
5. Relationships are approximately linear/additive.
6. Controllable variables can be set independently as simulated.

## 13. How we avoid "correlation proves causation"

Wording rules enforced in the explanation templates: "is consistent with", "most likely", never "proves/causes" without a confidence value; every claim links to its evidence (edge, shift score, counterfactual result) and to the assumption list; when confidence is low the system says so and withholds a recommendation instead of guessing.
