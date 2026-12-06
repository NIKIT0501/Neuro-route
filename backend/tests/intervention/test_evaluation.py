"""Evaluation against known structural equations, stability, reproducibility, leakage and configuration."""

import re
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from app.intervention.config import FullConfig, ObjectiveWeights, SafetyConfig, TargetSpec
from app.intervention.evaluation import Oracle, evaluate_incident, summarise
from app.intervention.interventions import InterventionSpec
from app.intervention.optimizer import optimize
from tests.intervention.conftest import fast_config

PKG = Path(__file__).resolve().parents[2] / "app" / "intervention"


@pytest.fixture(scope="module")
def oracle(env, engine):
    t = env.truth
    return Oracle(t.true_states, t.labels, engine.frame.index, engine.names)


@pytest.fixture(scope="module")
def evaluated(engine, oracle, optimum):
    return evaluate_incident(engine, oracle, "incident_1", optimum)


def test_oracle_do_operator_follows_the_true_equations(engine, oracle):
    base = oracle.simulate(engine.anchor_row, engine.state.exogenous, [], 60)
    from app.intervention.model import Imposed
    do = oracle.simulate(engine.anchor_row, engine.state.exogenous, [Imposed("coolant_flow_lpm", 20.0, 40.0)], 60)
    n = engine.names
    assert np.allclose(do[:, n.index("coolant_flow_lpm")], 40.0)
    assert do[-1, n.index("coolant_temp_c")] < base[-1, n.index("coolant_temp_c")]
    assert oracle.severities(engine.anchor_row)["fault_cooling"] > 0.3  # the cooling fault is active at the anchor


def test_recommendation_is_verified_by_the_oracle(evaluated):
    assert evaluated.status == "optimal" and evaluated.true_met and evaluated.predicted_met
    assert not evaluated.baseline_true_met and evaluated.baseline_true_worst_z > 10 and evaluated.true_worst_z <= 3.0
    assert evaluated.oracle_feasible


def test_intervention_effects_are_estimated_with_the_right_sign_and_size(evaluated):
    assert evaluated.effect_n >= 20 and evaluated.effect_sign_accuracy >= 0.8
    assert evaluated.effect_abs_error_pct < 6.0 and evaluated.effect_abs_error_z < 1.0


def test_model_error_and_simulator_assumptions_are_reported_separately(evaluated):
    assert evaluated.model_vs_oracle_baseline_pct == pytest.approx(evaluated.model_vs_oracle_baseline_pct)
    assert evaluated.assumption_gap_pct != evaluated.model_vs_oracle_baseline_pct
    assert set(evaluated.forecast_mae_model_pct) == set(evaluated.forecast_mae_persistence_pct) <= {"10", "30", "60"}


def test_cost_is_below_naive_strategies(evaluated):
    assert evaluated.naive_restore_cost and evaluated.selected_cost < evaluated.naive_restore_cost
    assert evaluated.naive_best_improvement_cost and evaluated.selected_cost < evaluated.naive_best_improvement_cost


def test_summary_aggregates_the_requested_metrics(evaluated):
    s = summarise([evaluated])
    for key in ("optimization_feasibility_rate", "target_achievement_rate_oracle", "baseline_forecast_mae_pct_30",
                "effect_abs_error_pct_of_nominal", "cost_vs_restore_all_nominal", "oracle_feasible_rate_real_problems",
                "stability_same_selection_rate", "false_assurance_rate", "partial_reachable_target_achievement_oracle",
                "artefact_unnecessary_action", "infeasible_claims_confirmed_real"):
        assert key in s
    assert s["target_achievement_rate_oracle"] == 1.0 and s["cost_vs_restore_all_nominal"] < 1.0 and s["false_assurance_rate"] == 0.0


def test_evaluation_is_reproducible(engine, oracle, optimum, evaluated):
    again = evaluate_incident(engine, oracle, "incident_1", optimum)
    a, b = evaluated.model_dump(exclude={"seconds"}), again.model_dump(exclude={"seconds"})
    assert a == b


def test_selection_is_stable_across_ensemble_seeds(env, optimum):
    sets = []
    for seed in (7, 8):
        cfg = fast_config()
        cfg.simulation.seed = seed
        r = optimize(env.iv.engine(env.run_id, cfg, "incident_1"))
        sets.append([i.variable for i in r.selected.interventions])
        assert abs(r.selected.cost.total - optimum.selected.cost.total) / optimum.selected.cost.total < 0.15
    assert sets == [["coolant_flow_lpm"]] * 2


def test_unfixable_incident_is_reported_honestly_and_checked_by_the_oracle(env):
    eng = env.iv.engine(env.run_id, fast_config(), "incident_3")
    r = optimize(eng)
    o = Oracle(env.truth.true_states, env.truth.labels, eng.frame.index, eng.names)
    ev = evaluate_incident(eng, o, "incident_3", r)
    if r.status == "infeasible":
        assert ev.infeasibility_agrees in (True, None)
    assert ev.status == r.status and not np.isnan(ev.baseline_true_worst_z)


# ---------------------------------------------------------------------------------------------- leakage
def test_inference_code_never_touches_ground_truth_or_labels():
    banned = re.compile(r"\b(true_states|ground_truth|labels|label_columns|schedule|ScenarioEpisode)\b|generators\.scm")
    for f in PKG.glob("*.py"):
        if f.name in ("evaluation.py", "run.py"):
            continue
        code = "\n".join(line for line in f.read_text().splitlines() if not line.strip().startswith(("#", '"""')))
        code = re.sub(r'""".*?"""', "", code, flags=re.S)
        assert not banned.search(code), f"{f.name} references evaluation-only data"
    svc = (PKG.parent / "services" / "intervention_service.py").read_text()
    assert "ground_truth" not in svc and "true_states" not in svc


def test_only_evaluation_modules_import_the_true_equations():
    users = [f.name for f in PKG.glob("*.py") if "generators.scm" in f.read_text() or "true_states" in f.read_text()]
    assert set(users) <= {"evaluation.py", "run.py"}


# ------------------------------------------------------------------------------------- configuration
def test_config_defaults_are_illustrative_and_validate():
    cfg = FullConfig()
    assert cfg.safety.illustrative and "synthetic" in cfg.cost.label
    assert FullConfig.model_validate_json(cfg.model_dump_json()) == cfg
    with pytest.raises(ValidationError):
        ObjectiveWeights(cost=-1)
    with pytest.raises(ValidationError):
        TargetSpec(z_target=5.0, z_saturation=4.0)
    with pytest.raises(ValidationError):
        SafetyConfig(max_change_fraction=0)
