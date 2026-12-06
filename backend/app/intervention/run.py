"""Command line: generate synthetic data, run the pipeline up to the causal graph, optimise every failure incident and
score the results against the known true equations.

    python -m app.intervention.run --seeds 1001 2002 --out-dir ../evaluation [--stability]

Runs fully in memory. The true equations are used only for the final scoring.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import discover
from app.causal.rootcause import rank_root_causes
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import run_pipeline
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.evaluation import IncidentEval, Oracle, evaluate_incident, summarise
from app.intervention.model import ModelError
from app.intervention.optimizer import optimize

TUNED_SEEDS = [1001, 2002, 3003]


def evaluate_seed(seed: int, n_steps: int, stability: bool, cfg: FullConfig, kinds: tuple[str, ...] = ("failure",)) -> list[IncidentEval]:
    data = generate(GeneratorConfig(seed=seed, n_steps=n_steps))
    clean = run_pipeline(data.metrics_raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS).clean
    eng = AnomalyEngine(AnomalyConfig(seed=seed))
    eng.fit(clean)
    run = eng.run(clean, None)
    guard = np.asarray(run.guard)
    ccfg = CausalConfig(n_bootstrap=20)
    index = pd.DatetimeIndex(clean.index)
    mask = baseline_mask(index, run.report.anomalies, guard, ccfg.baseline_pad_steps)
    graph = discover(clean, mask, ccfg)
    roots = rank_root_causes(clean, graph, run.report.anomalies, mask, ccfg)
    out: list[IncidentEval] = []
    for inc in roots.incidents:
        if inc.kind not in kinds:
            continue
        try:
            engine = InterventionEngine.build(clean, graph, roots.incidents, eng.context, eng.context.out_of_context(clean).to_numpy(), cfg, inc.id)
        except ModelError as exc:
            print(f"  seed {seed} {inc.id}: skipped ({exc})", file=sys.stderr)
            continue
        oracle = Oracle(data.true_states, data.labels, index, engine.names)
        opt = optimize(engine)
        extra = None
        if stability:
            extra = []
            for s in (43, 44):
                c2 = cfg.model_copy(deep=True)
                c2.simulation.seed = s
                e2 = InterventionEngine.build(clean, graph, roots.incidents, eng.context, eng.context.out_of_context(clean).to_numpy(), c2, inc.id)
                extra.append(optimize(e2))
        ev = evaluate_incident(engine, oracle, f"seed{seed}/{inc.id}", opt, extra)
        ev.root_candidates = [h.root_variable for h in inc.hypotheses[:2]]
        out.append(ev)
        print(f"  seed {seed} {inc.id} {ev.root_candidates}: {ev.status}, selected={ev.selected}, true_met={ev.true_met}, "
              f"oracle_feasible={ev.oracle_feasible} ({ev.seconds}s)", flush=True)
    return out


def to_markdown(evals: list[IncidentEval], summary: dict, title: str, note: str) -> str:
    f = lambda x, d=2: "-" if x is None else f"{x:.{d}f}"  # noqa: E731
    p = lambda x: "-" if x is None else f"{x:.0%}"  # noqa: E731
    sc = summary["status_counts"]
    lines = [f"# {title}", "", note, "", "## Summary", "", "| Metric | Value |", "|---|---|",
             f"| Incidents evaluated | {summary['n_incidents']} (optimal {sc['optimal']}, partial {sc['partial']}, infeasible {sc['infeasible']}) |",
             f"| ...with a real physical deviation / measurement-only artefact (oracle) | {summary['n_real_physical']} / {summary['n_measurement_artefact']} |",
             f"| Measurement artefacts: engine recommended an unnecessary action / took no action | {summary['artefact_unnecessary_action']} / {summary['artefact_no_action']} |",
             f"| Optimization feasibility rate, status optimal (all incidents) | {p(summary['optimization_feasibility_rate'])} |",
             f"| ...real physical problems only | {p(summary['optimal_rate_real_problems'])} |",
             f"| Oracle-feasible rate, real problems (a candidate truly meets every target) | {p(summary['oracle_feasible_rate_real_problems'])} |",
             f"| **Target achievement, status optimal (oracle-verified)** | {p(summary['target_achievement_rate_oracle'])} |",
             f"| False-assurance rate, status optimal (engine says met, oracle says not) | {p(summary['false_assurance_rate'])} |",
             f"| **Target achievement, status partial (reachable targets, oracle-verified)** | {p(summary['partial_reachable_target_achievement_oracle'])} |",
             f"| Partial: mean reduction of the worst true deviation | {p(summary['partial_worst_deviation_reduction'])} |",
             f"| Infeasible claims on real problems confirmed by the oracle | {p(summary['infeasible_claims_confirmed_real'])} |",
             f"| Baseline forecast MAE, 30 steps, % of nominal (engine) | {f(summary['baseline_forecast_mae_pct_30'])} |",
             f"| Baseline forecast MAE, 30 steps, % of nominal (persistence) | {f(summary['persistence_mae_pct_30'])} |",
             f"| Engine vs oracle baseline error, % of nominal (model error) | {f(summary['model_vs_oracle_baseline_pct'])} |",
             f"| Oracle vs actual future, 30 steps, % of nominal (simulator assumptions) | {f(summary['assumption_gap_pct_30'])} |",
             f"| Intervention effect error, mean abs, % of nominal | {f(summary['effect_abs_error_pct_of_nominal'])} |",
             f"| Intervention effect error, median abs, residual-sigma units | {f(summary['effect_abs_error_z_median'])} |",
             f"| Effect sign accuracy | {p(summary['effect_sign_accuracy'])} |",
             f"| Cost vs restore-all-to-nominal (ratio, both meet target) | {f(summary['cost_vs_restore_all_nominal'])} |",
             f"| Cost vs best-improvement-ignoring-cost (ratio) | {f(summary['cost_vs_best_improvement_ignoring_cost'])} |",
             f"| Restore-all-to-nominal meets target (oracle, real problems) | {p(summary['restore_all_meets_target_rate'])} |",
             f"| Stability: same selected variables across ensemble seeds | {p(summary['stability_same_selection_rate'])} |",
             f"| Stability: cost range across ensemble seeds, % | {f(summary['stability_cost_range_pct'], 1)} |", "",
             "## Per incident", "",
             "| Incident | Root candidates | Status | Selected | Cost | Pred. met | P(met) | Oracle met | Oracle feasible | Real physical problem | Effect err (%nom) | Sign acc |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in evals:
        lines.append(f"| {e.incident_id} | {', '.join(e.root_candidates)} | {e.status} | {', '.join(e.selected) or '-'} | {f(e.selected_cost, 1)} | "
                     f"{e.predicted_met} | {f(e.predicted_probability)} | {e.true_met} | {e.oracle_feasible} | {not e.baseline_true_met} | "
                     f"{f(e.effect_abs_error_pct)} | {p(e.effect_sign_accuracy)} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", default=TUNED_SEEDS)
    ap.add_argument("--n-steps", type=int, default=10000)
    ap.add_argument("--stability", action="store_true", help="also re-run each optimization with other ensemble seeds")
    ap.add_argument("--out-dir", type=Path, default=Path("../evaluation"))
    ap.add_argument("--name", default="intervention")
    ap.add_argument("--offset-mode", choices=["fixed", "adaptive"], default="adaptive",
                    help="fixed = Phase 5 behaviour (single 20-row window); adaptive = Phase 7 (default)")
    ap.add_argument("--note", default="Synthetic data; the true equations are used only for scoring.")
    ap.add_argument("--resummarize", type=Path, default=None, help="re-aggregate a saved *_results.json without re-running")
    args = ap.parse_args(argv)
    cfg = FullConfig()
    cfg.simulation.offset_mode = args.offset_mode
    evals: list[IncidentEval] = []
    if args.resummarize:
        saved = json.loads(args.resummarize.read_text())
        args.seeds = saved["seeds"]
        evals = [IncidentEval.model_validate(x) for x in saved["incidents"]]
    for seed in ([] if args.resummarize else args.seeds):
        print(f"seed {seed}", flush=True)
        evals += evaluate_seed(seed, args.n_steps, args.stability, cfg)
    summary = summarise(evals)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / f"{args.name}_results.json").write_text(json.dumps({"seeds": args.seeds, "summary": summary,
                                                                        "incidents": [e.model_dump() for e in evals]}, indent=2, default=str))
    md = to_markdown(evals, summary, f"Intervention engine evaluation ({args.name})", f"Seeds: {args.seeds}. {args.note}")
    (args.out_dir / f"{args.name}_summary.md").write_text(md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
