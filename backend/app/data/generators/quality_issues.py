"""Inject realistic data-quality problems into the raw export.

The clean, measured values are kept separately so tests can verify that the
cleaning pipeline detects and repairs what was injected.
"""

from typing import Any

import numpy as np
import pandas as pd

from app.data.generators.config import GeneratorConfig
from app.data.variables import TIMESTAMP_COLUMN

SPIKE_SIZE_STEPS = (10.0, 20.0)  # spike magnitude in multiples of the typical step-to-step change


def inject_quality_issues(
    measured: pd.DataFrame, cfg: GeneratorConfig, rng: np.random.Generator
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return (raw dataframe with `timestamp` column, log of what was injected)."""
    df = measured.copy()
    columns = list(df.columns)
    n = len(df)
    log: dict[str, Any] = {"spikes": [], "gaps": [], "missing_cells": 0, "duplicate_rows": 0}

    if cfg.spike_rate > 0:
        n_spikes = max(1, int(cfg.spike_rate * n))
        for _ in range(n_spikes):
            col = columns[int(rng.integers(len(columns)))]
            idx = int(rng.integers(5, n - 5))
            sd = float(df[col].diff().std())
            if not np.isfinite(sd) or sd == 0:
                continue
            sign = 1.0 if rng.random() < 0.5 else -1.0
            df.iloc[idx, df.columns.get_loc(col)] += sign * rng.uniform(*SPIKE_SIZE_STEPS) * sd
            log["spikes"].append({"column": col, "row": idx})

    for length in cfg.gap_lengths:
        col = columns[int(rng.integers(len(columns)))]
        start = int(rng.integers(10, n - length - 10))
        df.iloc[start:start + length, df.columns.get_loc(col)] = np.nan
        log["gaps"].append({"column": col, "row": start, "length": int(length)})

    if cfg.missing_rate > 0:
        mask = rng.random(df.shape) < cfg.missing_rate
        log["missing_cells"] = int(mask.sum())
        df = df.mask(mask)

    raw = df.reset_index().rename(columns={"index": TIMESTAMP_COLUMN})
    raw.columns = [TIMESTAMP_COLUMN] + columns

    if cfg.n_duplicate_rows > 0:
        k = min(cfg.n_duplicate_rows, n)
        dup_idx = np.sort(rng.choice(n, size=k, replace=False))
        raw = pd.concat([raw, raw.iloc[dup_idx]]).sort_values(
            TIMESTAMP_COLUMN, kind="stable"
        ).reset_index(drop=True)
        log["duplicate_rows"] = int(k)
    return raw, log
