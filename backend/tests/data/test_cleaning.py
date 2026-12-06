import numpy as np
import pandas as pd

from app.data.preprocessing.cleaning import CleaningConfig, clean_events, clean_metrics
from app.data.variables import METRIC_COLUMNS, specs_for_columns


def _frame(n: int = 300, seed: int = 0) -> pd.DataFrame:
    ts = pd.date_range("2026-01-01", periods=n, freq="60s")
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"timestamp": ts, "a": 50 + rng.normal(0, 1, n), "b": 20 + rng.normal(0, 0.5, n)})


def test_duplicates_removed_and_sorted():
    df = _frame()
    messy = pd.concat([df, df.iloc[[5, 6]]]).sample(frac=1.0, random_state=1)
    clean, _, report = clean_metrics(messy)
    assert report.duplicate_timestamps_removed == 2
    assert len(clean) == len(df) and clean.index.is_monotonic_increasing


def test_short_gaps_filled_long_gaps_left_missing():
    df = _frame()
    df.loc[10:12, "a"] = np.nan  # 3 steps -> filled
    df.loc[50:69, "b"] = np.nan  # 20 steps -> only first 5 filled
    clean, _, report = clean_metrics(df, CleaningConfig(fill_limit=5))
    assert clean["a"].isna().sum() == 0
    assert clean["b"].isna().sum() == 15
    assert report.missing_before_fill == 23 and report.missing_filled == 8
    assert report.missing_after_fill == {"b": 15}


def test_forward_fill_uses_only_past_values():
    df = _frame()
    df.loc[10:12, "a"] = np.nan
    clean, _, _ = clean_metrics(df, CleaningConfig(despike=False))
    original = df["a"].to_numpy()
    assert (clean["a"].iloc[10:13] == original[9]).all()


def test_interpolation_option():
    df = _frame()
    df.loc[10:12, "a"] = np.nan
    clean, _, _ = clean_metrics(df, CleaningConfig(fill_method="interpolate", despike=False))
    assert original_between(clean["a"].iloc[11], df["a"].iloc[9], df["a"].iloc[13])


def original_between(value: float, low: float, high: float) -> bool:
    return min(low, high) - 1e-9 <= value <= max(low, high) + 1e-9


def test_missing_timestamps_are_regularized():
    df = _frame().drop(index=[20, 21]).reset_index(drop=True)
    clean, _, report = clean_metrics(df, CleaningConfig(despike=False))
    assert len(clean) == 300 and report.rows_added_by_regularization == 2


def test_invalid_values_become_missing():
    df = _frame()
    df["motor_rpm"] = 1000.0
    df.loc[5, "motor_rpm"] = -999.0
    df.loc[6, "motor_rpm"] = np.inf
    clean, _, report = clean_metrics(df, CleaningConfig(despike=False),
                                     specs_for_columns(list(df.columns[1:])))
    assert report.invalid_values_nullified == {"motor_rpm": 2}
    assert clean["motor_rpm"].iloc[5] == 1000.0  # then forward filled


def test_isolated_spike_corrected_but_step_and_sustained_shift_kept():
    df = _frame(400)
    df.loc[100, "a"] += 40.0  # isolated spike
    df.loc[200:, "b"] += 15.0  # genuine step change (e.g. a failure)
    df.loc[300:340, "a"] += 12.0  # sustained deviation
    clean, mask, report = clean_metrics(df)
    assert abs(clean["a"].iloc[100] - 50) < 4  # spike repaired
    assert report.spikes_corrected.get("a", 0) >= 1
    assert abs(clean["b"].iloc[210:].mean() - 35) < 1  # step preserved
    assert clean["a"].iloc[310:335].mean() > 58  # sustained shift preserved
    assert mask["a"].iloc[100]  # spike was flagged


def test_outliers_are_flagged_not_silently_removed():
    df = _frame(400)
    df.loc[150:152, "a"] += 30.0  # 3-step excursion: not auto-corrected
    clean, mask, report = clean_metrics(df)
    assert mask["a"].iloc[150:153].all()
    assert (clean["a"].iloc[150:153] > 70).all()  # kept for downstream analysis


def test_despike_can_be_disabled():
    df = _frame(400)
    df.loc[100, "a"] += 40.0
    clean, _, report = clean_metrics(df, CleaningConfig(despike=False))
    assert clean["a"].iloc[100] > 80 and not report.spikes_corrected


def test_original_units_preserved_on_generated_data(generated, pipeline):
    """Cleaning must not rescale: medians stay in physical units."""
    med = pipeline.clean.median()
    assert 60 < med["motor_temp_c"] < 80
    assert 30 < med["coolant_flow_lpm"] < 45
    assert list(pipeline.clean.columns) == list(METRIC_COLUMNS)


def test_cleaning_repairs_injected_defects(generated, pipeline):
    log = generated.issues_log
    report = pipeline.cleaning
    assert report.duplicate_timestamps_removed == log["duplicate_rows"]
    flagged = sum(bool(pipeline.outlier_mask.iloc[s["row"]][s["column"]]) for s in log["spikes"])
    assert flagged >= 0.7 * len(log["spikes"])
    remaining = sum(report.missing_after_fill.values())
    assert remaining == sum(max(g["length"] - 5, 0) for g in log["gaps"])  # only long gaps remain


def test_cleaning_preserves_genuine_failures(generated, pipeline):
    """Fault periods must survive cleaning: compare with the measured (pre-defect) values."""
    cooling = (generated.labels["scenario"] == "cooling_degradation").to_numpy() & \
        generated.labels["is_abnormal"].to_numpy()
    before = generated.measured_clean.loc[cooling, "motor_temp_c"].mean()
    after = pipeline.clean.loc[cooling, "motor_temp_c"].mean()
    assert abs(before - after) < 0.5
    assert pipeline.clean["motor_temp_c"].max() > 85  # overheating still visible


def test_clean_events_normalizes():
    raw = pd.DataFrame({
        "timestamp": ["2026-01-01 00:05:00", "2026-01-01 00:01:00", "2026-01-01 00:01:00", "bad"],
        "event_type": ["Pressure Drop", "Pressure Drop", "Pressure Drop", "x"],
        "severity": ["HIGH", "weird", "weird", "low"],
    })
    ev = clean_events(raw)
    assert len(ev) == 2 and ev["timestamp"].is_monotonic_increasing
    assert set(ev["event_type"]) == {"pressure_drop"}
    assert set(ev["severity"]) <= {"low", "medium", "high", "critical"}
    assert (ev["component"] == "unknown").all()
    assert clean_events(None).empty
