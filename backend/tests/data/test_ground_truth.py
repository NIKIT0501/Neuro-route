"""The ground-truth graph must describe the data that was actually generated."""

import numpy as np
import pytest

from app.data.generators.ground_truth import build_edges
from app.data.generators.scm import EQUATIONS, EXOGENOUS
from app.data.variables import FAULT_NODES, METRIC_COLUMNS


def test_nodes_and_edges_reference_known_variables(generated):
    names = {n["name"] for n in generated.ground_truth["nodes"]}
    assert set(METRIC_COLUMNS) | set(FAULT_NODES) == names
    for e in generated.ground_truth["edges"]:
        assert e["source"] in names and e["target"] in names
        assert e["type"] in {"physical", "measurement", "interaction"}


def test_physical_edges_point_forward_in_time_and_graph_is_acyclic():
    edges = build_edges()
    physical = [e for e in edges if e["type"] == "physical" and e["source"] not in FAULT_NODES]
    assert all(e["lag"] >= 1 for e in physical)
    assert not any(e["target"] in EXOGENOUS for e in edges)
    # acyclic over variable names (ignoring lags): topological sort must succeed
    nodes = {e["source"] for e in edges} | {e["target"] for e in edges}
    incoming = {n: {e["source"] for e in edges if e["target"] == n} for n in nodes}
    order: list[str] = []
    while incoming:
        free = [n for n, deps in incoming.items() if not deps]
        assert free, "cycle detected"
        for n in free:
            order.append(n)
            del incoming[n]
        for deps in incoming.values():
            deps.difference_update(free)
    assert len(order) == len(nodes)


def test_edge_table_matches_equations():
    n_parents = sum(len(eq.parents) for eq in EQUATIONS)
    n_fault = sum(len(eq.fault_effects) for eq in EQUATIONS)
    assert len(build_edges()) == n_parents + n_fault + 1  # + cooling->bearing interaction


def _normal_rows(g, margin=15):
    """Indices where dynamics are unclipped: normal operation, away from shutdowns."""
    ok = ((g.labels["scenario"] == "normal") & ~g.labels["is_abnormal"]).to_numpy()
    maint = (g.labels["scenario"] == "maintenance").to_numpy()
    near = np.convolve(maint.astype(float), np.ones(2 * margin + 1), mode="same") > 0
    idx = np.flatnonzero(ok & ~near)
    return idx[idx >= 3]


@pytest.mark.parametrize("target", [eq.target for eq in EQUATIONS])
def test_structural_coefficients_are_recovered_from_true_states(generated, target):
    """OLS on noise-free states must recover (1-ar)*coef for the true parents."""
    eq = next(e for e in EQUATIONS if e.target == target)
    states = generated.true_states
    rows = _normal_rows(generated)
    columns = [states[target].to_numpy()[rows - 1]]
    expected = [eq.ar]
    for p in eq.parents:
        columns.append(states[p.name].to_numpy()[rows - p.lag])
        expected.append((1 - eq.ar) * p.coef)
    X = np.column_stack([np.ones(len(rows))] + columns)
    y = states[target].to_numpy()[rows]
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    estimated = beta[1:]
    for est, exp in zip(estimated, expected):
        assert est == pytest.approx(exp, rel=0.15, abs=0.02), (target, estimated, expected)


@pytest.mark.parametrize("target", [eq.target for eq in EQUATIONS])
def test_non_parents_have_no_direct_effect(generated, target):
    """Given the true parents and own lag, other variables add (almost) nothing."""
    eq = next(e for e in EQUATIONS if e.target == target)
    states = generated.true_states
    rows = _normal_rows(generated)
    names = [p.name for p in eq.parents]
    y = states[target].to_numpy()[rows]
    base_cols = [states[target].to_numpy()[rows - 1]] + [
        states[p.name].to_numpy()[rows - p.lag] for p in eq.parents]
    base = np.column_stack([np.ones(len(rows))] + base_cols)
    resid_base = y - base @ np.linalg.lstsq(base, y, rcond=None)[0]
    for other in METRIC_COLUMNS:
        if other == target or other in names:
            continue
        x = states[other].to_numpy()[rows - 1]
        full = np.column_stack([base, x])
        resid_full = y - full @ np.linalg.lstsq(full, y, rcond=None)[0]
        gain = 1 - resid_full.var() / resid_base.var()
        assert gain < 0.02, f"{other} wrongly explains {target} (variance gain {gain:.3f})"


def test_fault_effects_match_declared_coefficients(generated):
    """At full severity the steady-state shift equals the declared coefficient."""
    lab = generated.labels
    states = generated.true_states
    hold = (lab["fault_cooling_severity"].round(3) == 0.8) & (lab["scenario"] == "cooling_degradation")
    shift = states.loc[hold.to_numpy(), "coolant_flow_lpm"].mean() - 40.0
    assert shift == pytest.approx(-30.0 * 0.8, abs=1.5)
    hold = (lab["fault_pressure_severity"].round(3) == 0.8) & (lab["scenario"] == "hydraulic_pressure_loss")
    pressure = states.loc[hold.to_numpy(), "hydraulic_pressure_bar"].mean()
    healthy = generated.true_states["hydraulic_pressure_bar"].iloc[_normal_rows(generated)].mean()
    assert healthy - pressure > 60 * 0.8 * 0.6  # allow for load differences between periods


def test_episode_ground_truth_describes_root_causes(generated):
    episodes = {e["name"]: e for e in generated.ground_truth["episodes"]}
    cooling = episodes["cooling_degradation"]["faults"][0]
    assert cooling["root_cause_node"] == "fault_cooling"
    assert {"coolant_flow_lpm", "coolant_temp_c", "motor_temp_c"} <= set(cooling["affected_variables"])
    pressure = episodes["hydraulic_pressure_loss"]["faults"][0]
    assert {"conveyor_speed_mps", "production_output_upm"} <= set(pressure["affected_variables"])
    sensor = episodes["sensor_malfunction"]["faults"][0]
    assert sensor["affected_variables"] == ["motor_temp_c"]
    assert sensor["physically_affected_variables"] == []  # misleading, not causal
    assert {f["fault"] for f in episodes["multi_fault"]["faults"]} == {
        "fault_cooling", "fault_bearing", "fault_pressure"}
    assert episodes["preventive_maintenance"]["faults"] == []
