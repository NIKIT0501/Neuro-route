"""Phase 9 evaluation runner.

    python -m app.evaluation.run --seeds 71717 72727 --conditions base noise_high --out-dir ../evaluation/phase9 [--workers 2]

One job = (seed, condition). Each job writes <out-dir>/raw/<condition>_seed<seed>.json. Aggregation and the markdown
reports are produced by app.evaluation.report from those files. Nothing is invented: every number in the reports is
read from these job files.
"""

import argparse
import json
import os
import resource
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import ENSEMBLE, AnomalyEngine
from app.anomaly.evaluation import evaluate as anomaly_evaluate
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import discover
from app.causal.evaluation import evaluate_all
from app.causal.rootcause import rank_root_causes
from app.data.generators.industrial import LABEL_COLUMNS
from app.data.ingestion.pipeline import run_pipeline
from app.evaluation.baselines import correlation_ranking, threshold_alarms
from app.evaluation.conditions import CONDITIONS, Prepared, prepare
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.evaluation import Oracle, evaluate_incident
from app.intervention.model import Imposed, ModelError
from app.intervention.optimizer import optimize
from app.reliability.confidence import ReliabilityConfig, assess_run
from app.reliability.recommendation import assess_intervention, assess_optimization, backtest, combine
from app.reliability.sensors import diagnose

KIND_MATCH = {"frozen": {"frozen_or_filled"}, "spike": {"spike"}, "drift": {"drift", "level_shift"},
              "bias": {"level_shift", "drift"}, "disconnect": {"missing"}}


def _rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def _true_safety_violation(engine: InterventionEngine, oracle: Oracle, interventions) -> dict:
    """Does the TRUE (oracle) settled state of the recommended scenario leave the illustrative predicted limits?"""
    imp = [Imposed(i.variable, i.current_value, i.proposed_value, i.start_step, i.ramp_steps) for i in interventions]
    vals = oracle.simulate(engine.anchor_row, engine.state.exogenous, imp, engine.H)
    settle = engine.cfg.target.settle_steps
    j = {n: i for i, n in enumerate(engine.names)}
    bad: list[str] = []
    for v, (lo, hi) in engine.cfg.safety.predicted_limits.items():
        if v not in j:
            continue
        s = float(vals[-settle:, j[v]].mean())
        if (lo is not None and s < lo) or (hi is not None and s > hi):
            bad.append(v)
    return {"violated": bool(bad), "variables": bad}


def _sensor_scoring(prep: Prepared, diag, labels: pd.DataFrame, clean: pd.DataFrame, raw_frame: pd.DataFrame) -> dict:
    ts = pd.DatetimeIndex(pd.to_datetime(labels["timestamp"]))
    abnormal = labels["is_abnormal"].astype(bool).to_numpy() | (labels["scenario"].astype(str).to_numpy() != "normal")
    per_kind: dict[str, dict] = {k: {"n": 0, "flagged": 0, "kind_exact": 0, "verdicts": {}} for k in KIND_MATCH}
    used_flags: set[int] = set()
    for inj in prep.injections:
        d = per_kind[inj.kind]
        d["n"] += 1
        hit = [(i, f) for i, f in enumerate(diag.flags) if f.variable == inj.variable
               and pd.Timestamp(f.end) >= inj.start - pd.Timedelta(minutes=30) and pd.Timestamp(f.start) <= inj.end + pd.Timedelta(minutes=30)]
        used_flags.update(i for i, _ in hit)
        if hit:
            d["flagged"] += 1
            d["kind_exact"] += int(any(f.kind in KIND_MATCH[inj.kind] for _, f in hit))
            for p in diag.propagation:
                if p.variable == inj.variable and pd.Timestamp(p.end) >= inj.start and pd.Timestamp(p.start) <= inj.end + pd.Timedelta(minutes=60):
                    d["verdicts"][p.verdict] = d["verdicts"].get(p.verdict, 0) + 1
    # spikes are corrected by ingestion before any engine sees the data: score that step directly (raw vs cleaned)
    for inj in prep.injections:
        if inj.kind != "spike":
            continue
        d = per_kind["spike"]
        d["corrected_by_ingestion"] = d.get("corrected_by_ingestion", 0)
        r = raw_frame.loc[pd.DatetimeIndex(pd.to_datetime(raw_frame["timestamp"])) == inj.start, inj.variable].astype(float)
        c = clean[inj.variable].reindex([inj.start])
        if len(r) and np.isfinite(c.iloc[0]) and np.isfinite(r.iloc[0]):
            d["corrected_by_ingestion"] += int(abs(c.iloc[0] - r.iloc[0]) > 1e-6)  # the injected value was replaced
    # spurious flags: not near an injection and lying wholly in healthy rows
    spurious = 0
    healthy_rows = int((~abnormal).sum())
    for i, f in enumerate(diag.flags):
        if i in used_flags:
            continue
        a, b = pd.Timestamp(f.start), pd.Timestamp(f.end)
        inside = (ts >= a - pd.Timedelta(minutes=60)) & (ts <= b + pd.Timedelta(minutes=60))
        if inside.any() and not abnormal[np.asarray(inside)].any():
            spurious += 1
    return {"per_kind": per_kind, "spurious_flags": spurious, "healthy_rows": healthy_rows,
            "n_flags_total": len(diag.flags)}


def _alarm_rate_in_injections(prep: Prepared, alarms: pd.Series, labels: pd.DataFrame) -> dict:
    out: dict[str, dict] = {}
    idx = pd.DatetimeIndex(alarms.index)
    for inj in prep.injections:
        m = np.asarray((idx >= inj.start) & (idx <= inj.end + pd.Timedelta(minutes=10)))
        d = out.setdefault(inj.kind, {"n": 0, "alarmed": 0})
        d["n"] += 1
        d["alarmed"] += int(bool(alarms.to_numpy()[m].any()))
    return out


def run_job(seed: int, n_steps: int, condition: str) -> dict:
    t_all = time.perf_counter()
    stages: dict[str, float] = {}

    def lap(name: str, t0: float) -> None:
        stages[name] = round(time.perf_counter() - t0, 3)

    t0 = time.perf_counter()
    prep = prepare(seed, n_steps, condition)
    data = prep.data
    pr = run_pipeline(prep.raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS)
    clean = pr.clean
    lap("data_prep", t0)
    out: dict = {"seed": seed, "condition": condition, "n_steps": n_steps, "n_clean_rows": int(len(clean)),
                 "n_injections": len(prep.injections)}
    # ------------------------------------------------------------------ anomaly
    t0 = time.perf_counter()
    eng = AnomalyEngine(AnomalyConfig(seed=seed))
    eng.fit(clean)
    run = eng.run(clean, None)
    lap("anomaly", t0)
    labels = data.labels
    if len(labels) != len(clean):
        labels = labels.set_index(pd.to_datetime(labels["timestamp"])).reindex(pd.DatetimeIndex(clean.index)).reset_index(drop=True)
        labels["is_abnormal"] = labels["is_abnormal"].fillna(False)
        labels["scenario"] = labels["scenario"].fillna("normal")
    alarms = dict(run.row_alarms)
    alarms["threshold_3sigma (baseline)"] = threshold_alarms(clean, run.train_end)
    for k in alarms:
        alarms[k] = pd.Series(np.asarray(alarms[k], dtype=bool), index=clean.index)
    rep = anomaly_evaluate(alarms, labels, run.train_end, 60.0, eng.config.merge_gap)
    out["anomaly"] = {n: m.model_dump(exclude={"per_scenario"}) for n, m in rep.methods.items()}
    out["anomaly_per_scenario"] = {n: [x.model_dump() for x in m.per_scenario] for n, m in rep.methods.items() if n in (ENSEMBLE, "threshold_3sigma (baseline)")}
    if prep.injections:
        out["alarm_rate_in_injections"] = {m: _alarm_rate_in_injections(prep, alarms[m], labels) for m in (ENSEMBLE, "threshold_3sigma (baseline)")}
    # ------------------------------------------------------------------ causal
    t0 = time.perf_counter()
    ccfg = CausalConfig(n_bootstrap=20)
    index = pd.DatetimeIndex(clean.index)
    guard = np.asarray(run.guard)
    mask = baseline_mask(index, run.report.anomalies, guard, ccfg.baseline_pad_steps)
    graph = discover(clean, mask, ccfg)
    lap("causal_discovery", t0)
    t0 = time.perf_counter()
    roots = rank_root_causes(clean, graph, run.report.anomalies, mask, ccfg)
    lap("root_cause", t0)
    cev = evaluate_all(clean, mask, graph, roots, run.report.anomalies, data.ground_truth, ccfg)
    out["causal_graph"] = [g.model_dump(exclude={"false_edges", "missed_edges", "wrong_direction"}) for g in cev.graphs]
    rc = cev.root_cause.model_dump() if cev.root_cause else None
    # correlation-hub baseline on the same episodes
    if cev.root_cause is not None:
        by_id = {i.id: i for i in roots.incidents}
        hits1 = hits3 = rr = n = 0
        for ep in cev.root_cause.per_episode:
            inc = by_id.get(ep.incident_id) if ep.incident_id else None
            if inc is None:
                continue
            rk = correlation_ranking(clean, mask, inc.anomalous_variables)
            pos = next((i + 1 for i, v in enumerate(rk) if v in ep.true_roots), None)
            n += 1
            hits1 += int(pos == 1)
            hits3 += int(pos is not None and pos <= 3)
            rr += (1.0 / pos) if pos else 0.0
        rc["baseline_correlation_hub"] = {"n": n, "top1": hits1 / n if n else None, "top3": hits3 / n if n else None, "mrr": rr / n if n else None}
    out["root_cause"] = rc
    # ------------------------------------------------------------------ sensor diagnostics
    t0 = time.perf_counter()
    raw_missing = {c: int(prep.raw[c].isna().sum()) for c in prep.raw.columns if c != "timestamp"}
    diag = diagnose(clean, eng.context, graph, None, raw_missing, guard, dict(pr.quality.spikes_corrected))
    lap("sensor_diagnostics", t0)
    out["sensor"] = _sensor_scoring(prep, diag, labels, clean, prep.raw)
    # ------------------------------------------------------------------ intervention + reliability
    rcfg = ReliabilityConfig()
    incidents_out: list[dict] = []
    opt_seconds = {"fixed": 0.0, "adaptive": 0.0}
    top1 = {ep.incident_id: ep.top1_hit for ep in (cev.root_cause.per_episode if cev.root_cause else []) if ep.incident_id}
    for inc in roots.incidents:
        if inc.kind != "failure":
            continue
        rec: dict = {"incident_id": inc.id, "root_candidates": [h.root_variable for h in inc.hypotheses[:2]],
                     "root_top1_correct": top1.get(inc.id)}
        for mode in ("adaptive", "fixed"):
            cfg = FullConfig()
            cfg.simulation.offset_mode = mode
            try:
                engine = InterventionEngine.build(clean, graph, roots.incidents, eng.context, guard, cfg, inc.id)
            except ModelError as exc:
                rec[mode] = {"skipped": str(exc)}
                continue
            oracle = Oracle(data.true_states, data.labels, index, engine.names)
            t0 = time.perf_counter()
            opt = optimize(engine)
            opt_seconds[mode] += time.perf_counter() - t0
            ev = evaluate_incident(engine, oracle, f"seed{seed}/{condition}/{inc.id}", opt)
            d = ev.model_dump()
            if opt.selected and opt.selected.interventions:
                d["true_safety"] = _true_safety_violation(engine, oracle, opt.selected.interventions)
            if mode == "adaptive":
                try:
                    sens_run = assess_run(incident=inc, graph=graph, anomalies=run.report, sensors=diag, frame=clean,
                                          context=eng.context, guard=guard, cfg=rcfg)
                    base = engine.outcome("no_intervention", "baseline", engine.baseline())
                    bt = backtest(engine, roots.incidents, rcfg)
                    outcome = opt.selected or base
                    rr = combine(sens_run, assess_intervention(engine, outcome, base, bt, rcfg), assess_optimization(opt, engine, rcfg, None), bt)
                    d["confidence"] = {"overall": rr.overall, "limiting": rr.limiting_component, "run_overall": sens_run.overall,
                                       "components": {k: c.level for k, c in sens_run.components.items()}}
                except Exception as exc:  # recorded, never hidden
                    d["confidence"] = {"error": f"{type(exc).__name__}: {exc}"}
            rec[mode] = d
        incidents_out.append(rec)
    out["incidents"] = incidents_out
    stages["optimization_adaptive"] = round(opt_seconds["adaptive"], 3)
    stages["optimization_fixed"] = round(opt_seconds["fixed"], 3)
    out["system"] = {"stage_seconds": stages, "total_seconds": round(time.perf_counter() - t_all, 2), "peak_rss_mb": round(_rss_mb(), 1),
                     "n_incidents": len(incidents_out)}
    return out


def _job(args: tuple) -> dict:
    seed, n_steps, cond, out_dir = args
    try:
        res = run_job(seed, n_steps, cond)
        res["error"] = None
    except Exception as exc:
        res = {"seed": seed, "condition": cond, "error": f"{type(exc).__name__}: {exc}", "trace": traceback.format_exc()}
    (Path(out_dir) / "raw").mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / "raw" / f"{cond}_seed{seed}.json").write_text(json.dumps(res, indent=1, default=str))
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", required=True)
    ap.add_argument("--conditions", nargs="+", choices=CONDITIONS, default=list(CONDITIONS))
    ap.add_argument("--n-steps", type=int, default=10000)
    ap.add_argument("--out-dir", type=Path, default=Path("../evaluation/phase9"))
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args(argv)
    for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(v, "1")
    jobs = [(s, args.n_steps, c, str(args.out_dir)) for s in args.seeds for c in args.conditions]
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(_job, j): j for j in jobs}
        for f in as_completed(futs):
            s, _, c, _ = futs[f]
            r = f.result()
            print(f"done seed {s} {c}: {'ERROR ' + r['error'] if r.get('error') else str(r['system']['total_seconds']) + ' s'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
