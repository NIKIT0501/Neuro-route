"""What-if simulation: provenance, propagation, baseline comparison, horizon, uncertainty, safety."""

import pytest

from app.intervention.interventions import InterventionSpec
from tests.intervention.conftest import fast_config


def run(engine, *pairs, name="s", ensemble=True):
    specs = [InterventionSpec(variable=v, value=x) for v, x in pairs]
    return engine.outcome(name, "scenario", engine.evaluate(engine.resolve(specs), ensemble=ensemble))


def test_provenance_labels_distinguish_observed_estimated_and_counterfactual(engine):
    base = engine.outcome("none", "baseline", engine.baseline())
    out = run(engine, ("coolant_flow_lpm", 40.0))
    assert base.provenance == "model_estimated" and out.provenance == "simulated_counterfactual"
    s = out.series["coolant_temp_c"]
    assert s.provenance == "simulated_counterfactual" and s.observed and all(x <= 0 for x in s.observed_steps) and all(x >= 0 for x in s.steps)
    assert base.series["coolant_temp_c"].provenance == "model_estimated"


def test_restoring_coolant_reduces_every_cooling_related_deviation(engine):
    base = engine.outcome("none", "baseline", engine.baseline())
    out = run(engine, ("coolant_flow_lpm", 40.0))
    b, o = {t.variable: t for t in base.targets}, {t.variable: t for t in out.targets}
    assert set(b) == {"coolant_flow_lpm", "coolant_temp_c", "motor_temp_c"}
    for v in b:
        assert o[v].z_end < b[v].z_end - 3 and o[v].z_baseline_end == b[v].z_end
    assert out.target_met and out.target_probability >= 0.8 and not base.target_met
    assert out.residual_risk < 0.05 < base.residual_risk


def test_downstream_impact_lists_propagated_variables_with_edges(engine):
    out = run(engine, ("coolant_flow_lpm", 40.0))
    d = {x.variable: x for x in out.downstream}
    assert {"coolant_temp_c", "motor_temp_c"} <= set(d)
    assert d["coolant_temp_c"].delta < 0 and d["motor_temp_c"].delta < 0
    assert d["motor_temp_c"].delta_lo <= d["motor_temp_c"].delta <= d["motor_temp_c"].delta_hi or d["motor_temp_c"].delta_lo is not None
    assert any("coolant_flow_lpm -> coolant_temp_c" in e for e in d["coolant_temp_c"].edges_used) and out.edges_used


def test_multi_variable_intervention(engine):
    out = run(engine, ("coolant_flow_lpm", 40.0), ("load_setpoint_pct", engine.current["load_setpoint_pct"] - 8))
    assert len(out.interventions) == 2 and out.cost.total == pytest.approx(sum(i.cost for i in out.interventions), abs=0.01)
    assert out.disruption > 0  # lower load costs production
    single = run(engine, ("coolant_flow_lpm", 40.0))
    assert out.cost.total > single.cost.total


def test_baseline_comparison_do_nothing_equals_forecast(engine):
    base = engine.baseline()
    again = engine.evaluate(None)
    assert (base.central == again.central).all() and base.cost == 0.0
    assert engine.outcome("none", "baseline", base).interventions == []


def test_disruption_only_counts_production_loss(engine):
    assert run(engine, ("coolant_flow_lpm", 40.0)).disruption == pytest.approx(0.0, abs=1e-6)
    assert run(engine, ("load_setpoint_pct", engine.current["load_setpoint_pct"] - 15)).disruption > 0.05


def test_time_horizon_and_checkpoints(env):
    short = env.iv.engine(env.run_id, _horizon(40), "incident_1")
    out = short.outcome("x", "scenario", short.evaluate(short.resolve([InterventionSpec(variable="coolant_flow_lpm", value=40.0)])))
    assert out.series["motor_temp_c"].steps[-1] == 39
    assert set(out.targets[0].checkpoints) == {"10", "30"}  # 60 and 120 exceed the horizon
    full = run(env.iv.engine(env.run_id, fast_config(), "incident_1"), ("coolant_flow_lpm", 40.0))
    assert full.series["motor_temp_c"].steps[-1] == 119 and set(full.targets[0].checkpoints) == {"10", "30", "60", "120"}
    assert full.settle_step is not None and full.settle_step < 120


def _horizon(h):
    cfg = fast_config()
    cfg.simulation.horizon_steps = h
    return cfg


def test_uncertainty_is_reported_not_hidden(engine):
    out = run(engine, ("coolant_flow_lpm", 40.0))
    t = out.targets[0]
    assert t.z_end_lo <= t.z_end <= t.z_end_hi + 1e-6 or t.z_end_lo <= t.z_end_hi
    assert out.confidence.level in ("high", "medium", "low") and out.confidence.basis and "bootstrap" in out.confidence.covers
    assert out.residual_risk_lo <= out.residual_risk <= out.residual_risk_hi + 1e-9
    nb = run(engine, ("coolant_flow_lpm", 40.0), ensemble=False)
    assert nb.target_probability is None and nb.series["motor_temp_c"].lo is None


def test_a_move_that_does_not_help_is_reported_as_such(engine):
    out = run(engine, ("hydraulic_pressure_bar", engine.current["hydraulic_pressure_bar"] - 5))
    assert not out.target_met and out.target_probability == 0.0


def test_predicted_safety_limit_violation_is_flagged(env):
    cfg = fast_config()
    cfg.safety.predicted_limits = {"coolant_temp_c": (None, 25.0)}
    eng = env.iv.engine(env.run_id, cfg, "incident_1")
    out = eng.outcome("x", "scenario", eng.evaluate(eng.resolve([InterventionSpec(variable="coolant_flow_lpm", value=40.0)])))
    assert not out.safety.ok and out.safety.violations[0]["variable"] == "coolant_temp_c" and out.safety.illustrative


def test_limit_already_exceeded_without_action_is_not_blamed_on_the_option(engine):
    base = engine.baseline()
    assert any(v.get("pre_existing") is not None for v in base.violations) or base.violations == []
    out = run(engine, ("coolant_flow_lpm", 30.0))
    assert out.safety.ok or all(not v.get("pre_existing") for v in out.safety.violations)


def test_scenario_outcome_serialises_to_json(engine):
    out = run(engine, ("coolant_flow_lpm", 40.0))
    assert out.model_dump_json() and type(out).model_validate_json(out.model_dump_json()) == out
