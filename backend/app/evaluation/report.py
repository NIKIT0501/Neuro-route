"""Aggregate Phase 9 job files into the three markdown reports. Reads only what the runner wrote; invents nothing.

    python -m app.evaluation.report --in-dir ../evaluation/phase9 --out-dir ../evaluation
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from app.evaluation.conditions import CONDITIONS, DESCRIPTIONS
from app.intervention.evaluation import IncidentEval, summarise

ENS = "ensemble"
THR = "threshold_3sigma (baseline)"


def load(in_dir: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((in_dir / "raw").glob("*.json"))]


def _f(x, d=2):
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def _p(x):
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.0%}"


def _rng(vals, d=2):
    v = [x for x in vals if x is not None and not (isinstance(x, float) and np.isnan(x))]
    return "-" if not v else f"{np.mean(v):.{d}f} [{np.min(v):.{d}f} - {np.max(v):.{d}f}]"


def ok(jobs):
    return [j for j in jobs if not j.get("error")]


def of(jobs, cond):
    return [j for j in ok(jobs) if j["condition"] == cond]


def _calib(pairs):
    """Brier score and 5-bin ECE of predicted P(target met) against the oracle outcome."""
    if not pairs:
        return None, None, 0
    p = np.array([a for a, _ in pairs], float)
    y = np.array([b for _, b in pairs], float)
    brier = float(np.mean((p - y) ** 2))
    bins = np.minimum((p * 5).astype(int), 4)
    ece = float(sum(abs(p[bins == k].mean() - y[bins == k].mean()) * (bins == k).sum() for k in range(5) if (bins == k).any()) / len(p))
    return brier, ece, len(p)


def incidents(jobs, mode):
    out = []
    for j in ok(jobs):
        for r in j["incidents"]:
            d = r.get(mode)
            if d and "skipped" not in d:
                out.append((j, r, d))
    return out


def inc_summary(jobs, mode):
    rows = incidents(jobs, mode)
    evs = [IncidentEval.model_validate(d) for _, _, d in rows]
    s = summarise(evs) if evs else None
    safety = [d["true_safety"]["violated"] for _, _, d in rows if d.get("true_safety")]
    cost_pairs = [(d["selected_cost"], d["naive_restore_cost"]) for _, _, d in rows if d.get("selected_cost") and d.get("naive_restore_cost")]
    # only status 'optimal': there P(met) refers to ALL targets, the same event the oracle checks. For 'partial' the engine
    # already says some target is unreachable, so P(all met) is not comparable with the oracle's reachable-target check.
    pairs = [(d["predicted_probability"], float(d["true_met"])) for _, _, d in rows
             if d.get("status") == "optimal" and d.get("predicted_probability") is not None and d.get("true_met") is not None]
    br, ece, n = _calib(pairs)
    return {"n": len(evs), "summary": s, "safety_viol": (sum(safety), len(safety)), "brier": br, "ece": ece, "calib_n": n,
            "evs": evs, "rows": rows}


def anomaly_table(jobs, methods=None):
    names = sorted({m for j in ok(jobs) for m in j["anomaly"]})
    names = [m for m in (methods or names) if m in names]
    L = ["| Method | Precision | Recall | F1 | FPR | Episode recall | Mean detection delay (steps) | False-alarm episodes (mean) |", "|---|---|---|---|---|---|---|---|"]
    for m in names:
        g = lambda k: [j["anomaly"][m][k] for j in ok(jobs) if m in j["anomaly"]]  # noqa: E731
        L.append(f"| {m} | {_rng(g('precision'))} | {_rng(g('recall'))} | {_rng(g('f1'))} | {_rng(g('false_positive_rate'), 4)} | "
                 f"{_rng(g('episode_recall'))} | {_rng(g('mean_latency_steps'), 1)} | {_f(np.mean(g('false_alarm_episodes')), 1)} |")
    return "\n".join(L)


def graph_table(jobs):
    names = []
    for j in ok(jobs):
        for g in j["causal_graph"]:
            if g["method"] not in names:
                names.append(g["method"])
    L = ["| Method | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction accuracy |", "|---|---|---|---|---|---|---|"]
    for m in names:
        rows = [g for j in ok(jobs) for g in j["causal_graph"] if g["method"] == m]
        L.append(f"| {m} | {_rng([r['skeleton_precision'] for r in rows])} | {_rng([r['skeleton_recall'] for r in rows])} | "
                 f"{_rng([r['skeleton_f1'] for r in rows])} | {_rng([r['directed_f1'] for r in rows])} | "
                 f"{_rng([r['shd'] for r in rows], 1)} | {_rng([r['direction_accuracy'] for r in rows])} |")
    return "\n".join(L)


def rootcause(jobs):
    rcs = [j["root_cause"] for j in ok(jobs) if j.get("root_cause")]
    n = sum(r["n_episodes"] for r in rcs)
    if not n:
        return None
    w = lambda k: sum(r[k] * r["n_episodes"] for r in rcs) / n  # noqa: E731
    ch = [r["baseline_correlation_hub"] for r in rcs if r.get("baseline_correlation_hub", {}).get("n")]
    nc = sum(c["n"] for c in ch)
    cw = lambda k: (sum(c[k] * c["n"] for c in ch) / nc) if nc else None  # noqa: E731
    return {"n": n, "engine": (w("top1_accuracy"), w("top3_accuracy"), w("mean_reciprocal_rank")),
            "peak": (w("baseline_most_anomalous_top1"), None, w("baseline_most_anomalous_mrr")),
            "onset": (w("baseline_earliest_onset_top1"), None, w("baseline_earliest_onset_mrr")),
            "corr": (cw("top1"), cw("top3"), cw("mrr")), "n_corr": nc,
            "false_incidents": sum(r["false_incidents"] for r in rcs)}


def rc_table(jobs):
    r = rootcause(jobs)
    if not r:
        return "_no episodes_"
    L = [f"{r['n']} fault episodes pooled over {len(ok(jobs))} runs; {r['false_incidents']} false incidents.", "",
         "| Ranker | Top-1 | Top-3 | MRR |", "|---|---|---|---|"]
    for name, k in (("Engine (rank_root_causes)", "engine"), ("Baseline: most anomalous sensor", "peak"),
                    ("Baseline: earliest onset", "onset"), ("Baseline: correlation hub", "corr")):
        t1, t3, mrr = r[k]
        L.append(f"| {name} | {_p(t1)} | {_p(t3)} | {_f(mrr)} |")
    return "\n".join(L)


def rc_by_scenario(jobs):
    agg: dict[str, dict] = defaultdict(lambda: {"n": 0, "eng1": 0, "eng3": 0, "peak1": 0, "onset1": 0, "none": 0})
    for j in ok(jobs):
        for e in (j.get("root_cause") or {}).get("per_episode", []):
            a = agg[e["name"]]
            a["n"] += 1
            a["eng1"] += int(e["top1_hit"]); a["eng3"] += int(e["top3_hit"])
            a["peak1"] += int(e["baseline_most_anomalous_rank"] == 1); a["onset1"] += int(e["baseline_earliest_onset_rank"] == 1)
            a["none"] += int(e["incident_id"] is None)
    L = ["| Scenario | Episodes | Engine top-1 | Engine top-3 | Most-anomalous top-1 | Earliest-onset top-1 | Episodes with no incident |", "|---|---|---|---|---|---|---|"]
    for k, a in sorted(agg.items()):
        L.append(f"| {k} | {a['n']} | {a['eng1']}/{a['n']} | {a['eng3']}/{a['n']} | {a['peak1']}/{a['n']} | {a['onset1']}/{a['n']} | {a['none']} |")
    return "\n".join(L)


def intervention_table(jobs):
    A, F = inc_summary(jobs, "adaptive"), inc_summary(jobs, "fixed")
    if not A["n"]:
        return "_no incidents_", A, F
    a, f = A["summary"], F["summary"]
    row = lambda name, k, fm=_p: f"| {name} | {fm(a[k])} | {fm(f[k] if f else None)} |"  # noqa: E731
    sv = lambda x: f"{x[0]}/{x[1]}" if x[1] else "-"  # noqa: E731

    def counts(I):
        ev = I["evs"]
        opt = [e for e in ev if e.status == "optimal" and e.true_met is not None]
        par = [e for e in ev if e.status == "partial" and e.true_met is not None]
        inf = [e for e in ev if e.status == "infeasible" and not e.baseline_true_met]
        inf_all = [e for e in ev if e.status == "infeasible"]
        return (f"optimal met {sum(bool(e.true_met) for e in opt)}/{len(opt)}; partial met {sum(bool(e.true_met) for e in par)}/{len(par)}; "
                f"infeasible confirmed (real problems) {sum(not e.oracle_feasible for e in inf)}/{len(inf)}; "
                f"infeasible on incidents where the oracle says the targets were already met {len(inf_all) - len(inf)}/{len(inf_all)}")
    L = [f"Incidents: adaptive n={A['n']}, fixed n={F['n']} (pooled over runs).", "",
         "| Metric | Phase 7 (adaptive offset) | Phase 5 (fixed offset) |", "|---|---|---|",
         f"| Status optimal / partial / infeasible | {a['status_counts']['optimal']} / {a['status_counts']['partial']} / {a['status_counts']['infeasible']} | "
         f"{f['status_counts']['optimal']} / {f['status_counts']['partial']} / {f['status_counts']['infeasible']} |",
         row("Target achievement, status optimal (oracle-verified)", "target_achievement_rate_oracle"),
         row("Target achievement, status partial (reachable targets)", "partial_reachable_target_achievement_oracle"),
         row("Partial: reduction of the worst true deviation", "partial_worst_deviation_reduction"),
         row("False assurance (engine says met, oracle says not)", "false_assurance_rate"),
         row("Infeasible claims confirmed by the oracle", "infeasible_claims_confirmed_real"),
         f"| True safety-limit violation of the recommendation | {sv(A['safety_viol'])} | {sv(F['safety_viol'])} |",
         f"| Raw counts | {counts(A)} | {counts(F)} |",
         row("Effect sign accuracy", "effect_sign_accuracy"),
         row("Effect error, mean abs, % of nominal", "effect_abs_error_pct_of_nominal", _f),
         row("Forecast MAE at 30 steps, % of nominal (engine)", "baseline_forecast_mae_pct_30", _f),
         row("Forecast MAE at 30 steps, % of nominal (persistence baseline)", "persistence_mae_pct_30", _f),
         row("Cost vs restore-all-to-nominal (ratio, both meet target)", "cost_vs_restore_all_nominal", _f),
         row("Restore-all-to-nominal meets target (oracle, real problems)", "restore_all_meets_target_rate"),
         f"| Brier score of P(target met), status optimal only | {_f(A['brier'], 3)} (n={A['calib_n']}) | {_f(F['brier'], 3)} (n={F['calib_n']}) |",
         f"| Expected calibration error (5 bins), status optimal only | {_f(A['ece'], 3)} | {_f(F['ece'], 3)} |"]
    return "\n".join(L), A, F


def confidence_table(jobs):
    rows = incidents(jobs, "adaptive")
    by: dict[str, list] = defaultdict(list)
    for j, r, d in rows:
        c = d.get("confidence") or {}
        if c.get("overall"):
            by[c["overall"]].append((d, r))
    L = ["| Overall level | Incidents | Recommendation met target (oracle) | Recommendation made (not infeasible) | Root cause top-1 correct |",
         "|---|---|---|---|---|"]
    for lv in ("high", "medium", "low", "insufficient"):
        v = by.get(lv, [])
        if not v:
            L.append(f"| {lv} | 0 | - | - | - |")
            continue
        made = [x for x, _ in v if x.get("true_met") is not None]
        met = sum(1 for x in made if x["true_met"])
        rc = [r["root_top1_correct"] for _, r in v if r.get("root_top1_correct") is not None]
        L.append(f"| {lv} | {len(v)} | {met}/{len(made)} ({_p(met / len(made) if made else None)}) | {len(made)}/{len(v)} | "
                 f"{sum(rc)}/{len(rc)} ({_p(sum(rc) / len(rc) if rc else None)}) |")
    byrun: dict[str, list] = defaultdict(list)
    for j, r, d in rows:
        c = d.get("confidence") or {}
        if c.get("run_overall") and r.get("root_top1_correct") is not None:
            byrun[c["run_overall"]].append(r["root_top1_correct"])
    L += ["", "Run-level reliability (data quality + anomaly + causal + root cause) against root-cause correctness:", "",
          "| Run level | Incidents | Root cause top-1 correct |", "|---|---|---|"]
    for lv in ("high", "medium", "low", "insufficient"):
        v = byrun.get(lv, [])
        L.append(f"| {lv} | {len(v)} | {sum(v)}/{len(v)} ({_p(sum(v) / len(v) if v else None)}) |" if v else f"| {lv} | 0 | - |")
    return "\n".join(L)


def sensor_table(jobs):
    js = [j for j in ok(jobs) if j["condition"] == "sensor_faults"]
    if not js:
        return "_sensor_faults condition not run_"
    agg: dict[str, dict] = defaultdict(lambda: {"n": 0, "flagged": 0, "exact": 0, "corr": 0, "ver": defaultdict(int), "alarm_e": 0, "alarm_t": 0})
    for j in js:
        for k, d in j["sensor"]["per_kind"].items():
            a = agg[k]
            a["n"] += d["n"]; a["flagged"] += d["flagged"]; a["exact"] += d["kind_exact"]; a["corr"] += d.get("corrected_by_ingestion", 0)
            for v, c in d["verdicts"].items():
                a["ver"][v] += c
        for m, key in ((ENS, "alarm_e"), (THR, "alarm_t")):
            for k, d in j.get("alarm_rate_in_injections", {}).get(m, {}).items():
                agg[k][key] += d["alarmed"]
    L = ["| Injected fault | Injected | Corrected by ingestion | Flagged by diagnostics | Right kind | Anomaly engine alarmed | Threshold baseline alarmed | Propagation verdicts on matches |",
         "|---|---|---|---|---|---|---|---|"]
    for k in ("frozen", "spike", "drift", "bias", "disconnect"):
        a = agg.get(k)
        if not a or not a["n"]:
            continue
        ver = ", ".join(f"{v}: {c}" for v, c in a["ver"].items()) or "-"
        L.append(f"| {k} | {a['n']} | {a['corr'] if k == 'spike' else '-'} | {a['flagged']}/{a['n']} | {a['exact']}/{a['n']} | "
                 f"{a['alarm_e']}/{a['n']} | {a['alarm_t']}/{a['n']} | {ver} |")
    sp = sum(j["sensor"]["spurious_flags"] for j in js)
    hr = sum(j["sensor"]["healthy_rows"] for j in js)
    L += ["", f"Spurious flags (not near an injection, lying wholly in healthy rows): {sp} over {hr} healthy rows ({1000 * sp / max(hr, 1):.2f} per 1000)."]
    return "\n".join(L)


def system_table(jobs):
    js = ok(jobs)
    stages = sorted({s for j in js for s in j["system"]["stage_seconds"]})
    L = ["| Stage (per run of 10,000 rows) | Mean s | P95 s | Max s |", "|---|---|---|---|"]
    for s in stages:
        v = [j["system"]["stage_seconds"][s] for j in js if s in j["system"]["stage_seconds"]]
        L.append(f"| {s} | {np.mean(v):.2f} | {np.percentile(v, 95):.2f} | {np.max(v):.2f} |")
    pi = [j["system"]["stage_seconds"]["optimization_adaptive"] / max(j["system"]["n_incidents"], 1) for j in js if j["system"]["n_incidents"]]
    if pi:
        L.append(f"| optimization, adaptive, per incident (full search, uncached) | {np.mean(pi):.2f} | {np.percentile(pi, 95):.2f} | {np.max(pi):.2f} |")
    L.append("")
    L.append("Optimization rows above are the sum over all failure incidents of a run (mean %.1f incidents per run)." % np.mean([j["system"]["n_incidents"] for j in js]))
    L.append("")
    L.append("| Whole job | Mean s | P95 s | Max s |")
    L.append("|---|---|---|---|")
    tot = [j["system"]["total_seconds"] for j in js]
    rss = [j["system"]["peak_rss_mb"] for j in js]
    L.append(f"| incl. both optimizer modes and oracle scoring | {np.mean(tot):.1f} | {np.percentile(tot, 95):.1f} | {np.max(tot):.1f} |")
    L += ["", f"Peak resident memory of a worker process: mean {np.mean(rss):.0f} MB, max {np.max(rss):.0f} MB "
              "(a worker handles several jobs in turn, so this is a high-water mark, not a per-job figure).",
          f"Pipeline job failures (exceptions): {sum(1 for j in jobs if j.get('error'))} of {len(jobs)}."]
    return "\n".join(L)


def api_section(in_dir: Path):
    p = in_dir / "api_benchmark.json"
    if not p.exists():
        return "_API benchmark not run._"
    d = json.loads(p.read_text())
    L = ["| Endpoint | First call s | n | Mean ms | P95 ms | Max ms | Failures |", "|---|---|---|---|---|---|---|"]
    for r in d["api"]:
        L.append(f"| {r['endpoint']} | {_f(r.get('cold_s'))} | {r.get('n', '-')} | {_f(r.get('mean_ms'), 1)} | {_f(r.get('p95_ms'), 1)} | "
                 f"{_f(r.get('max_ms'), 1)} | {r.get('failures', '-')} |")
    row = next((r for r in d["api"] if "failures" in r), None)
    L += ["", (f"API failures: {row['failures']} of {row['n']} repeated GET calls returned HTTP >= 400. " if row else "") +
          "Every POST in the benchmark is asserted to return HTTP < 400 and the run would have aborted otherwise. "
          "A single-client, in-process test (FastAPI TestClient); it says nothing about concurrent load."]
    return "\n".join(L)


HEAD = ("**Scope.** Synthetic data only; a plant simulator with known structural equations produced both the data and the "
        "ground truth. Results say how the methods behave on this simulator, not on a real plant. ")


def header(jobs, in_dir):
    seeds = sorted({j["seed"] for j in jobs})
    return (f"Seeds: {', '.join(map(str, seeds))} (new seeds, not used for tuning or diagnosis in earlier phases). "
            f"{len(ok(jobs))} of {len(jobs)} runs completed. Rows per run: {jobs[0].get('n_steps', 10000) if ok(jobs) else '-'}. "
            "Per-seed raw outputs: `evaluation/phase9/raw/`. Cells show mean [min - max] across runs unless stated.")


def benchmark(jobs, in_dir):
    b = of(jobs, "base")
    it, _, _ = intervention_table(b)
    L = ["# Benchmark report (base condition)", "", HEAD, header(b, in_dir), "",
         "## 1. Anomaly detection", "", "Precision, recall, F1 and false-positive rate are per row on monitored (post-training) data; "
         "detection delay is the mean number of steps from fault onset to the first alarm. The threshold row is a baseline "
         "(any variable beyond 3 sd of the training mean; not context-aware).", "", anomaly_table(b), "",
         "## 2. Causal discovery", "", graph_table(b), "",
         "## 3. Root-cause ranking", "", rc_table(b), "",
         "Per scenario (a multi-fault episode has several true roots; top-1 counts a hit on any of them):", "", rc_by_scenario(b), "",
         "## 4. Intervention and optimization (oracle-verified)", "", it, "",
         "## 5. System", "", system_table(b), "", "### API (separate benchmark run)", "", api_section(in_dir), ""]
    return "\n".join(L)


def robustness(jobs, in_dir):
    L = ["# Robustness report", "", HEAD, header(jobs, in_dir), "",
         "Each condition degrades the same family of runs differently; ground truth always comes from the generator, never from the degraded data.", ""]
    for c in CONDITIONS:
        L.append(f"- **{c}**: {DESCRIPTIONS[c]}")
    L += ["", "## Headline metrics by condition", "",
          "| Condition | Runs | Anomaly F1 | Anomaly FPR | Detection delay (steps) | Edge F1 (skeleton) | SHD | Root cause top-1 | Partial/optimal target met (oracle) | Safety violations |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for c in CONDITIONS:
        js = of(jobs, c)
        if not js:
            continue
        pcm = [g for j in js for g in j["causal_graph"] if g["method"] == "pcmci_lite"]
        r = rootcause(js)
        A = inc_summary(js, "adaptive")
        s = A["summary"]
        met = [(d["true_met"]) for _, _, d in A["rows"] if d.get("true_met") is not None]
        sv = A["safety_viol"]
        L.append(f"| {c} | {len(js)} | {_rng([j['anomaly'][ENS]['f1'] for j in js])} | {_rng([j['anomaly'][ENS]['false_positive_rate'] for j in js], 4)} | "
                 f"{_rng([j['anomaly'][ENS]['mean_latency_steps'] for j in js], 1)} | {_rng([g['skeleton_f1'] for g in pcm])} | "
                 f"{_rng([g['shd'] for g in pcm], 1)} | {_p(r['engine'][0]) if r else '-'} | "
                 f"{sum(met)}/{len(met)} ({_p(sum(met) / len(met) if met else None)}) | {sv[0]}/{sv[1]} |")
    L += ["", "Failed runs (exceptions), if any:", ""]
    bad = [j for j in jobs if j.get("error")]
    L += [f"- {j['condition']} seed {j['seed']}: {j['error']}" for j in bad] or ["- none"]
    for c in CONDITIONS:
        js = of(jobs, c)
        if not js:
            continue
        L += ["", f"## Condition: {c}", "", DESCRIPTIONS[c], "", "### Anomaly detection", "", anomaly_table(js, [ENS, THR]), "",
              "### Root-cause ranking", "", rc_table(js), ""]
        if c == "sensor_faults":
            L += ["### Sensor-fault diagnostics", "", sensor_table(jobs), "",
                  "Read with `docs/data_quality.md`: only some faults are distinguishable from a physical change; the table shows how "
                  "many the diagnostics caught here, not a guarantee.", ""]
    return "\n".join(L)


def comparison(jobs, in_dir):
    it, A, F = intervention_table(jobs)
    L = ["# Comparison report: engine vs baselines", "", HEAD, header(jobs, in_dir), "",
         "All conditions and seeds pooled (runs: " + ", ".join(f"{c} {len(of(jobs, c))}" for c in CONDITIONS) + "). "
         "The same table restricted to the base condition is in `benchmark_report.md`.", "",
         "## Anomaly detection vs simple threshold", "", anomaly_table(jobs), "",
         "## Causal graph vs correlation and Granger baselines", "", graph_table(jobs), "",
         "## Root-cause ranking vs baselines", "", rc_table(jobs), "",
         "Per scenario:", "", rc_by_scenario(jobs), "",
         "## Optimizer: Phase 7 vs Phase 5 vs naive actions", "", it, "",
         "## Does the confidence level mean anything? (oracle-verified outcomes)", "",
         "Level is the engine's evidence index (not a probability). A useful level should separate outcomes: high should succeed "
         "more often than low. Small cells are noisy; read the counts.", "", confidence_table(jobs), ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--in-dir", type=Path, default=Path("../evaluation/phase9"))
    ap.add_argument("--out-dir", type=Path, default=Path("../evaluation"))
    a = ap.parse_args(argv)
    jobs = load(a.in_dir)
    if not ok(jobs):
        raise SystemExit("no completed jobs found")
    for name, fn in (("benchmark_report.md", benchmark), ("robustness_report.md", robustness), ("comparison_report.md", comparison)):
        (a.out_dir / name).write_text(fn(jobs, a.in_dir), encoding="utf-8")
        print("wrote", a.out_dir / name)


if __name__ == "__main__":
    main()
