"""Phase 9 evaluation framework: conditions are deterministic, injections are placed where promised, baselines behave."""

import numpy as np
import pandas as pd

from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import generate
from app.evaluation.baselines import correlation_ranking, threshold_alarms
from app.evaluation.conditions import CONDITIONS, KINDS, PLANT_INPUTS, prepare
from app.evaluation.report import _calib

N = 6000


def test_ambient_shift_default_is_off_and_shift_changes_only_the_second_half():
    a = generate(GeneratorConfig(seed=5, n_steps=3000))
    b = generate(GeneratorConfig(seed=5, n_steps=3000, ambient_shift_c=0.0))
    pd.testing.assert_frame_equal(a.metrics_raw, b.metrics_raw)
    c = generate(GeneratorConfig(seed=5, n_steps=3000, ambient_shift_c=6.0, ambient_shift_at=0.5))
    d = (c.true_states["ambient_temp_c"] - a.true_states["ambient_temp_c"]).to_numpy()
    assert np.allclose(d[:1500], 0.0) and np.allclose(d[1500:], 6.0)


def test_conditions_are_deterministic_and_do_not_touch_labels():
    for cond in CONDITIONS:
        p1, p2 = prepare(3, N, cond), prepare(3, N, cond)
        pd.testing.assert_frame_equal(p1.raw, p2.raw)
        assert [(i.variable, i.kind, i.start) for i in p1.injections] == [(i.variable, i.kind, i.start) for i in p2.injections]
        pd.testing.assert_frame_equal(p1.data.labels, prepare(3, N, "base").data.labels) if cond in ("base", "noise_high", "sensor_faults") else None


def test_noise_condition_changes_sensors_but_not_plant_inputs():
    base, noisy = prepare(3, N, "base"), prepare(3, N, "noise_high")
    for c in PLANT_INPUTS:
        pd.testing.assert_series_equal(base.raw[c], noisy.raw[c])
    assert not np.allclose(base.raw["motor_temp_c"].fillna(0), noisy.raw["motor_temp_c"].fillna(0))


def test_sensor_fault_injections_are_in_healthy_rows_on_real_sensors_and_apart():
    p = prepare(3, 10000, "sensor_faults")
    assert {i.kind for i in p.injections} <= set(KINDS) and len(p.injections) >= 8
    lab = p.data.labels
    ts = pd.DatetimeIndex(pd.to_datetime(lab["timestamp"]))
    healthy = (lab["scenario"].astype(str) == "normal").to_numpy() & ~lab["is_abnormal"].astype(bool).to_numpy()
    for i in p.injections:
        assert i.variable not in PLANT_INPUTS
        sel = np.asarray((ts >= i.start) & (ts <= i.end))
        assert healthy[sel].all()
    starts = sorted(i.start for i in p.injections)
    assert all((b - a) > pd.Timedelta(minutes=450) for a, b in zip(starts, starts[1:]))


def test_threshold_baseline_alarms_on_a_shift_and_correlation_ranking_is_a_permutation():
    rng = np.random.default_rng(0)
    f = pd.DataFrame({"a": rng.normal(size=500), "b": rng.normal(size=500)})
    f.loc[400:, "a"] += 10
    al = threshold_alarms(f, 300)
    assert al.iloc[400:].all() and al.iloc[:300].mean() < 0.05  # about 0.5% of healthy rows exceed 3 sd by chance
    f["c"] = f["a"] * 0.9 + rng.normal(size=500) * 0.1
    rk = correlation_ranking(f, np.ones(500, dtype=bool), ["a", "b", "c"])
    assert sorted(rk) == ["a", "b", "c"] and rk[-1] == "b"


def test_calibration_metrics():
    assert _calib([(1.0, 1.0), (0.0, 0.0)])[:2] == (0.0, 0.0)
    brier, ece, n = _calib([(0.9, 0.0), (0.9, 0.0)])
    assert n == 2 and abs(brier - 0.81) < 1e-9 and abs(ece - 0.9) < 1e-9
    assert _calib([]) == (None, None, 0)
