"""Phase 7: persistent hidden shifts of SLOW variables (AR ~ 0.98) need long windows to be detectable.

The Phase 5 estimator used one 20-row window; for a slow variable a persistent shift moves each one-step residual
by only (1 - a) * shift, so the test lacked power and the model forecast a spontaneous recovery.
"""

import numpy as np
import pandas as pd

from app.causal.graph import CausalEdge, CausalGraph, CausalNode
from app.intervention.config import SimulationConfig
from app.intervention.model import StructuralModel

A, SHIFT, SIGMA = 0.976, 7.5, 0.5
N, ANCHOR, ONSET = 5000, 4800, 4400


def _data(shift: float = SHIFT, seed: int = 3):
    rng = np.random.default_rng(seed)
    x = 40 + 3 * np.sin(np.arange(N) / 50) + rng.normal(0, 1, N)          # parent (coolant temp)
    y = np.zeros(N)
    y[0] = 70
    for t in range(1, N):
        drive = 20 + 0.5 * x[max(t - 2, 0)] + (shift if t >= ONSET else 0.0)
        y[t] = A * y[t - 1] + (1 - A) * drive + rng.normal(0, SIGMA)
    idx = pd.date_range("2026-01-01", periods=N, freq="min")
    return pd.DataFrame({"coolant_temp_c": x, "motor_temp_c": y}, index=idx)


def _graph():
    e = CausalEdge(id="e", source="coolant_temp_c", target="motor_temp_c", direction="directed", lag=2, contemporaneous=False, sign="+",
                   strength=0.5, partial_correlation=0.5, p_value=0.0, confidence=0.95, lag_confidence=0.9, status="supported", evidence=[])
    nodes = [CausalNode(id="coolant_temp_c", label="x"), CausalNode(id="motor_temp_c", label="y")]
    return CausalGraph(method="t", nodes=nodes, edges=[e], n_baseline_rows=ONSET, parameters={}, assumptions=[])


def _anchor(mode: str, shift: float = SHIFT):
    frame = _data(shift)
    cfg = SimulationConfig(offset_mode=mode, ensemble_size=10)
    mask = {"motor_temp_c": np.arange(N) < ONSET - 100, "coolant_temp_c": np.arange(N) < ONSET - 100}
    model = StructuralModel.fit(frame.iloc[:ANCHOR + 1], _graph(), {k: v[:ANCHOR + 1] for k, v in mask.items()}, [], cfg)
    return model, model.anchor(frame, ANCHOR, cfg), cfg


def test_fixed_window_misses_the_persistent_shift_of_a_slow_variable():
    _, st, _ = _anchor("fixed")
    assert st.offsets["motor_temp_c"] == 0.0


def test_adaptive_windows_detect_it_and_use_a_longer_window():
    model, st, _ = _anchor("adaptive")
    eq = model.equations["motor_temp_c"]
    true_offset = (1 - A) * SHIFT
    assert abs(st.offsets["motor_temp_c"] - true_offset) < 0.08
    assert st.offset_window_used["motor_temp_c"] > 20 and st.offset_se["motor_temp_c"] > 0
    assert st.offset_tstats["motor_temp_c"] >= 3.3


def test_forecast_no_longer_predicts_spontaneous_recovery():
    for mode, recovers in (("fixed", True), ("adaptive", False)):
        model, st, _ = _anchor(mode)
        j = model.names.index("motor_temp_c")
        end = model.simulate(st, [], 200, ensemble=False).values[0, -1, j]
        level_now = st.history[-1, j]
        assert (end < level_now - 3) == recovers, (mode, end, level_now)


def test_no_false_offset_on_healthy_data():
    for seed in (1, 2, 3, 4):
        frame = _data(shift=0.0, seed=seed)
        cfg = SimulationConfig(offset_mode="adaptive", ensemble_size=10)
        mask = {"motor_temp_c": np.ones(N, bool), "coolant_temp_c": np.ones(N, bool)}
        model = StructuralModel.fit(frame.iloc[:ANCHOR + 1], _graph(), {k: v[:ANCHOR + 1] for k, v in mask.items()}, [], cfg)
        assert model.anchor(frame, ANCHOR, cfg).offsets["motor_temp_c"] == 0.0, seed


def test_offset_uncertainty_widens_the_ensemble_but_not_the_point_forecast():
    model, st, _ = _anchor("adaptive")
    j = model.names.index("motor_temp_c")
    ens = model.simulate(st, [], 120, ensemble=True).values[:, -1, j]
    st0 = type(st)(**{**st.__dict__, "offset_se": {k: 0.0 for k in st.offset_se}})
    ens0 = model.simulate(st0, [], 120, ensemble=True).values[:, -1, j]
    assert ens.std() > ens0.std()
    point = model.simulate(st, [], 120, ensemble=False).values[0, -1, j]
    point0 = model.simulate(st0, [], 120, ensemble=False).values[0, -1, j]
    assert point == point0


def test_simulation_is_deterministic():
    model, st, _ = _anchor("adaptive")
    a = model.simulate(st, [], 60, ensemble=True).values
    b = model.simulate(st, [], 60, ensemble=True).values
    assert np.array_equal(a, b)
