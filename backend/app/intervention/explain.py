"""Human-readable explanations, templated and filled ONLY from simulation outputs (no free-form claims)."""

from pydantic import BaseModel

from app.intervention.engine import InterventionEngine
from app.intervention.optimizer import OptimizationResult
from app.intervention.results import ScenarioOutcome

LIMITATIONS = [
    "The structural model is linear and lagged, estimated from observational data; it is only trustworthy near operating conditions seen in the data.",
    "Hidden fault effects are estimated from the last observations and assumed to persist unchanged over the horizon (they can grow or heal).",
    "Simulation is noise-free and holds plant inputs (load, ambient) at their current level unless intervened on.",
    "Confidence bands cover parameter uncertainty (bootstrap) only - not wrong structure, hidden confounders or unmodelled dynamics.",
    "A move on an actuator whose own mechanism is faulty is read as restoring that variable (repair / bypass); whether that is physically possible is outside the model.",
    "Anomaly scores are Phase 3 deviation scores measured against what is normal for the operating conditions at the anchor; they are not failure probabilities.",
    "Costs, operating ranges, safety limits and incompatibility rules are illustrative, configurable placeholders - not plant data.",
]
DISCLAIMER = "These are model-based estimates, not guarantees. Validate with the plant's engineers before acting."


class Explanation(BaseModel):
    summary: list[str]
    why_selected: list[str] = []
    why_not_alternatives: list[str] = []
    causal_edges_used: list[str] = []
    expected_improvement: list[str] = []
    constraints: list[str] = []
    uncertainty: list[str] = []
    limitations: list[str] = LIMITATIONS
    disclaimer: str = DISCLAIMER


def _iv(o: ScenarioOutcome) -> str:
    if not o.interventions:
        return "no intervention"
    return ", ".join(f"{i.variable} {i.current_value:g} -> {i.proposed_value:g}{(' ' + i.unit) if i.unit else ''}" for i in o.interventions)


def _improvement(o: ScenarioOutcome) -> list[str]:
    out = []
    for t in o.targets:
        band = f" (band {t.z_end_lo:.1f} to {t.z_end_hi:.1f})" if t.z_end_lo is not None else ""
        out.append(f"{t.variable}: excess deviation {t.z_baseline_end:.1f} without action -> {t.z_end:.1f}{band}; severity {t.severity_now} -> {t.severity_end}.")
    return out


def _uncertainty(o: ScenarioOutcome) -> list[str]:
    lines = [f"Confidence: {o.confidence.level} (score {o.confidence.score:.2f}). " + "; ".join(o.confidence.basis) + "."]
    if o.target_probability is not None:
        lines.append(f"The target is met in {o.target_probability:.0%} of {o.confidence.covers.split(' ')[0]} bootstrap models.")
    lines += list(o.warnings)
    if o.extrapolation_flag:
        lines.append("Some simulated states lie outside the range the model was trained on: treat the numbers as extrapolation.")
    return lines


def _constraints(engine: InterventionEngine, o: ScenarioOutcome) -> list[str]:
    s = engine.cfg.safety
    lines = [f"{i.variable}: allowed range {i.allowed_range[0]:g}-{i.allowed_range[1]:g}, single move <= {s.max_change_fraction:.0%} of the range." for i in o.interventions]
    lines.append(f"At most {s.max_interventions} simultaneous interventions; predicted-state limits: " +
                 ", ".join(f"{k} {'<=' + str(v[1]) if v[1] is not None else ''}{'>=' + str(v[0]) if v[0] is not None else ''}" for k, v in s.predicted_limits.items()) + " (illustrative).")
    for v in o.safety.violations:
        lines.append(("Note: " if v.get("pre_existing") else "VIOLATION: ") + v["message"])
    return lines


def _compensation(engine: InterventionEngine, o: ScenarioOutcome) -> list[str]:
    touched = {i.variable for i in o.interventions}
    out = []
    for t in o.targets:
        off = engine.state.offsets.get(t.variable, 0.0)
        if off and t.variable not in touched and t.met:
            out.append(f"{t.variable} carries an estimated persistent shift of {off:+.3g}; the option compensates for it rather than removing it, so the underlying fault would remain.")
    return out


def explain_scenario(engine: InterventionEngine, o: ScenarioOutcome, base: ScenarioOutcome) -> Explanation:
    worst_b = max((t.z_baseline_end for t in o.targets), default=0.0)
    worst_o = max((t.z_end for t in o.targets), default=0.0)
    s = [f"Simulated do({_iv(o)}): worst target deviation {worst_b:.1f} (no action) -> {worst_o:.1f}; "
         f"{'targets met' if o.target_met else 'targets NOT all met'}" + (f" in {o.target_probability:.0%} of models." if o.target_probability is not None else "."),
         f"Cost {o.cost.total:g} {o.cost.label}; production disruption {o.disruption:.1%}; residual risk {o.residual_risk:.2f} (0 = targets met)."]
    if o.settle_step is not None:
        s.append(f"Targets settle after about {o.settle_step} steps ({o.settle_step * engine.state.step_seconds / 60:.0f} min).")
    down = [f"{d.variable}: {d.baseline_end:.4g} -> {d.end:.4g} ({d.delta:+.3g})" for d in o.downstream[:5]]
    return Explanation(summary=s + (["Downstream changes: " + "; ".join(down) + "."] if down else []),
                       causal_edges_used=o.edges_used, expected_improvement=_improvement(o) + _compensation(engine, o),
                       constraints=_constraints(engine, o), uncertainty=_uncertainty(o))


def explain_optimization(engine: InterventionEngine, r: OptimizationResult) -> Explanation:
    base = r.baseline
    if r.status == "no_intervention_needed":
        return Explanation(summary=["No intervention is needed: every target is already within its threshold in the no-intervention forecast."],
                           uncertainty=_uncertainty(base))
    if r.selected is None:
        lines = [f"No safe intervention within the allowed ranges brings any target within the threshold (status: {r.status})."]
        for x in r.infeasibility:
            lines.append(f"{x['variable']}: best reachable deviation {x['z_best']:.1f} vs target {x['target_z']:g} - " + "; ".join(x["reasons"]) + ".")
        return Explanation(summary=lines, why_not_alternatives=_alternatives(r), constraints=[f"max {engine.cfg.optimizer.max_interventions} interventions; ranges/limits are illustrative."],
                           uncertainty=_uncertainty(base))
    sel = r.selected
    head = ("Selected the cheapest safe option that meets every target" if r.status == "optimal"
            else "Targets cannot all be met. Selected the cheapest safe option that meets the REACHABLE targets")
    summary = [f"{head}: {_iv(sel)}."]
    why = [f"Objective J = {sel.objective:.3f} (cost {sel.objective_terms['cost']:.3f} + disruption {sel.objective_terms['disruption']:.3f} + risk {sel.objective_terms['risk']:.3f}); "
           f"weights cost/disruption/risk = {r.weights['cost']:g}/{r.weights['disruption']:g}/{r.weights['risk']:g}."]
    se = r.smallest_effective
    if se:
        for i in se["interventions"]:
            if i["point_model_minimum_move"] is not None:
                why.append(f"Smallest effective move: {i['variable']} {i['direction']} by {i['point_model_minimum_move']:.3g} is the point-model minimum"
                           f"{' (' + format(i['largest_move_that_fails'], '.3g') + ' fails)' if i['largest_move_that_fails'] is not None else ''}; "
                           f"selected {i['selected_move']:.3g} adds a robustness margin of {i['robustness_margin']:.3g}.")
        why.append(se["note"])
    feas = [c for c in r.candidates if c.status == "feasible"]
    if feas:
        why.append(f"{len(feas)} other feasible option(s) have a higher objective (best: {feas[0].label}, J {feas[0].objective:.3f}).")
    if r.status == "partial":
        for x in r.infeasibility:
            summary.append(f"Not reachable: {x['variable']} (best {x['z_best']:.1f} vs target {x['target_z']:g}) - " + "; ".join(x["reasons"]) + ".")
    return Explanation(summary=summary + [f"Expected: cost {sel.cost.total:g} {sel.cost.label}, disruption {sel.disruption:.1%}, residual risk {sel.residual_risk:.2f}."],
                       why_selected=why, why_not_alternatives=_alternatives(r), causal_edges_used=sel.edges_used,
                       expected_improvement=_improvement(sel) + _compensation(engine, sel), constraints=_constraints(engine, sel),
                       uncertainty=_uncertainty(sel))


def _alternatives(r: OptimizationResult) -> list[str]:
    lines, seen = [], set()
    for c in r.candidates:
        if c.status != "rejected":
            continue
        for x in c.reasons:
            key = (c.label, x["code"])
            if key in seen:
                continue
            seen.add(key)
            lines.append(f"{c.label}: {x['message']}")
    return lines[:12]
