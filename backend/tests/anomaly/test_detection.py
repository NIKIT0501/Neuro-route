"""Injected anomalies on small synthetic signals with a known ground truth."""

import numpy as np
import pandas as pd
import pytest

from app.anomaly.results import AnomalyType, Severity
from tests.anomaly.conftest import CORE, TRAIN, make_frame, run_engine


def by(report, method=None, variable=None):
    return [a for a in report.anomalies
            if (method is None or a.method == method) and (variable is None or a.variable == variable)]


def test_normal_operation_raises_no_univariate_alarms(frame):
    _, run = run_engine(frame, ["robust_z", "cusum"])
    assert run.report.anomalies == []
    assert run.report.monitored_rows == len(frame) - TRAIN


def test_sudden_spike_is_a_point_anomaly(frame):
    frame.iloc[700, 0] += 15
    _, run = run_engine(frame, ["robust_z"])
    (a,) = by(run.report, "robust_z", "a")
    assert a.anomaly_type is AnomalyType.SPIKE and a.direction == "above"
    assert a.detected_at == frame.index[700] and a.duration_steps <= 2
    assert a.severity is Severity.MEDIUM  # ~15 sigma = 3.75x the 4-sigma alarm level
    assert a.observed_value > a.expected_value + 10
    assert "spiked" in a.explanation


def test_a_much_larger_spike_is_critical(frame):
    frame.iloc[700, 0] += 60
    _, run = run_engine(frame, ["robust_z"])
    (a,) = by(run.report, "robust_z", "a")
    assert a.severity is Severity.CRITICAL


def test_sudden_drop_is_flagged_as_drop(frame):
    frame.iloc[700, 1] -= 15
    _, run = run_engine(frame, ["robust_z"])
    (a,) = by(run.report, "robust_z", "b")
    assert a.anomaly_type is AnomalyType.DROP and a.direction == "below"
    assert "dropped" in a.explanation


def test_level_shift_is_detected_quickly_and_not_called_persistent(frame):
    frame.iloc[600:640, 0] += 6
    _, run = run_engine(frame, ["robust_z"])
    (a,) = by(run.report, "robust_z", "a")
    assert a.anomaly_type is AnomalyType.LEVEL_SHIFT
    assert 0 <= (a.detected_at - frame.index[600]).total_seconds() / 60 <= 5
    assert abs(a.duration_steps - 40) <= 4


def test_persistent_abnormal_condition_is_escalated(frame):
    frame.iloc[600:900, 2] += 5
    _, run = run_engine(frame, ["robust_z"])
    (a,) = by(run.report, "robust_z", "c")
    assert a.anomaly_type is AnomalyType.PERSISTENT and a.duration_steps >= 290
    assert a.severity_basis.count("escalated") == 1
    assert "persistent" in a.explanation


def test_gradual_drift_is_caught_by_cusum_before_it_gets_large(frame):
    ramp = np.linspace(0, 8, 300)
    frame.iloc[600:900, 0] += ramp
    frame.iloc[900:1100, 0] += 8
    _, run = run_engine(frame, ["cusum"])
    (a,) = by(run.report, "cusum", "a")
    assert a.anomaly_type is AnomalyType.DRIFT
    lag = (a.detected_at - frame.index[600]).total_seconds() / 60
    assert 0 < lag < 200  # detected well before the ramp finishes (the ramp reaches 8 sigma at step 300)
    assert "gradual drift" in a.explanation


def test_multiple_simultaneous_sensors_form_a_collective_anomaly(frame):
    frame.iloc[800:900, :] += 4
    _, run = run_engine(frame)
    joint = by(run.report, "mahalanobis", "multivariate")
    assert len(joint) == 1 and joint[0].anomaly_type is AnomalyType.COLLECTIVE
    assert set(joint[0].related_variables) <= {"a", "b", "c"} and joint[0].related_variables
    assert "Multiple sensor variables became abnormal together" in joint[0].explanation
    uni = by(run.report, "robust_z", "a")
    assert uni and set(uni[0].related_variables) == {"b", "c"}
    assert "not a causal statement" in uni[0].explanation


def test_missing_values_are_skipped_not_alarmed(frame):
    frame.iloc[700:760, 0] = np.nan
    frame.iloc[900, 1] = np.nan
    _, run = run_engine(frame, ["robust_z", "cusum"])
    assert run.report.anomalies == []
    assert run.report.skipped_missing_rows == 61
    assert not run.outputs["robust_z"].alarms.iloc[700:760].any().any()


def test_nan_gap_does_not_hide_a_later_anomaly(frame):
    frame.iloc[700:720, 0] = np.nan
    frame.iloc[800:830, 0] += 8
    _, run = run_engine(frame, ["robust_z"])
    assert len(by(run.report, "robust_z", "a")) == 1


def test_alarms_are_never_raised_inside_the_training_window():
    frame = make_frame()
    frame.iloc[100, 0] += 30  # contamination inside the baseline window
    _, run = run_engine(frame, ["robust_z"])
    assert all(a.detected_at > frame.index[TRAIN - 1] for a in run.report.anomalies)


def test_contextual_anomaly_inside_the_normal_range():
    """Temperature that is normal in absolute terms but wrong for the commanded load."""
    n = 1500
    idx = pd.date_range("2026-01-01", periods=n, freq="60s", name="timestamp")
    rng = np.random.default_rng(1)
    load = 50 + 30 * np.sin(np.arange(n) / 60)
    temp = 40 + 0.5 * load + rng.normal(0, 0.3, n)
    frame = pd.DataFrame({"load_setpoint_pct": load, "motor_temp_c": temp}, index=idx)
    low_load = (np.arange(n) > 800) & (load < 35)
    frame.loc[low_load, "motor_temp_c"] += 6  # still inside the range seen at high load
    assert frame.loc[low_load, "motor_temp_c"].max() < frame["motor_temp_c"].iloc[:600].max()
    _, run = run_engine(frame, ["robust_z"])
    found = by(run.report, "robust_z", "motor_temp_c")
    assert found and all(a.contextual for a in found)
    assert "inconsistent with the load" in found[0].explanation
    # ordinary load swings alone must not alarm
    clean = frame.copy()
    clean["motor_temp_c"] = 40 + 0.5 * clean["load_setpoint_pct"] + rng.normal(0, 0.3, n)
    _, quiet = run_engine(clean, ["robust_z"])
    assert by(quiet.report, "robust_z", "motor_temp_c") == []


def test_planned_shutdown_raises_no_alarm():
    n = 1500
    idx = pd.date_range("2026-01-01", periods=n, freq="60s", name="timestamp")
    rng = np.random.default_rng(2)
    load = 70 + rng.normal(0, 2, n)
    load[900:930] = 0  # shutdown
    temp = 30 + 0.6 * load + rng.normal(0, 0.3, n)
    temp[900:960] = np.where(np.arange(900, 960) < 930, 25, 30 + np.linspace(-10, 0, 60))  # cool-down / restart transient
    frame = pd.DataFrame({"load_setpoint_pct": load, "motor_temp_c": temp}, index=idx)
    _, run = run_engine(frame, ["robust_z", "cusum"])
    assert run.report.out_of_context_rows >= 30
    assert run.report.anomalies == []


@pytest.mark.parametrize("method", CORE)
def test_every_anomaly_has_the_standard_fields(frame, method):
    frame.iloc[600:700, :] += 7
    _, run = run_engine(frame, [method])
    assert run.report.anomalies
    for a in run.report.anomalies:
        assert a.method == method and a.explanation and a.severity_basis
        assert a.onset_at <= a.detected_at <= a.end_at and a.score >= a.threshold
        assert a.severity in set(Severity)
        assert isinstance(a.related_features, dict)


def test_explanations_do_not_make_causal_claims(default_run):
    _, run = default_run
    text = " ".join(a.explanation.lower() for a in run.report.anomalies)
    for banned in ("root cause", "caused by", "because of", "due to", "failure probability"):
        assert banned not in text


def test_onset_is_not_after_detection(default_run):
    _, run = default_run
    assert all(a.onset_at <= a.detected_at for a in run.report.anomalies)
    cusum = [a for a in run.report.anomalies if a.method == "cusum"]
    assert cusum and any(a.onset_at < a.detected_at for a in cusum)


def test_explanation_reports_duration_in_real_minutes(frame):
    frame.iloc[600:700, 0] += 7  # 60-second sampling, ~100 steps
    _, run = run_engine(frame, ["robust_z"])
    text = by(run.report, "robust_z", "a")[0].explanation
    assert "~100 min" in text or "~99 min" in text or "~101 min" in text
