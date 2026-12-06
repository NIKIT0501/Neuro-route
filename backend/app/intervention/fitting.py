"""Which rows may be used to fit each structural equation (label-free: Phase 3 guard + Phase 4 incidents)."""

import numpy as np
import pandas as pd

from app.causal.rootcause import Incident


def build_fit_masks(index: pd.DatetimeIndex, incidents: list[Incident], guard: np.ndarray | None,
                    names: list[str], pad: int) -> dict[str, np.ndarray]:
    """Per-variable boolean mask of usable rows.

    A variable's own rows are excluded inside incidents where it is a hypothesised root cause (its mechanism changed,
    so its equation would be corrupted). Downstream variables KEEP those rows: their equations still hold and the
    fault-driven variation is exactly what identifies their slopes. Rows out of operating context are excluded.
    """
    n = len(index)
    base = np.ones(n, dtype=bool) if guard is None else ~np.asarray(guard, dtype=bool)
    masks = {v: base.copy() for v in names}
    for inc in incidents:
        lo = max(0, int(index.searchsorted(pd.Timestamp(inc.start))) - pad)
        hi = min(n, int(index.searchsorted(pd.Timestamp(inc.end))) + pad + 1)
        affected = {h.root_variable for h in inc.hypotheses} or set(inc.anomalous_variables)
        for v in affected:
            if v in masks:
                masks[v][lo:hi] = False
    return masks
