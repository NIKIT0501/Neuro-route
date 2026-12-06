# Final project report: CausalTwin / NeuroRoute (SNH-AI-01), Phases 6-9

Date: 2026-12-06. Environment of every run below: Linux sandbox, Python 3.13, 2 vCPU. **Nothing was run on the target Windows 11 / Python 3.14 machine.** All data is synthetic; all "ground truth" comes from the simulator that generated the data. Numbers are copied from `evaluation/*_report.md` (round 2: seeds 75757, 76767, 77777, 78787 x 5 conditions = 20 runs of 10,000 rows) and the Phase 7/8 reports.

## COMPLETED
* **Audit** (`PROJECT_AUDIT.md`): baseline 346 tests green before changes.
* **Phase 6 confidence + sensor layer**: component-wise evidence indices with weakest-link overall; sensor diagnostics with explicit ambiguity verdicts; three endpoints.
* **Phase 7 optimizer**: diagnosed the ~40 % partial-case weakness (the anchor offset window, not slope bias), fixed with an adaptive offset window and offset uncertainty in the ensemble; old behaviour kept (`offset_mode=fixed`). Fresh-seed result: partial reachable targets met 39/41 (95 %) vs 33/42 (78 %).
* **Phase 8 performance**: optimization 10.7-11.2 s -> 2.2 s per incident (identical outputs), safe caches only; `evaluation/performance_report.md`.
* **Phase 9 evaluation/robustness framework**: 5 conditions (base, 2x noise, 10 % missing, injected sensor faults, +6 C ambient shift), fresh seeds, all required metric families, baselines (persistence, 3-sigma threshold, correlation hub, most-anomalous sensor, earliest onset, restore-all-to-nominal, Phase 5 optimizer); three reports generated from the raw job files.
* **Dashboard-ready backend**: `GET /causal-runs/{id}/dashboard` (sections A-F + pipeline), API reference, real example response.
* **Docs**: README, architecture, confidence_engine, optimization_engine, data_quality, api_reference, limitations, IMPLEMENTATION_PROGRESS, this report.

## PARTIALLY COMPLETED
* **Confidence calibration**: built and evaluated, but it does not separate outcomes (see limits). Round 1 exposed a design flaw (margin signals near zero by construction), which was fixed; round 2 on new seeds still shows 1 `high`, 72 `low`, 35 `insufficient` of 108, while 66 of the 68 recommendations made at `low` met their targets.
* **Sensor-fault handling**: catches frozen (8/8) and disconnected (7/7) sensors, 5/7 drifts, 7/8 biases; cannot separate a leaf-sensor bias from a real change; misses spikes after ingestion (they are corrected before analysis).
* **Dashboard**: API contract only; **no frontend** was built or tested in a browser.

## NOT COMPLETED
* Multi-step (staged) intervention planning; adaptive grid refinement in the optimizer.
* Calibrated confidence probabilities.
* Concurrent-load, multi-user, authentication and deployment testing.
* Any run on real plant data, or on the user's Windows machine.

## TESTED (automated or measured here)
* Full suite after the last code change: **399 passed, 0 failed, 2 warnings** (77 s; baseline was 346).
* 53 new tests: 36 reliability (incl. 4 dashboard, 2 gap/spike-correction), 6 evaluation-framework, 6 offset, 5 performance-equivalence.
* Evaluations (round 2, synthetic): anomaly ensemble F1 0.94 [0.90-0.98], FPR 0.26 %, detection delay ~26 steps (base); 3-sigma threshold baseline F1 0.54, FPR 74 %. Causal graph skeleton F1 0.90, SHD 2.5, direction accuracy 100 % (Granger 0.47 / SHD 30; correlation 0.48 / SHD 32). Root cause top-1 92 %, top-3 100 % pooled (most-anomalous-sensor baseline 92 %, earliest onset 85 %, correlation hub 36 %). Optimizer: optimal recommendations met targets 49/49; partial 39/41; zero false assurance (fixed: 1/50); 1 of 90 recommendations let a true state leave an illustrative limit; infeasible claims on real problems confirmed 2/3.
* Robustness (headline F1 / FPR): noise 0.94 / 0.26 %; 10 % missing 0.94 / 0.23 %; ambient shift 0.85 / 0.12 % (recall 0.75); injected sensor faults 0.90 / 3.77 % with 10 false incidents.
* System: per-incident optimization 2.4 s mean / 2.7 s P95 (first call), repeats ~6 ms; dashboard GET (memoised) 41.6 ms mean / 52.3 ms P95; 0 failures in 30 repeated GETs; worker memory ~125 MB mean, 129 MB max (Linux).

## NOT TESTED
* Windows 11 / Python 3.14; the pandas native-module block on that machine is unchanged and untested around.
* Real data; concurrent requests; browser clients (CORS is configured, never exercised); long-running stability; upload of arbitrary user CSVs under the new diagnostics.

## KNOWN LIMITATIONS (full list: `limitations.md`)
1. Synthetic, near-linear simulator: results flatter the linear structural model.
2. Confidence levels are evidence indices and uninformative at recommendation level.
3. Root-cause ranking equals, not beats, the most-anomalous-sensor baseline overall; it wins only on multi-fault episodes.
4. Anomaly engine does not alarm on frozen/disconnected sensors; ambient distribution shift cuts recall to 0.75.
5. Sensor faults create false incidents (10 per 20 runs, all in the sensor-fault condition).
6. Optimizer is single-step, and wrong "infeasible" verdicts occur.

## Process notes
* Seed hygiene: Phase 7 diagnosis used seeds 7007/8008; Phase 7 held-out seeds 21212-61616; Phase 9 round 1 seeds 71717-74747 (used to find the confidence design flaw, so no longer clean); Phase 9 round 2 seeds 75757-78787 (no code change after launch) are the reported evaluation.
* Round 1 outputs are kept in `evaluation/phase9/round1_raw/` with the finding in `round1_confidence_finding.md`.
