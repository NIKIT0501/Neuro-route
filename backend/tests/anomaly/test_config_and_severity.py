import pytest
from pydantic import ValidationError

from app.anomaly.config import AnomalyConfig, SeverityThresholds
from app.anomaly.results import Severity
from app.anomaly.severity import severity_from_ratio

TH = SeverityThresholds()


@pytest.mark.parametrize("ratio,expected", [(1.0, Severity.LOW), (1.99, Severity.LOW), (2.0, Severity.MEDIUM),
                                            (3.9, Severity.MEDIUM), (4.0, Severity.HIGH), (7.9, Severity.HIGH),
                                            (8.0, Severity.CRITICAL), (500.0, Severity.CRITICAL)])
def test_severity_levels_by_ratio(ratio, expected):
    assert severity_from_ratio(ratio, 1, TH)[0] is expected


def test_persistence_escalates_one_level_but_not_beyond_critical():
    assert severity_from_ratio(1.5, 59, TH)[0] is Severity.LOW
    level, basis = severity_from_ratio(1.5, 60, TH)
    assert level is Severity.MEDIUM and "escalated" in basis
    assert severity_from_ratio(9.0, 500, TH)[0] is Severity.CRITICAL


def test_thresholds_are_configurable():
    custom = SeverityThresholds(medium=1.5, high=2.0, critical=3.0, persistence_steps=10)
    assert severity_from_ratio(2.5, 1, custom)[0] is Severity.HIGH
    assert severity_from_ratio(1.2, 10, custom)[0] is Severity.MEDIUM


def test_severity_ordering_enum():
    assert [s.rank for s in Severity] == [0, 1, 2, 3]


@pytest.mark.parametrize("kwargs", [
    {"severity": {"medium": 4, "high": 2, "critical": 8}},
    {"methods": ["cusum", "cusum"]},
    {"methods": ["nope"]},
    {"methods": []},
    {"train_steps": 10},
    {"sustained_z": 9.0, "point_z": 8.0},
    {"context_windows": [0]},
])
def test_invalid_configuration_is_rejected(kwargs):
    with pytest.raises(ValidationError):
        AnomalyConfig(**kwargs)


def test_defaults_are_numpy_only():
    assert "iforest" not in AnomalyConfig().methods
