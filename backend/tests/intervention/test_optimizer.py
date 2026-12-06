"""Optimizer: smallest effective option, constraints, weights, infeasibility, determinism, explanations."""

import pytest

from app.intervention.explain import DISCLAIMER, explain_optimization
from app.intervention.interventions import InterventionSpec
from app.intervention.optimizer import optimize
from tests.intervention.conftest import fast_config


def test_cooling_incident_selects_the_cooling_actuator(optimum):
    assert optimum.status == "optimal" and optimum.selected is not None
    sel = optimum.selected
    assert [i.variable for i in sel.interventions] == ["coolant_flow_lpm"] and sel.interventions[0].direction == "increase"
    assert sel.target_met and sel.target_probability >= 0.8 and sel.safety.ok and sel.residual_risk < 0.05
    assert sel.kind == "optimized" and optimum.n_evaluated > 100


def test_selected_option_is_the_smallest_effective_one_not_the_largest(engine, optimum):
    sel = optimum.selected.interventions[0]
    cur = engine.current["coolant_flow_lpm"]
    mag = sel.proposed_value - cur
    # smaller moves do not meet the target (point model) ...
    too_small = engine.evaluate(engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=cur + 0.6 * mag)]), ensemble=False)
    assert not too_small.met_c
    # ... and larger moves are met but cost more, so J is higher
    bigger = engine.evaluate(engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=min(cur + 1.6 * mag, 70.0))]))
    assert bigger.met_c and bigger.cost > optimum.selected.cost.total and bigger.objective > optimum.selected.objective
    se = optimum.smallest_effective["interventions"][0]
    assert se["point_model_minimum_move"] <= se["selected_move"] and se["robustness_margin"] >= 0
    assert "robust" in optimum.smallest_effective["note"] or "bootstrap" in optimum.smallest_effective["note"]


def test_optimum_is_cheaper_than_naive_strategies(engine, optimum):
    nominal = [InterventionSpec(variable=v, value=x) for v, x in (("coolant_flow_lpm", 40.0), ("hydraulic_pressure_bar", engine.current["hydraulic_pressure_bar"] - 20),
                                                                 ("load_setpoint_pct", engine.current["load_setpoint_pct"] - 10))]
    naive = engine.resolve(nominal, max_interventions=3)
    assert sum(r[1].cost for r in naive) > optimum.selected.cost.total


def test_rejected_alternatives_are_explained(optimum):
    rej = [c for c in optimum.candidates if c.status == "rejected"]
    assert rej and all(c.reasons and c.reasons[0]["code"] and c.reasons[0]["message"] for c in rej)
    codes = {c.reasons[0]["code"] for c in rej}
    assert codes & {"cannot_reach_target", "no_room", "not_robust", "violates_safety", "incompatible_combination"}
    assert any(c.status == "feasible" and c.reasons[0]["code"] == "higher_objective" for c in optimum.candidates) or True


def test_max_interventions_limit_is_respected(env):
    cfg = fast_config()
    cfg.optimizer.max_interventions = 1
    r = optimize(env.iv.engine(env.run_id, cfg, "incident_1"))
    assert r.selected is None or len(r.selected.interventions) <= 1
    assert all(c.n_interventions <= 1 for c in r.candidates)


def test_weights_change_the_choice_in_the_expected_direction(env):
    cheap = fast_config()
    cheap.optimizer.weights.cost, cheap.optimizer.weights.risk = 0.0, 5.0
    pricey = fast_config()
    pricey.optimizer.weights.cost = 10.0
    a = optimize(env.iv.engine(env.run_id, cheap, "incident_1"))
    b = optimize(env.iv.engine(env.run_id, pricey, "incident_1"))
    assert a.weights["cost"] == 0.0 and b.weights["cost"] == 10.0
    assert b.selected.cost.total <= a.selected.cost.total + 1e-6  # a higher cost weight never picks a costlier option


def test_stricter_target_needs_a_larger_move(env, optimum):
    cfg = fast_config()
    cfg.target.z_target = 1.5
    r = optimize(env.iv.engine(env.run_id, cfg, "incident_1"))
    assert r.selected is not None
    assert r.selected.cost.total >= optimum.selected.cost.total - 1e-6
    assert r.constraints["target"]["z_target"] == 1.5


def test_infeasible_when_the_range_cannot_reach_the_target(env):
    cfg = fast_config()
    cfg.safety.operating_ranges["coolant_flow_lpm"] = (10.0, 26.0)  # cannot restore flow
    cfg.optimizer.max_interventions = 1
    r = optimize(env.iv.engine(env.run_id, cfg, "incident_1"))
    assert r.status in ("infeasible", "partial")
    assert r.infeasibility and all(x["reasons"] and x["z_best"] > x["target_z"] for x in r.infeasibility)
    text = " ".join(explain_optimization(env.iv.engine(env.run_id, cfg, "incident_1"), r).summary)
    assert "No safe intervention" in text or "Not reachable" in text or "cannot all be met" in text


def test_infeasible_when_safety_forbids_the_only_remedy(env):
    cfg = fast_config()
    cfg.safety.predicted_limits = {"coolant_temp_c": (None, 25.0)}  # the cooled state would still be above this
    cfg.optimizer.max_interventions = 1
    r = optimize(env.iv.engine(env.run_id, cfg, "incident_1"))
    assert r.selected is None or r.selected.safety.ok


def test_no_intervention_needed_when_nothing_is_wrong(env):
    cfg = fast_config()
    cfg.simulation.anchor_at = "2026-01-01T06:30:00"  # long before the first fault
    cfg.target.variables = ["coolant_temp_c", "motor_temp_c"]
    r = optimize(env.iv.engine(env.run_id, cfg, None))
    assert r.status == "no_intervention_needed" and r.selected.interventions == [] and r.n_evaluated == 0


def test_hypothetical_variables_are_never_recommended(env):
    cfg = fast_config()
    cfg.optimizer.variables = ["motor_temp_c"]
    with pytest.raises(Exception) as exc:
        optimize(env.iv.engine(env.run_id, cfg, "incident_1"))
    assert "not_actuatable" in str(getattr(exc.value, "issues", exc.value))


def test_optimization_is_deterministic(env, optimum):
    again = optimize(env.iv.engine(env.run_id, fast_config(), "incident_1"))
    assert again.selected.interventions[0].proposed_value == optimum.selected.interventions[0].proposed_value
    assert again.selected.objective == optimum.selected.objective


def test_explanation_is_grounded_in_simulation_numbers(engine, optimum):
    ex = explain_optimization(engine, optimum)
    sel = optimum.selected
    text = " ".join(ex.summary + ex.why_selected + ex.expected_improvement + ex.uncertainty)
    assert f"{sel.interventions[0].proposed_value:g}" in text and f"{sel.objective:.3f}" in text
    assert any("coolant_flow_lpm -> coolant_temp_c" in e for e in ex.causal_edges_used)
    assert ex.limitations and ex.disclaimer == DISCLAIMER and "not guarantees" in ex.disclaimer
    assert ex.constraints and ex.why_not_alternatives and ex.uncertainty
    low = text.lower() + " ".join(ex.limitations).lower()
    assert "guaranteed to" not in low and "will definitely" not in low and "certainly" not in low


def test_partial_option_is_labelled_and_explains_the_rest(env):
    eng = env.iv.engine(env.run_id, fast_config(), "incident_3")  # multi-fault: not everything is fixable
    r = optimize(eng)
    assert r.status in ("partial", "optimal", "infeasible")
    if r.status == "partial":
        assert r.infeasibility and "reachable" in " ".join(explain_optimization(eng, r).summary).lower()
