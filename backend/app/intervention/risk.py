"""Anomaly score (Phase 3 context model), severity and residual risk of a (simulated) state.

z is the Phase 3 context-conditioned residual z-score. Residual risk is a bounded MODEL DEVIATION score in [0, 1]
(0 once every target is within `z_target`, rising smoothly towards 1). It is not a probability of failure.
"""

import numpy as np
import pandas as pd

from app.anomaly.config import SeverityThresholds
from app.anomaly.context import ContextModel
from app.anomaly.severity import severity_from_ratio
from app.intervention.config import TargetSpec


def z_series(context: ContextModel, history: pd.DataFrame, values: np.ndarray, names: list[str], step_seconds: float,
             targets: list[str], freeze_context: bool = False, hold: dict[str, float] | None = None) -> np.ndarray:
    """SIGNED z of `targets` over the simulated rows; shape (H, T). `history` = observed rows up to now (tail).

    freeze_context: the operating-context columns of the simulated rows are replaced by their value at 'now', so the
    expected (normal) value is the one for the operating conditions at the anchor."""
    H = values.shape[0]
    start = history.index[-1]
    idx = pd.DatetimeIndex([start + pd.Timedelta(seconds=step_seconds * (i + 1)) for i in range(H)])
    sim = pd.DataFrame(values, index=idx, columns=names)
    for c in history.columns:
        if c not in sim.columns:
            sim[c] = history[c].iloc[-1]
    if freeze_context:
        for c in context.context_cols:
            if c in sim.columns:
                sim[c] = float((hold or {}).get(c, history[c].iloc[-context.baseline_window:].mean()))
    full = pd.concat([history[sim.columns.tolist()], sim])
    _, z = context.residual_z(full)
    out = z.iloc[-H:][targets].to_numpy(dtype=float)
    return np.nan_to_num(out, nan=0.0)


def frozen_expectation(context: ContextModel, history: pd.DataFrame, names: list[str], step_seconds: float, targets: list[str],
                       H: int, hold: dict[str, float] | None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Expected value, residual scale and context inflation of `targets` over the H simulated rows when the operating
    context is FROZEN. They depend only on the history and the frozen context, never on simulated values, so they are
    computed once and reused for every candidate and every bootstrap member (same arithmetic as ``z_series``)."""
    start = history.index[-1]
    idx = pd.DatetimeIndex([start + pd.Timedelta(seconds=step_seconds * (i + 1)) for i in range(H)])
    sim = pd.DataFrame(np.zeros((H, len(names))), index=idx, columns=names)
    for c in history.columns:
        if c not in sim.columns:
            sim[c] = history[c].iloc[-1]
    for c in context.context_cols:
        if c in sim.columns:
            sim[c] = float((hold or {}).get(c, history[c].iloc[-context.baseline_window:].mean()))
    full = pd.concat([history[sim.columns.tolist()], sim])
    exp = context.expected(full)
    infl = context.uncertainty_inflation(full)
    scale = pd.Series(context.scale_)
    return (exp.iloc[-H:][targets].to_numpy(dtype=float), scale[targets].to_numpy(dtype=float), np.asarray(infl)[-H:])


def z_from_frozen(values: np.ndarray, target_idx: list[int], exp_t: np.ndarray, scale_t: np.ndarray, infl: np.ndarray) -> np.ndarray:
    """Signed z of the targets for simulated values (..., H, p) given the cached frozen expectation; shape (..., H, T)."""
    z = (values[..., target_idx] - exp_t) / scale_t / infl[:, None]
    return np.nan_to_num(z, nan=0.0)


def settled_z(z: np.ndarray, settle: int) -> np.ndarray:
    """Mean |z| over the final `settle` steps; (H, T) -> (T,)  or (K, H, T) -> (K, T)."""
    return z[..., -settle:, :].mean(axis=-2)


def risk_from_z(z_settled: np.ndarray, target: TargetSpec) -> np.ndarray:
    """Smooth, strictly increasing deviation score per target: 1 - exp(-(z - z_target)+ / (z_saturation - z_target)).

    0 when the target is met, 0.63 at z_saturation, approaching 1 beyond it (it never saturates flat, so the optimizer
    can still tell a bad option from a worse one). Aggregate = mean of (worst target, average over targets)."""
    r = 1.0 - np.exp(-np.maximum(z_settled - target.z_target, 0.0) / (target.z_saturation - target.z_target))
    if not r.shape[-1]:
        return np.zeros(r.shape[:-1])
    return 0.5 * r.max(axis=-1) + 0.5 * r.mean(axis=-1)


def severity_label(z_peak: float, target: TargetSpec, th: SeverityThresholds | None = None) -> str:
    level, _ = severity_from_ratio(float(z_peak) / target.alarm_z, 0, th or SeverityThresholds())
    return str(getattr(level, "value", level))
