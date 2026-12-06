import numpy as np
import pandas as pd
import pytest

from app.data.generators.industrial import LABEL_COLUMNS
from app.data.preprocessing.features import FeatureConfig, build_features, feature_names
from app.data.preprocessing.scaling import RobustScaler
from app.data.variables import METRIC_COLUMNS


def test_feature_names_and_shape(pipeline):
    cfg = FeatureConfig()
    expected = feature_names(list(METRIC_COLUMNS), cfg)
    feats = pipeline.features
    assert set(expected) <= set(feats.columns)
    assert {"health__cooling", "health__hydraulic", "health__bearing", "health__thermal"} <= set(feats.columns)
    assert len(feats) == len(pipeline.clean)


def test_rolling_mean_lag_and_rate_of_change_are_correct(pipeline):
    clean, feats = pipeline.clean, pipeline.features
    x = clean["motor_temp_c"]
    t = 500
    assert feats["motor_temp_c__roll_mean_10"].iloc[t] == pytest.approx(x.iloc[t - 9:t + 1].mean())
    assert feats["motor_temp_c__roll_std_10"].iloc[t] == pytest.approx(x.iloc[t - 9:t + 1].std())
    assert feats["motor_temp_c__lag_2"].iloc[t] == x.iloc[t - 2]
    assert feats["motor_temp_c__roc_1"].iloc[t] == pytest.approx(x.iloc[t] - x.iloc[t - 1])
    assert feats["motor_temp_c__ma_60"].iloc[t] == pytest.approx(x.iloc[t - 59:t + 1].mean())


def test_no_future_leakage():
    """Features at time t must not change when later data is removed."""
    rng = np.random.default_rng(0)
    n = 400
    idx = pd.date_range("2026-01-01", periods=n, freq="60s")
    df = pd.DataFrame({c: rng.normal(size=n).cumsum() + 50 for c in
                       ["motor_rpm", "motor_temp_c", "coolant_flow_lpm", "motor_vibration_mm_s",
                        "hydraulic_pressure_bar"]}, index=idx)
    full = build_features(df)
    for t in (80, 200, 399):
        partial = build_features(df.iloc[: t + 1])
        pd.testing.assert_series_equal(partial.iloc[t], full.iloc[t], check_names=False)


def test_leakage_on_pipeline_data(pipeline):
    """Perturbing the future of the cleaned data leaves past features untouched."""
    clean = pipeline.clean.copy()
    t = 3000
    altered = clean.copy()
    altered.iloc[t + 1:] = altered.iloc[t + 1:] * 3 + 100
    a, b = build_features(clean).iloc[: t + 1], build_features(altered).iloc[: t + 1]
    pd.testing.assert_frame_equal(a, b)


def test_features_never_use_labels(generated, pipeline):
    cols = set(pipeline.features.columns) | set(pipeline.clean.columns)
    assert not cols & set(LABEL_COLUMNS)
    assert not any(c.startswith(("fault_", "scenario", "is_abnormal")) for c in cols)
    assert pipeline.quality.leakage_checks.passed


def test_originals_are_untouched_by_feature_engineering(pipeline):
    table = pipeline.processed_table().set_index("timestamp")
    pd.testing.assert_frame_equal(table[list(METRIC_COLUMNS)], pipeline.clean, check_freq=False)


def test_health_indicators_reflect_faults(generated, pipeline):
    feats = pipeline.features
    lab = generated.labels

    def avg(scenario, col):
        mask = ((lab["scenario"] == scenario) & lab["is_abnormal"]).to_numpy()
        return feats.loc[mask, col].mean()

    normal = ((lab["scenario"] == "normal")).to_numpy()
    assert avg("cooling_degradation", "health__cooling") < feats.loc[normal, "health__cooling"].mean() - 0.2
    assert avg("hydraulic_pressure_loss", "health__hydraulic") < feats.loc[normal, "health__hydraulic"].mean() - 0.2
    assert avg("bearing_degradation", "health__bearing") < feats.loc[normal, "health__bearing"].mean() - 0.2
    assert avg("cooling_degradation", "health__thermal") < feats.loc[normal, "health__thermal"].mean() - 0.3


def test_health_indicators_are_nan_when_stopped(generated, pipeline):
    stopped = (pipeline.clean["motor_rpm"].rolling(10).mean() < 330).to_numpy()
    assert stopped.any()
    assert pipeline.features.loc[stopped, "health__cooling"].isna().all()


def test_custom_feature_config():
    idx = pd.date_range("2026-01-01", periods=100, freq="60s")
    df = pd.DataFrame({"x": np.arange(100.0)}, index=idx)
    feats = build_features(df, FeatureConfig(window=5, long_window=20, lags=(1,), include_health=False))
    assert set(feats.columns) == {"x__roll_mean_5", "x__roll_std_5", "x__ma_20", "x__roc_1", "x__lag_1"}


def test_robust_scaler_roundtrip_and_params():
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"a": rng.normal(100, 5, 500), "b": rng.normal(-3, 0.1, 500), "const": 7.0})
    df.loc[10, "a"] = 1e6  # an outlier must not distort the scale
    scaler = RobustScaler().fit(df)
    z = scaler.transform(df)
    assert abs(z["a"].median()) < 1e-9 and 0.9 < z["a"].iloc[20:].std() < 1.1
    assert (z["const"] == 0).all()  # constant column handled without division by zero
    pd.testing.assert_frame_equal(scaler.inverse_transform(z), df)
    again = RobustScaler.from_dict(scaler.to_dict())
    pd.testing.assert_frame_equal(again.transform(df), z)
