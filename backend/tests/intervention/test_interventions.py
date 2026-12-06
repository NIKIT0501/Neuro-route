"""Intervention definition, validation, safety constraints, operating ranges and cost."""

import pytest

from app.intervention.config import CostModel, SafetyConfig
from app.intervention.interventions import InterventionError, InterventionSpec, intervention_cost
from tests.intervention.conftest import fast_config


def issues(engine, specs, **kw):
    with pytest.raises(InterventionError) as exc:
        engine.resolve(specs, **kw)
    return {i["code"] for i in exc.value.issues}


def test_valid_intervention_is_fully_described(engine):
    (spec, res, imp), = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=38.0)])
    assert res.variable == "coolant_flow_lpm" and res.unit and res.role == "controllable"
    assert res.current_value < 30 and res.proposed_value == 38.0 and res.direction == "increase"
    assert res.allowed_range == (10.0, 70.0) and res.cost > 0 and "synthetic" in res.cost_label
    assert res.safety_constraints and res.expected_effects
    assert {"coolant_temp_c", "motor_temp_c"} <= {e.variable for e in res.expected_effects}
    assert imp.target == 38.0


def test_set_delta_and_scale_are_equivalent(engine):
    cur = engine.current["coolant_flow_lpm"]
    a = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", type="delta", value=20.0)])[0][1].proposed_value
    b = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", type="scale", value=(cur + 20) / cur)])[0][1].proposed_value
    c = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", type="set", value=cur + 20)])[0][1].proposed_value
    assert a == pytest.approx(c, abs=1e-3) and b == pytest.approx(c, abs=1e-3)


def test_operating_range_is_enforced(engine):
    assert "outside_operating_range" in issues(engine, [InterventionSpec(variable="coolant_flow_lpm", value=95.0)])
    assert "outside_operating_range" in issues(engine, [InterventionSpec(variable="load_setpoint_pct", value=5.0)])


def test_single_move_limit_is_enforced(engine):
    assert "change_too_large" in issues(engine, [InterventionSpec(variable="coolant_flow_lpm", type="delta", value=40.0)])


def test_unknown_exogenous_and_non_actuator_variables_are_rejected(engine):
    assert "unknown_variable" in issues(engine, [InterventionSpec(variable="warp_core_temp", value=1.0)])
    assert "unknown_variable" in issues(engine, [InterventionSpec(variable="fault_cooling", value=0.0)])  # latent fault nodes are not variables
    assert "not_intervenable" in issues(engine, [InterventionSpec(variable="ambient_temp_c", value=20.0)])
    assert "not_actuatable" in issues(engine, [InterventionSpec(variable="motor_temp_c", value=60.0)])


def test_hypothetical_non_actuator_is_labelled(engine):
    (_, res, _), = engine.resolve([InterventionSpec(variable="motor_temp_c", value=70.0)], allow_hypothetical=True)
    assert res.hypothetical and "never recommended" in res.note


def test_duplicate_targets_and_too_many_interventions(engine):
    two = [InterventionSpec(variable="coolant_flow_lpm", value=30.0), InterventionSpec(variable="coolant_flow_lpm", value=35.0)]
    assert "duplicate_variable" in issues(engine, two)
    many = [InterventionSpec(variable=v, type="delta", value=1.0) for v in ("coolant_flow_lpm", "load_setpoint_pct", "hydraulic_pressure_bar")]
    assert "too_many_interventions" in issues(engine, many, max_interventions=2)


def test_impossible_combination_is_prevented(engine):
    cur_l, cur_f = engine.current["load_setpoint_pct"], engine.current["coolant_flow_lpm"]
    combo = [InterventionSpec(variable="load_setpoint_pct", value=cur_l + 5), InterventionSpec(variable="coolant_flow_lpm", value=max(cur_f - 4, 10.0))]
    codes = issues(engine, combo)
    assert "incompatible_combination" in codes or "outside_operating_range" in codes


def test_all_problems_are_reported_together(engine):
    codes = issues(engine, [InterventionSpec(variable="coolant_flow_lpm", value=95.0), InterventionSpec(variable="warp", value=1.0)])
    assert {"outside_operating_range", "unknown_variable"} <= codes


def test_empty_list_is_rejected(engine):
    assert "empty" in issues(engine, [])


def test_cost_grows_with_the_size_of_the_move_and_is_labelled():
    s, c = SafetyConfig(), CostModel()
    small = intervention_cost("coolant_flow_lpm", 5.0, s, c)
    big = intervention_cost("coolant_flow_lpm", 25.0, s, c)
    assert big > small > c.fixed_cost and intervention_cost("coolant_flow_lpm", -25.0, s, c) == big
    assert "not real cost" in c.label


def test_cost_reflects_configurable_unit_costs():
    s = SafetyConfig()
    default = intervention_cost("hydraulic_pressure_bar", 20.0, s, CostModel())
    cheap = intervention_cost("hydraulic_pressure_bar", 20.0, s, CostModel(unit_cost={"hydraulic_pressure_bar": 0.5}))
    assert cheap < default
    per_span = {v: CostModel().unit(v) for v in ("load_setpoint_pct", "coolant_flow_lpm", "hydraulic_pressure_bar")}
    assert per_span["load_setpoint_pct"] < per_span["coolant_flow_lpm"] < per_span["hydraulic_pressure_bar"]


def test_safety_config_validation():
    with pytest.raises(ValueError):
        SafetyConfig(operating_ranges={"coolant_flow_lpm": (50.0, 10.0)})
    assert SafetyConfig().illustrative


def test_custom_operating_range_changes_what_is_allowed(env):
    cfg = fast_config()
    cfg.safety.operating_ranges["coolant_flow_lpm"] = (10.0, 30.0)
    eng = env.iv.engine(env.run_id, cfg, "incident_1")
    assert "outside_operating_range" in issues(eng, [InterventionSpec(variable="coolant_flow_lpm", value=38.0)])
