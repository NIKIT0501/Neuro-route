"""Human-readable explanations. They describe *what* deviated, never *why* (no causal claims)."""

from app.anomaly.results import AnomalyType
from app.data.variables import VARIABLE_BY_NAME


def _fmt(v: float | None, unit: str) -> str:
    return "n/a" if v is None else f"{v:.1f}{(' ' + unit) if unit else ''}"


def _label(name: str) -> str:
    spec = VARIABLE_BY_NAME.get(name)
    return spec.description.lower() if spec else name.replace("_", " ")


def explain_univariate(*, variable: str, kind: AnomalyType, direction: str, z_peak: float,
                       observed: float | None, expected: float | None, unit: str, steps: int,
                       step_seconds: float | None, contextual: bool, train_range: tuple[float, float] | None,
                       z_start: float, rolling_baseline: float | None, related: list[str]) -> str:
    name = _label(variable)
    span = f"{steps} step{'s' if steps != 1 else ''}"
    if step_seconds:
        mins = steps * step_seconds / 60
        span += f" (~{mins:.0f} min)"
    sigma = f"{abs(z_peak):.1f} robust standard deviations {direction}"
    exp_txt = f"its expected value of {_fmt(expected, unit)} under the current operating conditions"
    if kind in (AnomalyType.SPIKE, AnomalyType.DROP):
        word = "spiked" if kind is AnomalyType.SPIKE else "dropped"
        text = f"{name.capitalize()} {word} to {_fmt(observed, unit)}, {sigma} {exp_txt}, for {span}."
    elif kind is AnomalyType.DRIFT:
        text = (f"{name.capitalize()} showed a gradual drift {direction} {exp_txt}: the deviation grew from "
                f"{abs(z_start):.1f} to {abs(z_peak):.1f} robust standard deviations over {span}.")
    elif kind is AnomalyType.PERSISTENT:
        text = (f"{name.capitalize()} stayed {sigma} {exp_txt} for {span}, "
                f"a persistent abnormal operating condition (peak {_fmt(observed, unit)}).")
    else:
        text = (f"{name.capitalize()} moved abruptly to {_fmt(observed, unit)}, {sigma} {exp_txt}, "
                f"and stayed there for {span}.")
    if train_range and observed is not None and not (train_range[0] <= observed <= train_range[1]):
        text += (f" The value is outside the range seen during baseline operation "
                 f"({_fmt(train_range[0], unit)} to {_fmt(train_range[1], unit)}).")
    if contextual:
        text += " The value is still within its normal range, but inconsistent with the load and ambient conditions."
    if rolling_baseline is not None and observed is not None:
        text += f" The 60-step rolling baseline was {_fmt(rolling_baseline, unit)}."
    if related:
        text += (f" Abnormal at the same time: {', '.join(_label(r) for r in related)} "
                 "(co-occurrence only; this is not a causal statement).")
    return text


def explain_multivariate(*, method: str, score: float, threshold: float, steps: int,
                         top: list[tuple[str, float]]) -> str:
    parts = ", ".join(f"{_label(v)} ({z:+.1f})" for v, z in top)
    label = "Isolation Forest" if method == "iforest" else "Mahalanobis distance"
    return (f"Multiple sensor variables became abnormal together: the joint pattern deviated from normal "
            f"behaviour ({label} {score:.1f} vs alarm threshold {threshold:.1f}) for {steps} steps. "
            f"Largest deviations (robust z): {parts}. Co-occurrence only; this is not a causal statement.")
