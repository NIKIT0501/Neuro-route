"""Scoring mechanics of the confidence engine."""

import pandas as pd
import pytest

from app.reliability.confidence import ORDER, ReliabilityConfig, _component, _sig, assess_run, ramp
from app.reliability.sensors import SensorDiagnostics

CFG = ReliabilityConfig()


def test_ramp_is_linear_clipped_and_handles_reversed_anchors():
    assert ramp(0.5, 0, 1) == 0.5 and ramp(-3, 0, 1) == 0 and ramp(9, 0, 1) == 1
    assert ramp(1.0, 2.0, 1.0) == 1.0 and ramp(2.0, 2.0, 1.0) == 0.0 and ramp(1.5, 2.0, 1.0) == pytest.approx(0.5)
    assert ramp(None, 0, 1) == 0.0 and ramp(float("nan"), 0, 1) == 0.0


def test_one_weak_signal_drags_the_component_down():
    good = [_sig(f"s{i}", 1.0, 0, 1, "") for i in range(4)]
    assert _component("c", good, CFG, "").level == "high"
    weak = good[:3] + [_sig("w", 0.0, 0, 1, "")]
    assert _component("c", weak, CFG, "").level in ("low", "medium") and _component("c", weak, CFG, "").score < 0.5


def test_caps_limit_the_level_regardless_of_score():
    good = [_sig("s", 1.0, 0, 1, "")]
    c = _component("c", good, CFG, "", caps=[("low", "reason")])
    assert c.level == "low" and c.caps == ["reason"]


def test_no_signals_or_insufficient_flag_gives_insufficient_not_a_guess():
    assert _component("c", [], CFG, "").level == "insufficient"
    c = _component("c", [_sig("s", 1.0, 0, 1, "")], CFG, "", insufficient=True)
    assert c.level == "insufficient" and c.insufficient_evidence and c.score == 0.0


def test_levels_are_ordered():
    assert ORDER["insufficient"] < ORDER["low"] < ORDER["medium"] < ORDER["high"]


def test_run_without_incident_is_insufficient():
    empty = SensorDiagnostics(variables=[], flags=[], propagation=[], warnings=[], limitations=[])
    from app.causal.graph import CausalGraph
    from app.anomaly.results import AnomalyReport
    g = CausalGraph(method="t", nodes=[], edges=[], n_baseline_rows=1000, parameters={}, assumptions=[])
    rep = AnomalyReport(methods=["robust_z"], n_rows=10, n_variables=1, train_steps=5, train_start=pd.Timestamp("2026-01-01"),
                        train_end=pd.Timestamp("2026-01-01"), monitored_rows=5, skipped_missing_rows=0, out_of_context_rows=0,
                        thresholds={}, anomalies=[])
    r = assess_run(incident=None, graph=g, anomalies=rep, sensors=empty, frame=pd.DataFrame(), context=None, guard=None)
    assert r.overall == "insufficient" and r.incident_id is None
