import numpy as np
import pandas as pd
import pytest

from app.anomaly.evaluation import evaluate, to_markdown


def labels(n=100, episodes=((40, 59, "bearing_degradation"),), maint=(80, 84), trans=()):
    scenario = np.array(["normal"] * n, dtype=object)
    abnormal = np.zeros(n, dtype=bool)
    for s, e, name in episodes:
        scenario[s:e + 1] = name
        abnormal[s:e + 1] = True
    scenario[maint[0]:maint[1] + 1] = "maintenance"
    for s, e in trans:
        scenario[s:e + 1] = "bearing_degradation"  # fault scenario but not abnormal = transition
    return pd.DataFrame({"scenario": scenario, "is_abnormal": abnormal})


def alarms(n, on):
    a = np.zeros(n, dtype=bool)
    for s, e in on:
        a[s:e + 1] = True
    return pd.Series(a)


def test_confusion_matrix_and_scores_are_exact():
    lab = labels()
    # train window = first 10 rows. Alarm rows 45-54 (10 of 20 abnormal) and 10 false alarms at 20-29.
    rep = evaluate({"m": alarms(100, [(45, 54), (20, 29)])}, lab, train_steps=10)
    m = rep.methods["m"]
    assert (m.tp, m.fn, m.fp) == (10, 10, 10)
    assert m.tn == rep.normal_rows - 10
    assert m.precision == pytest.approx(0.5) and m.recall == pytest.approx(0.5)
    assert m.f1 == pytest.approx(0.5) and m.false_positive_rate == pytest.approx(10 / rep.normal_rows)
    assert rep.abnormal_rows == 20 and rep.normal_rows == 100 - 10 - 20 - 5


def test_training_window_is_excluded_from_scoring():
    lab = labels()
    rep = evaluate({"m": alarms(100, [(0, 9)])}, lab, train_steps=10)
    assert rep.methods["m"].fp == 0 and rep.methods["m"].tp == 0


def test_latency_and_episode_detection():
    lab = labels(episodes=((40, 59, "bearing_degradation"), (65, 74, "cooling_degradation")))
    rep = evaluate({"m": alarms(100, [(43, 59)])}, lab, train_steps=10, step_seconds=60)
    m = rep.methods["m"]
    assert m.episodes == 2 and m.episodes_detected == 1 and m.episode_recall == 0.5
    assert m.mean_latency_steps == 3.0
    by_scenario = {s.scenario: s for s in m.per_scenario}
    assert by_scenario["bearing_degradation"].mean_latency_steps == 3.0
    assert by_scenario["bearing_degradation"].mean_latency_seconds == 180.0
    assert by_scenario["cooling_degradation"].episodes_detected == 0 and by_scenario["cooling_degradation"].recall == 0


def test_perfect_and_silent_detectors():
    lab = labels()
    perfect = evaluate({"m": lab["is_abnormal"].copy()}, lab, 10).methods["m"]
    assert (perfect.precision, perfect.recall, perfect.f1, perfect.false_positive_rate) == (1.0, 1.0, 1.0, 0.0)
    silent = evaluate({"m": alarms(100, [])}, lab, 10).methods["m"]
    assert silent.recall == 0.0 and silent.precision is None and silent.f1 is None and silent.false_alarm_episodes == 0


def test_maintenance_and_transitions_do_not_enter_the_confusion_matrix():
    lab = labels(trans=((20, 22),))
    rep = evaluate({"m": alarms(100, [(80, 84), (20, 22)])}, lab, 10)
    m = rep.methods["m"]
    assert m.fp == 0 and m.alarm_rate_maintenance == 1.0 and m.alarm_rate_transition == 1.0


def test_false_alarm_episodes_are_counted():
    lab = labels()
    m = evaluate({"m": alarms(100, [(15, 16), (25, 26), (70, 71)])}, lab, 10).methods["m"]
    assert m.false_alarm_episodes == 3


def test_validation_and_report_rendering():
    with pytest.raises(ValueError):
        evaluate({"m": alarms(50, [])}, labels(), 10)
    rep = evaluate({"m": alarms(100, [(45, 54)])}, labels(), 10, step_seconds=60)
    text = to_markdown(rep, "T")
    assert text.startswith("# T") and "| m |" in text and "synthetic" in text.lower()
    assert "bearing_degradation" in text


def test_real_dataset_metrics_are_consistent(generated, default_run):
    engine, run = default_run
    rep = evaluate(run.row_alarms, generated.labels, run.train_end, 60.0)
    for m in rep.methods.values():
        assert m.tp + m.fn == rep.abnormal_rows and m.fp + m.tn == rep.normal_rows
        assert 0 <= (m.recall or 0) <= 1 and 0 <= (m.false_positive_rate or 0) <= 1
        assert sum(s.abnormal_rows for s in m.per_scenario) == rep.abnormal_rows
