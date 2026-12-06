"""The engine on the Phase 2 synthetic dataset (labels used only to score)."""

import numpy as np
import pytest

from app.anomaly.detectors import sklearn_available
from app.anomaly.engine import ENSEMBLE, AnomalyEngine
from app.anomaly.evaluation import evaluate
from app.anomaly.config import AnomalyConfig
from tests.anomaly.conftest import CORE

SCENARIOS = {"cooling_degradation", "hydraulic_pressure_loss", "bearing_degradation",
             "sensor_malfunction", "multi_fault"}


@pytest.fixture(scope="module")
def report(generated, default_run):
    _, run = default_run
    return evaluate(run.row_alarms, generated.labels, run.train_end, 60.0)


def test_every_failure_episode_is_detected_by_every_core_method(report):
    for name in CORE + [ENSEMBLE]:
        m = report.methods[name]
        assert m.episodes == 5 and m.episodes_detected == 5, name
        assert {s.scenario for s in m.per_scenario} == SCENARIOS


def test_core_methods_have_high_recall_and_low_false_alarm_rate(report):
    for name in CORE + [ENSEMBLE]:
        m = report.methods[name]
        assert m.recall > 0.95 and m.false_positive_rate < 0.03 and m.precision > 0.9, (name, m.model_dump())


def test_recall_is_high_in_each_scenario_and_latency_is_short(report):
    for name in CORE:
        for s in report.methods[name].per_scenario:
            assert s.recall > 0.9, (name, s.scenario)
            assert s.mean_latency_steps is not None and s.mean_latency_steps <= 30, (name, s.scenario)


def test_planned_maintenance_is_not_alarmed(report):
    for name in CORE:
        assert report.methods[name].alarm_rate_maintenance == 0.0


def test_voting_ensemble_has_no_more_false_alarms_than_its_noisiest_member(report):
    members = [report.methods[m].false_positive_rate for m in CORE]
    assert report.methods[ENSEMBLE].false_positive_rate <= max(members)


def test_anomalies_start_after_the_training_window(default_run):
    engine, run = default_run
    assert all(a.detected_at > run.report.train_end for a in run.report.anomalies)
    assert run.report.train_steps == 500 and run.report.thresholds["robust_z"] == 4.0


def test_each_scenario_is_localised_to_plausible_sensors(generated, default_run):
    """Descriptive check only (no causal claim): the deviating sensors are those with a visible effect."""
    _, run = default_run
    lab = generated.labels
    ts = generated.measured_clean.index

    def flagged(scenario: str) -> set[str]:
        k = np.flatnonzero(((lab.scenario == scenario) & lab.is_abnormal).to_numpy())
        lo, hi = ts[k[0]], ts[k[-1]]
        return {a.variable for a in run.report.anomalies
                if a.method == "robust_z" and a.onset_at <= hi and a.end_at >= lo}

    assert "coolant_flow_lpm" in flagged("cooling_degradation")
    assert "hydraulic_pressure_bar" in flagged("hydraulic_pressure_loss")
    assert "motor_vibration_mm_s" in flagged("bearing_degradation")
    assert "motor_temp_c" in flagged("sensor_malfunction")


def test_related_features_come_from_the_phase2_pipeline(default_run):
    _, run = default_run
    cusum = [a for a in run.report.anomalies if a.method == "robust_z" and a.variable == "motor_temp_c"]
    assert cusum
    keys = set().union(*(a.related_features for a in cusum))
    assert "motor_temp_c__roll_mean_10" in keys and "health__thermal" in keys


@pytest.mark.skipif(not sklearn_available(), reason="scikit-learn not installed")
def test_isolation_forest_runs_and_is_reported(generated, pipeline):
    engine = AnomalyEngine(AnomalyConfig(methods=["iforest"])).fit(pipeline.clean)
    run = engine.run(pipeline.clean)
    rep = evaluate(run.row_alarms, generated.labels, run.train_end, 60.0)
    assert rep.methods["iforest"].episodes == 5
    assert run.report.thresholds["iforest"] > 0
