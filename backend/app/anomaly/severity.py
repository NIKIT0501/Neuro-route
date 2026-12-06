"""Severity assignment (configurable; see SeverityThresholds)."""

from app.anomaly.config import SeverityThresholds
from app.anomaly.results import Severity


def severity_from_ratio(ratio: float, duration_steps: int, th: SeverityThresholds) -> tuple[Severity, str]:
    """ratio = peak evidence / alarm threshold.

    LOW    ratio <  medium
    MEDIUM ratio >= medium, HIGH ratio >= high, CRITICAL ratio >= critical
    An episode lasting >= persistence_steps is escalated by one level (persistent
    abnormal operation matters more than a brief one).
    Severity describes how unusual the behaviour is; it is not a failure probability.
    """
    if ratio >= th.critical:
        level = Severity.CRITICAL
    elif ratio >= th.high:
        level = Severity.HIGH
    elif ratio >= th.medium:
        level = Severity.MEDIUM
    else:
        level = Severity.LOW
    basis = f"peak evidence is {ratio:.1f}x the alarm threshold"
    if duration_steps >= th.persistence_steps and level is not Severity.CRITICAL:
        level = list(Severity)[level.rank + 1]
        basis += f"; escalated one level because it lasted {duration_steps} steps (>= {th.persistence_steps})"
    return level, basis
