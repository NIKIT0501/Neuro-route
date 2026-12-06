"""One-command dataset generation.

    python -m app.data.generate --seed 42 --n-steps 10000

Generates the synthetic industrial dataset, runs the preprocessing pipeline,
stores raw/processed/metadata files and registers it in the database.
"""

import argparse
import json

from app.api.deps import get_dataset_service
from app.core.logging_config import configure_logging
from app.data.generators.faults import SCENARIO_NAMES
from app.schemas.dataset import GenerateRequest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the NeuroRoute synthetic industrial dataset.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-steps", type=int, default=10_000)
    parser.add_argument("--step-seconds", type=int, default=60)
    parser.add_argument("--name", default=None)
    parser.add_argument("--scenarios", nargs="*", default=None, choices=SCENARIO_NAMES,
                        help="Subset of scenarios (default: all).")
    parser.add_argument("--clean-data", action="store_true",
                        help="Do not inject missing values, duplicates or spikes.")
    args = parser.parse_args(argv)

    configure_logging()
    service = get_dataset_service()
    dataset = service.generate(GenerateRequest(
        name=args.name, seed=args.seed, n_steps=args.n_steps, step_seconds=args.step_seconds,
        scenarios=args.scenarios, inject_quality_issues=not args.clean_data))
    stats = service.statistics(dataset.id)
    print(f"\nDataset created: {dataset.id}  ({dataset.n_rows} rows, {dataset.n_variables} variables, "
          f"{dataset.n_events} events)")
    print(json.dumps(stats.quality.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
