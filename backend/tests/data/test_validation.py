import numpy as np
import pandas as pd

from app.data.validation.validator import validate_events, validate_metrics
from app.data.variables import specs_for_columns


def _frame(n: int = 50) -> pd.DataFrame:
    ts = pd.date_range("2026-01-01", periods=n, freq="60s")
    rng = np.random.default_rng(0)
    return pd.DataFrame({"timestamp": ts.astype(str), "a": rng.normal(10, 1, n), "b": rng.normal(5, 1, n)})


def codes(report) -> set[str]:
    return {i.code for i in report.issues}


def test_valid_frame_passes():
    report = validate_metrics(_frame())
    assert report.is_valid and not report.issues


def test_missing_timestamp_column_is_error():
    report = validate_metrics(_frame().drop(columns="timestamp"))
    assert not report.is_valid and "missing_required_column" in codes(report)


def test_empty_and_too_few_rows():
    assert "empty_dataset" in codes(validate_metrics(pd.DataFrame()))
    assert "too_few_rows" in codes(validate_metrics(_frame(5)))


def test_unparseable_timestamps_are_error():
    df = _frame()
    df.loc[3, "timestamp"] = "not a date"
    report = validate_metrics(df)
    assert "invalid_timestamps" in codes(report) and not report.is_valid


def test_non_numeric_values_detected():
    df = _frame()
    df["a"] = df["a"].astype(object)
    df.loc[2, "a"] = "abc"
    report = validate_metrics(df)
    assert "non_numeric_values" in codes(report)
    assert report.is_valid  # one bad cell is repairable (warning)
    df["b"] = "text"
    assert not validate_metrics(df).is_valid  # column is not numeric at all


def test_duplicate_timestamps_and_rows_detected():
    df = pd.concat([_frame(), _frame().iloc[[4]]], ignore_index=True)
    c = codes(validate_metrics(df))
    assert {"duplicate_timestamps", "duplicate_rows", "unsorted_timestamps"} <= c


def test_invalid_values_inf_and_out_of_range():
    df = _frame()
    df["motor_rpm"] = 1000.0
    df.loc[1, "motor_rpm"] = -50.0
    df.loc[2, "motor_rpm"] = np.inf
    report = validate_metrics(df, specs=specs_for_columns(["a", "b", "motor_rpm"]))
    assert {"out_of_range", "infinite_values"} <= codes(report)


def test_all_missing_and_constant_columns():
    df = _frame()
    df["c"] = np.nan
    df["d"] = 3.0
    c = codes(validate_metrics(df))
    assert "all_missing" in c and "constant_column" in c


def test_high_missing_rate_and_irregular_sampling_warn():
    df = _frame(100)
    df.loc[:40, "a"] = np.nan
    df = df.drop(index=range(10, 60, 2)).reset_index(drop=True)
    c = codes(validate_metrics(df))
    assert "high_missing_rate" in c and "irregular_sampling" in c


def test_events_validation():
    assert validate_events(None).is_valid
    assert not validate_events(pd.DataFrame({"timestamp": ["2026-01-01"]})).is_valid
    ev = pd.DataFrame({"timestamp": ["2026-01-01", "bad"], "event_type": ["x", "y"],
                       "severity": ["high", "weird"]})
    report = validate_events(ev)
    assert report.is_valid and {"invalid_timestamps", "unknown_severity"} <= codes(report)
