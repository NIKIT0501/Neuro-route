"""Command line: generate synthetic data, run the engine, print/write the evaluation report.

    python -m app.anomaly.run --seed 42 --methods robust_z cusum mahalanobis iforest --out-dir ../evaluation

Runs fully in memory (no database, no API). Several seeds may be given to see variability.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

from app.anomaly.config import ALL_METHODS, DEFAULT_METHODS, AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.anomaly.evaluation import EvaluationReport, evaluate, to_markdown
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import run_pipeline


def summarise(reports: dict[int, EvaluationReport]) -> str:
    """Mean [min - max] of the headline metrics over several seeds."""
    names = list(next(iter(reports.values())).methods)

    def cell(name: str, attr: str, digits: int = 3) -> str:
        vals = [getattr(r.methods[name], attr) for r in reports.values()]
        vals = [v for v in vals if v is not None]
        if not vals:
            return "-"
        return f"{np.mean(vals):.{digits}f} [{np.min(vals):.{digits}f} - {np.max(vals):.{digits}f}]"

    lines = [f"# Summary over {len(reports)} seeds ({', '.join(map(str, reports))})", "",
             "Mean [min - max] per method. Defaults were tuned on seeds 3, 5, 7, 11, 42, 99, 123 and 2024; "
             "use other seeds for an unbiased estimate (see docs/anomaly_detection.md).", "",
             "| Method | Precision | Recall | F1 | FPR | Mean latency (steps) |", "|---|---|---|---|---|---|"]
    for n in names:
        lines.append(f"| {n} | {cell(n, 'precision')} | {cell(n, 'recall')} | {cell(n, 'f1')} | "
                     f"{cell(n, 'false_positive_rate', 4)} | {cell(n, 'mean_latency_steps', 1)} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run and evaluate the anomaly detection engine on synthetic data.")
    ap.add_argument("--seed", type=int, nargs="+", default=[42])
    ap.add_argument("--n-steps", type=int, default=10_000)
    ap.add_argument("--methods", nargs="+", choices=ALL_METHODS, default=list(DEFAULT_METHODS))
    ap.add_argument("--train-steps", type=int, default=None)
    ap.add_argument("--out-dir", type=Path, default=None, help="Write anomaly_report_seed<N>.md here.")
    args = ap.parse_args(argv)

    reports: dict[int, EvaluationReport] = {}
    for seed in args.seed:
        data = generate(GeneratorConfig(seed=seed, n_steps=args.n_steps))
        result = run_pipeline(data.metrics_raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS)
        engine = AnomalyEngine(AnomalyConfig(methods=args.methods, train_steps=args.train_steps, seed=seed))
        try:
            engine.fit(result.clean)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        run = engine.run(result.clean, result.features)
        report = evaluate(run.row_alarms, data.labels, run.train_end, 60.0, engine.config.merge_gap)
        reports[seed] = report
        text = to_markdown(report, f"Anomaly detection evaluation (seed {seed}, {args.n_steps} steps)")
        print(text)
        print(f"{len(run.report.anomalies)} anomalies reported; thresholds: {run.report.thresholds}\n")
        if args.out_dir:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            (args.out_dir / f"anomaly_report_seed{seed}.md").write_text(text, encoding="utf-8")
    if len(reports) > 1:
        summary = summarise(reports)
        print(summary)
        if args.out_dir:
            (args.out_dir / f"anomaly_summary_{len(reports)}seeds_{min(reports)}-{max(reports)}.md").write_text(summary, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
