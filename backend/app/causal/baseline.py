"""Selection of the clean baseline rows used to fit causal models (label-free)."""

import numpy as np
import pandas as pd

from app.anomaly.results import Anomaly


def baseline_mask(index: pd.DatetimeIndex, anomalies: list[Anomaly], out_of_context: np.ndarray | None,
                  pad_steps: int) -> np.ndarray:
    """True for rows that are neither inside (padded) Phase 3 anomaly episodes nor out of operating context.

    Uses only Phase 3 outputs, never labels or ground truth.
    """
    mask = np.ones(len(index), dtype=bool)
    for a in anomalies:
        lo = int(index.searchsorted(pd.Timestamp(a.onset_at)))
        hi = int(index.searchsorted(pd.Timestamp(a.end_at)))
        mask[max(0, lo - pad_steps): hi + pad_steps + 1] = False
    if out_of_context is not None:
        mask &= ~np.asarray(out_of_context, dtype=bool)
    return mask
