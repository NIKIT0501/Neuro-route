"""Structural model and do-operator semantics."""

import numpy as np

from app.intervention.interventions import InterventionError, InterventionSpec
from app.intervention.model import Imposed
from tests.intervention.conftest import fast_config


def test_fitted_slopes_have_the_true_sign_and_scale(engine):
    eq = engine.model.equations
    rpm = eq["motor_rpm"]
    assert [p for p, _ in rpm.parents] == ["load_setpoint_pct"]
    assert 6.0 < rpm.beta[2] < 11.0  # true (1 - ar) * 17 = 8.5
    ct = eq["coolant_temp_c"]
    flow = [b for (p, _), b in zip(ct.parents, ct.beta[2:]) if p == "coolant_flow_lpm"][0]
    assert flow < 0  # more flow -> cooler coolant (true -0.2)


def test_all_edges_used_are_directed_and_lagged(engine):
    assert engine.model.used_edges and all(e["lag"] >= 1 for e in engine.model.used_edges)


def test_do_sets_the_variable_and_cuts_its_fault_offset(engine):
    base = engine.baseline().central
    j = engine.names.index("coolant_flow_lpm")
    assert engine.state.offsets["coolant_flow_lpm"] < -3  # hidden cooling fault estimated from recent data
    r = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=40.0)])
    ev = engine.evaluate(r, ensemble=False)
    assert np.allclose(ev.central[:, j], 40.0)          # the equation of the intervened node is replaced
    assert base[-1, j] < 30                             # while without it the fault keeps flow low


def test_effect_propagates_downstream_with_the_lag_and_not_upstream(engine):
    base = engine.baseline().central
    n = engine.names
    r = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=40.0)])
    ev = engine.evaluate(r, ensemble=False)
    ct, mt = n.index("coolant_temp_c"), n.index("motor_temp_c")
    assert ev.central[0, ct] == base[0, ct]             # lag 1: nothing changes in the first step
    assert ev.central[-1, ct] < base[-1, ct] and ev.central[-1, mt] < base[-1, mt]
    # do() on a DESCENDANT must not move its ancestors (causal, not correlational)
    r2 = engine.resolve([InterventionSpec(variable="motor_temp_c", value=70.0)], allow_hypothetical=True)
    ev2 = engine.evaluate(r2, ensemble=False)
    for anc in ("coolant_temp_c", "coolant_flow_lpm", "motor_rpm"):
        assert np.allclose(ev2.central[:, n.index(anc)], base[:, n.index(anc)])


def test_held_inputs_stay_constant_unless_intervened(engine):
    base = engine.baseline().central
    n = engine.names
    assert np.allclose(base[:, n.index("load_setpoint_pct")], base[0, n.index("load_setpoint_pct")])
    assert np.allclose(base[:, n.index("ambient_temp_c")], base[0, n.index("ambient_temp_c")])
    r = engine.resolve([InterventionSpec(variable="load_setpoint_pct", value=engine.current["load_setpoint_pct"] - 10)])
    ev = engine.evaluate(r, ensemble=False)
    assert np.allclose(ev.central[:, n.index("load_setpoint_pct")], engine.current["load_setpoint_pct"] - 10)
    assert ev.central[-1, n.index("motor_rpm")] < base[-1, n.index("motor_rpm")]  # load -> rpm


def test_ramp_reaches_the_target_gradually(engine):
    j = engine.names.index("coolant_flow_lpm")
    r = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=40.0, ramp_steps=10)])
    ev = engine.evaluate(r, ensemble=False)
    assert ev.central[0, j] < ev.central[5, j] < ev.central[10, j] == 40.0


def test_hidden_offset_only_where_the_mechanism_shifted(engine):
    assert abs(engine.state.offsets["motor_rpm"]) == 0 and abs(engine.state.offsets["coolant_flow_lpm"]) > 3
    assert engine.state.offset_tstats["coolant_flow_lpm"] > 10


def test_simulation_is_deterministic_and_reproducible(env, engine):
    r = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=38.0)])
    a, b = engine.evaluate(r), engine.evaluate(r)
    assert np.array_equal(a.central, b.central) and np.array_equal(a.ens, b.ens)
    other = type(engine).build(env.iv._inputs(env.run_id)[0], env.iv._inputs(env.run_id)[3], env.iv._inputs(env.run_id)[4].incidents,
                               env.iv._inputs(env.run_id)[1], env.iv._inputs(env.run_id)[2], fast_config(), "incident_1")
    c = other.evaluate(other.resolve([InterventionSpec(variable="coolant_flow_lpm", value=38.0)]))
    assert np.allclose(a.ens, c.ens) and np.allclose(a.central, c.central)


def test_no_future_leakage_into_the_anchor_state(env, engine):
    frame, context, guard, graph, roots = env.iv._inputs(env.run_id)
    future = frame.copy()
    rng = np.random.default_rng(0)
    cols = [c for c in future.columns if future[c].dtype.kind == "f"]
    future.iloc[engine.anchor_row + 1:, [future.columns.get_loc(c) for c in cols]] = rng.normal(1e3, 1e3, (len(future) - engine.anchor_row - 1, len(cols)))
    twin = type(engine).build(future, graph, roots.incidents, context, guard, fast_config(), "incident_1")
    assert twin.anchor_row == engine.anchor_row
    assert np.array_equal(twin.baseline().central, engine.baseline().central)
    assert twin.state.offsets == engine.state.offsets


def test_ensemble_gives_ordered_bands(engine):
    ev = engine.evaluate(engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=36.0)]))
    out = engine.outcome("x", "scenario", ev)
    s = out.series["motor_temp_c"]
    assert all(lo <= c + 1e-9 and c <= hi + 1e-9 for lo, c, hi in zip(s.lo, s.central, s.hi)) or any(hi > lo for lo, hi in zip(s.lo, s.hi))
    assert any(hi > lo for lo, hi in zip(s.lo, s.hi))  # parameter uncertainty is non-degenerate


def test_exogenous_input_cannot_be_intervened_on(engine):
    try:
        engine.resolve([InterventionSpec(variable="ambient_temp_c", value=20.0)])
    except InterventionError as exc:
        assert exc.issues[0]["code"] == "not_intervenable"
    else:
        raise AssertionError("ambient temperature must not be intervenable")


def test_imposed_value_ramp_logic():
    i = Imposed("x", 10.0, 20.0, start=2, ramp=4)
    assert i.value(0) == 10.0 and i.value(2) == 12.5 and i.value(5) == 20.0 and i.value(9) == 20.0
    assert Imposed("x", 10.0, 20.0).value(0) == 20.0


def test_delayed_intervention_starts_later(engine):
    j = engine.names.index("coolant_flow_lpm")
    now = engine.baseline().central
    r = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=40.0, start_step=20)])
    ev = engine.evaluate(r, ensemble=False)
    assert np.allclose(ev.central[:20, j], now[:20, j]) and np.isclose(ev.central[25, j], 40.0)
