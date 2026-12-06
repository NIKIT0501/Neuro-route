"""Command line: generate synthetic data, run Phase 3 + causal discovery + root-cause ranking, evaluate.

    python -m app.causal.run --seed 1001 2002 3003 --out-dir ../evaluation

Runs fully in memory. The ground truth is used only for the final scoring.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import DiscoveryError, discover
from app.causal.evaluation import CausalEvaluation, evaluate_all, to_markdown
from app.causal.rootcause import rank_root_causes
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import run_pipeline

GRAPH_METHODS = ["pcmci_lite", "pcmci_lite (supported only)", "granger (pairwise baseline)", "correlation >= 0.6 (baseline)"]


def evaluate_seed(seed: int, n_steps: int, cfg: CausalConfig) -> CausalEvaluation:
    data = generate(GeneratorConfig(seed=seed, n_steps=n_steps))
    clean = run_pipeline(data.metrics_raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS).clean
    engine = AnomalyEngine(AnomalyConfig(seed=seed))
    engine.fit(clean)
    run = engine.run(clean, None)
    mask = baseline_mask(pd.DatetimeIndex(clean.index), run.report.anomalies, np.asarray(run.guard), cfg.baseline_pad_steps)
    graph = discover(clean, mask, cfg)
    roots = rank_root_causes(clean, graph, run.report.anomalies, mask, cfg)
    return evaluate_all(clean, mask, graph, roots, run.report.anomalies, data.ground_truth, cfg)


def summarise(evals: dict[int, CausalEvaluation], note: str) -> str:
    def stat(vals: list[float], d: int = 2) -> str:
        vals = [v for v in vals if v is not None]
        return "-" if not vals else f"{np.mean(vals):.{d}f} [{np.min(vals):.{d}f} - {np.max(vals):.{d}f}]"

    lines = [f"# Causal summary over {len(evals)} seeds ({', '.join(map(str, evals))})", "", note, "",
             "Mean [min - max].", "", "| Graph method | Edges | Skeleton P | Skeleton R | Skeleton F1 | Directed F1 | SHD | Direction acc | Lag acc | Lag +-1 |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for m in GRAPH_METHODS:
        g = [next(x for x in e.graphs if x.method == m) for e in evals.values()]
        lines.append(f"| {m} | {stat([x.n_edges for x in g], 1)} | {stat([x.skeleton_precision for x in g])} | "
                     f"{stat([x.skeleton_recall for x in g])} | {stat([x.skeleton_f1 for x in g])} | {stat([x.directed_f1 for x in g])} | "
                     f"{stat([x.shd for x in g], 1)} | {stat([x.direction_accuracy for x in g])} | {stat([x.lag_accuracy for x in g])} | "
                     f"{stat([x.lag_within_one for x in g])} |")
    r = [e.root_cause for e in evals.values() if e.root_cause]
    lines += ["", "| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |", "|---|---|---|---|---|",
              f"| This engine | {stat([x.top1_accuracy for x in r])} | {stat([x.top3_accuracy for x in r])} | "
              f"{stat([x.mean_reciprocal_rank for x in r])} | {stat([x.hypothesis_precision for x in r])} |",
              f"| Most anomalous sensor | {stat([x.baseline_most_anomalous_top1 for x in r])} | - | "
              f"{stat([x.baseline_most_anomalous_mrr for x in r])} | {stat([x.baseline_list_precision for x in r])} |",
              f"| Earliest onset | {stat([x.baseline_earliest_onset_top1 for x in r])} | - | "
              f"{stat([x.baseline_earliest_onset_mrr for x in r])} | {stat([x.baseline_list_precision for x in r])} |",
              "", f"Fault-group recall@3: {stat([x.mean_fault_recall_at_3 for x in r])}. "
              f"False failure incidents per dataset: {stat([x.false_incidents for x in r], 1)}."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate causal discovery and root-cause ranking on synthetic data.")
    ap.add_argument("--seed", type=int, nargs="+", default=[42])
    ap.add_argument("--n-steps", type=int, default=10_000)
    ap.add_argument("--bootstrap", type=int, default=30)
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--note", default="", help="Text shown under the summary title (e.g. which seeds were tuned on).")
    args = ap.parse_args(argv)
    cfg = CausalConfig(n_bootstrap=args.bootstrap)
    evals: dict[int, CausalEvaluation] = {}
    for seed in args.seed:
        try:
            ev = evaluate_seed(seed, args.n_steps, cfg)
        except (DiscoveryError, ValueError) as exc:
            print(f"error (seed {seed}): {exc}", file=sys.stderr)
            return 2
        evals[seed] = ev
        text = f"# Causal discovery evaluation (seed {seed}, {args.n_steps} steps)\n\n" + to_markdown(ev) + "\n"
        print(text)
        if args.out_dir:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            (args.out_dir / f"causal_report_seed{seed}.md").write_text(text, encoding="utf-8")
    if len(evals) > 1:
        summary = summarise(evals, args.note)
        print(summary)
        if args.out_dir:
            (args.out_dir / f"causal_summary_{len(evals)}seeds_{min(evals)}-{max(evals)}.md").write_text(summary, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
