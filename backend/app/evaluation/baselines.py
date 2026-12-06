"""Simple baselines used for comparison. They see the same cleaned data as the engines, never the ground truth."""

import numpy as np
import pandas as pd


def threshold_alarms(frame: pd.DataFrame, train_steps: int, k: float = 3.0) -> pd.Series:
    """Alarm on any row where some variable is more than k standard deviations from its training-period mean.

    Not context-aware: a legitimate load or ambient change counts as an alarm. That is the point of the comparison.
    """
    x = frame.apply(pd.to_numeric, errors="coerce")
    ref = x.iloc[:train_steps]
    z = (x - ref.mean()) / ref.std(ddof=0).replace(0, np.nan)
    return (z.abs() > k).any(axis=1).fillna(False)


def correlation_ranking(frame: pd.DataFrame, mask: np.ndarray, variables: list[str]) -> list[str]:
    """Rank the incident's variables by total absolute correlation with the other incident variables, using only
    baseline (healthy) rows. A hub in the correlation structure is guessed to be the root. No direction, no lag."""
    if len(variables) < 2:
        return list(variables)
    sub = frame.loc[mask, variables].apply(pd.to_numeric, errors="coerce")
    c = sub.corr().abs().fillna(0.0)
    score = {v: float(c.loc[v].drop(v).sum()) for v in variables}
    return sorted(variables, key=lambda v: -score[v])
