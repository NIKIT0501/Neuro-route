import hashlib

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from app.data.generators.config import GeneratorConfig
from app.data.generators.events import EVENT_COLUMNS
from app.data.generators.faults import ABNORMAL_SEVERITY_THRESHOLD, SCENARIO_NAMES
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.variables import FAULT_NODES, METRIC_COLUMNS, TIMESTAMP_COLUMN


def _digest(df: pd.DataFrame) -> str:
    return hashlib.sha256(df.to_csv(index=False).encode()).hexdigest()


def test_default_dataset_size_and_columns(generated):
    raw = generated.metrics_raw
    assert list(raw.columns) == [TIMESTAMP_COLUMN, *METRIC_COLUMNS]
    assert raw[TIMESTAMP_COLUMN].nunique() >= 10_000
    assert generated.metadata["n_observations"] >= 10_000


def test_timestamps_are_consistent(generated):
    ts = pd.to_datetime(generated.metrics_raw[TIMESTAMP_COLUMN]).drop_duplicates()
    assert ts.is_monotonic_increasing
    assert (ts.diff().dropna() == pd.Timedelta(seconds=60)).all()


def test_reproducible_with_same_seed():
    cfg = GeneratorConfig(seed=7, n_steps=3_000)
    a, b = generate(cfg), generate(cfg)
    assert _digest(a.metrics_raw) == _digest(b.metrics_raw)
    assert _digest(a.events) == _digest(b.events)
    assert _digest(a.labels) == _digest(b.labels)
    assert a.ground_truth == b.ground_truth
    pd.testing.assert_frame_equal(a.true_states, b.true_states)


def test_different_seed_changes_data():
    a = generate(GeneratorConfig(seed=1, n_steps=3_000))
    b = generate(GeneratorConfig(seed=2, n_steps=3_000))
    assert _digest(a.metrics_raw) != _digest(b.metrics_raw)


def test_configurable_size_and_frequency():
    g = generate(GeneratorConfig(seed=3, n_steps=4_000, step_seconds=30))
    ts = pd.to_datetime(g.metrics_raw[TIMESTAMP_COLUMN]).drop_duplicates()
    assert len(ts) == 4_000
    assert (ts.diff().dropna() == pd.Timedelta(seconds=30)).all()


def test_scenario_subset_and_validation():
    g = generate(GeneratorConfig(seed=3, n_steps=4_000, scenarios=["bearing_degradation"]))
    assert set(g.labels["scenario"]) == {"normal", "bearing_degradation", "maintenance"}
    with pytest.raises(ValidationError):
        GeneratorConfig(scenarios=["does_not_exist"])
    with pytest.raises(ValidationError):
        GeneratorConfig(n_steps=10)


def test_all_failure_scenarios_present(generated):
    seen = set(generated.labels["scenario"])
    assert set(SCENARIO_NAMES) - {"preventive_maintenance"} <= seen
    assert {"normal", "maintenance"} <= seen
    assert len(generated.ground_truth["episodes"]) == len(SCENARIO_NAMES)


def test_mixture_of_normal_and_abnormal(generated):
    frac = generated.labels["is_abnormal"].mean()
    assert 0.10 < frac < 0.50


def test_labels_align_with_injected_schedule(generated):
    labels = generated.labels
    n = len(labels)
    for ep in generated.schedule:
        in_episode = (labels["episode_id"] == ep.episode_id).to_numpy()
        assert in_episode.any()
        for spec in ep.faults:
            sev = labels[f"{spec.fault}_severity"].to_numpy()
            assert sev[ep.start:ep.end].max() > 0
            assert sev[spec.start - 1] == 0 or spec.start == 0
            assert sev[ep.end] == 0  # maintenance removes the fault
    # outside every episode no fault is active
    outside = (labels["episode_id"] == 0).to_numpy()
    for fault in FAULT_NODES:
        assert labels.loc[outside, f"{fault}_severity"].max() == 0
    assert n == generated.metadata["n_observations"]
    assert (labels.loc[labels["is_abnormal"], [f"{f}_severity" for f in FAULT_NODES]]
            .max(axis=1) >= ABNORMAL_SEVERITY_THRESHOLD).all()


def test_labels_are_separate_from_metrics(generated):
    assert not set(LABEL_COLUMNS) & set(generated.metrics_raw.columns)
    assert not set(LABEL_COLUMNS) & set(generated.events.columns)


def _mean(g, scenario, col, only_abnormal=True):
    mask = (g.labels["scenario"] == scenario).to_numpy()
    if only_abnormal:
        mask = mask & g.labels["is_abnormal"].to_numpy()
    return g.measured_clean.loc[mask, col].mean()


def _normal(g, col):
    mask = ((g.labels["scenario"] == "normal") & ~g.labels["is_abnormal"]).to_numpy()
    return g.measured_clean.loc[mask, col].mean()


def test_cooling_degradation_raises_motor_temperature(generated):
    assert _mean(generated, "cooling_degradation", "coolant_flow_lpm") < _normal(generated, "coolant_flow_lpm") - 10
    assert _mean(generated, "cooling_degradation", "motor_temp_c") > _normal(generated, "motor_temp_c") + 8


def test_pressure_loss_slows_conveyor_and_production(generated):
    assert _mean(generated, "hydraulic_pressure_loss", "hydraulic_pressure_bar") < _normal(generated, "hydraulic_pressure_bar") - 30
    assert _mean(generated, "hydraulic_pressure_loss", "production_output_upm") < _normal(generated, "production_output_upm") * 0.8


def test_bearing_degradation_raises_vibration_and_temperature(generated):
    assert _mean(generated, "bearing_degradation", "motor_vibration_mm_s") > _normal(generated, "motor_vibration_mm_s") + 1.0
    assert _mean(generated, "bearing_degradation", "motor_temp_c") > _normal(generated, "motor_temp_c") + 1.5


def test_sensor_malfunction_misleads_without_physical_effect(generated):
    mask = ((generated.labels["scenario"] == "sensor_malfunction")
            & generated.labels["is_abnormal"]).to_numpy()
    measured = generated.measured_clean.loc[mask, "motor_temp_c"].mean()
    true = generated.true_states.loc[mask, "motor_temp_c"].mean()
    assert measured - true > 15  # misleading reading
    # the physical system and production are unaffected
    assert abs(true - _normal(generated, "motor_temp_c")) < 6
    assert abs(_mean(generated, "sensor_malfunction", "production_output_upm")
               - _normal(generated, "production_output_upm")) < 6


def test_multi_fault_episode_overlaps_several_faults(generated):
    ep = next(e for e in generated.schedule if e.name == "multi_fault")
    assert {f.fault for f in ep.faults} == {"fault_cooling", "fault_bearing", "fault_pressure"}
    window = generated.labels.iloc[ep.start:ep.end]
    both = (window["fault_cooling_severity"] > 0.3) & (window["fault_bearing_severity"] > 0.3)
    assert both.sum() > 100


def test_interaction_accelerates_bearing_wear(generated):
    ep = next(e for e in generated.schedule if e.name == "multi_fault")
    bearing = next(f for f in ep.faults if f.fault == "fault_bearing")
    peak_effective = generated.labels["fault_bearing_severity"].iloc[ep.start:ep.end].max()
    assert peak_effective > bearing.peak  # cooling loss pushes wear beyond the base severity


def test_events_structure_and_alignment(generated):
    ev = generated.events
    assert list(ev.columns) == EVENT_COLUMNS
    assert ev["timestamp"].is_monotonic_increasing
    assert set(ev["severity"]) <= {"low", "medium", "high", "critical"}
    assert {"equipment_shutdown", "maintenance_activity", "sensor_malfunction"} <= set(ev["event_type"])
    # alarms are inhibited while the motor is stopped
    stopped = generated.measured_clean.index[generated.measured_clean["motor_rpm"] < 330]
    alarms = ev[ev["event_type"].isin(["pressure_drop", "abnormal_vibration", "motor_overheating_warning",
                                       "cooling_system_degradation"])]
    assert not alarms["timestamp"].isin(stopped).any()
    # overheating alarms only occur in episodes that heat the motor or fake it
    lab = generated.labels.set_index(TIMESTAMP_COLUMN)
    heat = ev[ev["event_type"] == "motor_overheating_warning"]["timestamp"]
    assert set(lab.loc[heat, "scenario"]) <= {"cooling_degradation", "multi_fault",
                                              "sensor_malfunction", "bearing_degradation"}


def test_quality_issues_are_injected_and_logged(generated):
    log = generated.issues_log
    raw = generated.metrics_raw
    assert len(raw) == generated.metadata["n_observations"] + 5
    assert raw.duplicated().sum() == 5
    assert raw[list(METRIC_COLUMNS)].isna().sum().sum() >= log["missing_cells"] * 0.9
    assert len(log["spikes"]) >= 5


def test_clean_mode_has_no_defects():
    g = generate(GeneratorConfig(seed=5, n_steps=3_000, inject_quality_issues=False))
    assert len(g.metrics_raw) == 3_000
    assert g.metrics_raw.isna().sum().sum() == 0
    assert g.metrics_raw.duplicated().sum() == 0


def test_values_stay_in_realistic_ranges(generated):
    m = generated.measured_clean
    assert (m >= 0).all().all()
    assert m["motor_temp_c"].max() < 120
    assert m["hydraulic_pressure_bar"].max() < 250
    assert np.isfinite(m.to_numpy()).all()
