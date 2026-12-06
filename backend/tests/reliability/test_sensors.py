"""Sensor diagnostics on controlled synthetic frames (z-like columns so the expected outcome is known)."""

import numpy as np
import pandas as pd

from app.causal.graph import CausalEdge, CausalGraph
from app.reliability.sensors import SensorConfig, diagnose


class StubContext:
    """Residual z of a column is the column itself: lets the test place shifts exactly."""
    columns_ = ["coolant_temp_c", "motor_temp_c", "motor_vibration_mm_s", "motor_rpm"]
    context_cols = ["load_setpoint_pct", "ambient_temp_c"]

    def residual_z(self, frame):
        return frame * 0.0, frame[self.columns_]


def _edge(src, tgt, lag=2, conf=0.9, sign="+"):
    return CausalEdge(id=f"{src}->{tgt}", source=src, target=tgt, direction="directed", lag=lag, contemporaneous=False, sign=sign,
                      strength=0.5, partial_correlation=0.5, p_value=0.0, confidence=conf, lag_confidence=0.9, status="supported",
                      evidence=[])


def _graph(edges):
    return CausalGraph(method="t", nodes=[], edges=edges, n_baseline_rows=2000, parameters={}, assumptions=[])


def _frame(n=1500, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2026-01-01", periods=n, freq="min")
    f = pd.DataFrame({c: rng.normal(size=n) for c in ["coolant_temp_c", "motor_temp_c", "motor_vibration_mm_s", "motor_rpm"]}, index=idx)
    f["load_setpoint_pct"] = np.where(np.arange(n) % 300 < 150, 60.0, 80.0)  # piecewise constant by nature
    f["ambient_temp_c"] = 25 + rng.normal(size=n)
    return f


def test_frozen_sensor_is_flagged_but_piecewise_constant_input_is_not():
    f = _frame()
    f.loc[f.index[800:830], "motor_rpm"] = 5.0
    d = diagnose(f, None, None)
    frozen = [x for x in d.flags if x.kind == "frozen_or_filled"]
    assert [x.variable for x in frozen] == ["motor_rpm"]
    assert frozen[0].n_steps >= 30
    assert next(v for v in d.variables if v.variable == "motor_rpm").reliability < 1.0
    assert next(v for v in d.variables if v.variable == "load_setpoint_pct").reliability == 1.0


def test_isolated_spike_is_flagged():
    f = _frame()
    f.loc[f.index[700], "motor_vibration_mm_s"] += 50.0
    spikes = [x for x in diagnose(f, None, None).flags if x.kind == "spike"]
    assert len(spikes) == 1 and spikes[0].variable == "motor_vibration_mm_s" and spikes[0].magnitude > 10


def test_missing_values_reported_by_ingestion_are_flagged():
    d = diagnose(_frame(), None, None, raw_missing={"motor_temp_c": 200})
    assert any(x.kind == "missing" and x.variable == "motor_temp_c" for x in d.flags)


def test_frozen_run_explains_forward_fill_when_missing_values_exist():
    f = _frame()
    f.loc[f.index[500:520], "coolant_temp_c"] = 1.0
    d = diagnose(f, None, None, raw_missing={"coolant_temp_c": 20})
    assert "forward-filled" in next(x for x in d.flags if x.kind == "frozen_or_filled").evidence


def _shifted(child_follows: bool):
    f = _frame()
    f.loc[f.index[600:760], "coolant_temp_c"] += 6.0
    if child_follows:
        f.loc[f.index[602:762], "motor_temp_c"] += 6.0
    return f


def test_shift_with_responding_child_is_corroborated_physical():
    d = diagnose(_shifted(True), StubContext(), _graph([_edge("coolant_temp_c", "motor_temp_c")]))
    p = next(x for x in d.propagation if x.variable == "coolant_temp_c")
    assert p.verdict == "corroborated_physical" and p.children[0].responded


def test_shift_without_child_response_is_inconsistent_with_physical():
    d = diagnose(_shifted(False), StubContext(), _graph([_edge("coolant_temp_c", "motor_temp_c")]))
    p = next(x for x in d.propagation if x.variable == "coolant_temp_c")
    assert p.verdict == "inconsistent_with_physical"
    assert any("coolant_temp_c" in w for w in d.warnings)


def test_leaf_shift_is_reported_as_ambiguous_not_decided():
    f = _frame()
    f.loc[f.index[600:760], "motor_temp_c"] += 6.0
    d = diagnose(f, StubContext(), _graph([_edge("coolant_temp_c", "motor_temp_c")]))
    p = next(x for x in d.propagation if x.variable == "motor_temp_c")
    assert p.verdict == "ambiguous_leaf" and "independent measurement" in p.explanation


def test_unstable_edges_are_not_used_as_propagation_evidence():
    d = diagnose(_shifted(False), StubContext(), _graph([_edge("coolant_temp_c", "motor_temp_c", conf=0.2)]))
    assert next(x for x in d.propagation if x.variable == "coolant_temp_c").verdict == "ambiguous_leaf"


def test_negative_edge_expects_opposite_direction():
    f = _frame()
    f.loc[f.index[600:760], "coolant_temp_c"] += 6.0
    f.loc[f.index[602:762], "motor_temp_c"] -= 6.0
    d = diagnose(f, StubContext(), _graph([_edge("coolant_temp_c", "motor_temp_c", sign="-")]))
    assert next(x for x in d.propagation if x.variable == "coolant_temp_c").verdict == "corroborated_physical"


def test_fast_onset_is_level_shift_and_gradual_is_drift():
    f = _frame()
    f.loc[f.index[600:760], "coolant_temp_c"] += 6.0
    g = _frame(seed=1)
    g.loc[g.index[600:760], "coolant_temp_c"] += np.linspace(0, 8, 160)
    cfg = SensorConfig(min_episode_steps=40)
    assert any(x.kind == "level_shift" for x in diagnose(f, StubContext(), _graph([]), cfg).flags)
    assert any(x.kind == "drift" for x in diagnose(g, StubContext(), _graph([]), cfg).flags)


def test_clean_data_has_no_flags():
    d = diagnose(_frame(), StubContext(), _graph([]))
    assert d.flags == [] and d.warnings == []
    assert d.limitations


def test_long_unfilled_gap_is_flagged_with_its_window_and_short_gap_is_not():
    f = _frame()
    f.loc[f.index[900:915], "motor_rpm"] = np.nan   # 15 steps
    f.loc[f.index[1100:1104], "motor_temp_c"] = np.nan  # 4 steps
    gaps = [x for x in diagnose(f, None, None).flags if x.kind == "missing" and x.n_steps < 100]
    assert [(g.variable, g.n_steps) for g in gaps] == [("motor_rpm", 15)]
    assert gaps[0].start == f.index[900].isoformat()


def test_spikes_already_corrected_by_ingestion_are_reported_not_hidden():
    d = diagnose(_frame(), None, None, spikes_corrected={"motor_temp_c": 3})
    assert next(v for v in d.variables if v.variable == "motor_temp_c").spikes_corrected == 3
    assert any("ingestion replaced 3 spike" in w for w in d.warnings)
