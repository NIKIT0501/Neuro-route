"""Intervention optimizer: the smallest effective, safe, cheap intervention - not the largest improvement.

Minimises      J = w_cost * cost/cost_scale + w_disruption * disruption + w_risk * residual_risk
subject to     operating ranges, max change per move, max number of interventions, incompatible-pair rules,
               predicted-state limits (illustrative), the causal model, and a ROBUST target:
               every target's settled |z| <= z_target in at least `min_target_probability` of the bootstrap models.

Search (deterministic, no random numbers):
  1. do-nothing is a candidate;
  2. per actuator and direction, a grid from the current value towards the bound; the smallest magnitude that meets
     the target with the point model is found, then widened in small steps until the bootstrap criterion holds;
  3. combinations (up to `max_interventions`) on a coarse grid, verified with the ensemble for the best few.
If nothing is feasible, the best PARTIAL option is returned with machine-readable reasons.
"""

import itertools
import logging
from typing import Literal

import numpy as np
from pydantic import BaseModel

from app.intervention.engine import Eval, InterventionEngine
from app.intervention.interventions import InterventionError, InterventionSpec, allowed_range
from app.intervention.results import ScenarioOutcome

logger = logging.getLogger(__name__)
ROBUST_STEPS = 12


class CandidateSummary(BaseModel):
    label: str
    interventions: list[dict]
    n_interventions: int
    cost: float
    disruption: float
    residual_risk: float
    objective: float
    worst_target_z: float
    target_met: bool
    target_probability: float | None
    safe: bool
    status: Literal["selected", "feasible", "rejected"]
    reasons: list[dict]


class OptimizationResult(BaseModel):
    status: Literal["optimal", "no_intervention_needed", "partial", "infeasible"]
    selected: ScenarioOutcome | None
    baseline: ScenarioOutcome
    candidates: list[CandidateSummary]
    infeasibility: list[dict]
    smallest_effective: dict | None
    weights: dict[str, float]
    constraints: dict
    n_evaluated: int
    notes: list[str]


class _Cand:
    def __init__(self, specs: list[InterventionSpec], ev: Eval) -> None:
        self.specs, self.ev = specs, ev

    @property
    def label(self) -> str:
        return " + ".join(f"{r.variable} {r.current_value:g}->{r.proposed_value:g}" for r in self.ev.resolved)

    @property
    def worst_z(self) -> float:
        return float(self.ev.z_settled_c.max()) if self.ev.z_settled_c.size else 0.0


def optimize(engine: InterventionEngine) -> OptimizationResult:
    """Deterministic search; the result for a given engine never changes, so it is computed once per engine object
    (the services keep engines in an LRU cache). Callers must treat the returned model as read-only."""
    cached = getattr(engine, "_optimization", None)
    if cached is None:
        cached = _optimize(engine)
        engine._optimization = cached
    return cached


def _optimize(engine: InterventionEngine) -> OptimizationResult:
    cfg, opt = engine.cfg, engine.cfg.optimizer
    base = engine.baseline()
    base_out = engine.outcome("no_intervention", "baseline", base)
    constraints = {"safety": engine.cfg.safety.model_dump(mode="json"), "target": cfg.target.model_dump(mode="json"),
                   "max_interventions": opt.max_interventions, "illustrative": True}
    weights = opt.weights.model_dump()
    min_p = cfg.target.min_target_probability
    n_eval = 0
    if base.met_c and (base.prob or 0) >= min_p:
        return OptimizationResult(status="no_intervention_needed", selected=base_out, baseline=base_out, candidates=[],
                                  infeasibility=[], smallest_effective=None, weights=weights, constraints=constraints, n_evaluated=0,
                                  notes=["All targets are already within the threshold in the no-intervention forecast."])

    variables = opt.variables or [v for v in engine.names if _is_actuator(v) and v in (list(engine.model.equations) + engine.model.held)]
    unknown = [v for v in variables if v not in engine.names or not _is_actuator(v)]
    if unknown:
        raise InterventionError(f"Candidate variables {unknown} are not actuators of this model.",
                                [{"code": "not_actuatable", "variable": v, "message": f"{v} is not an actuator."} for v in unknown])
    records: list[dict] = []   # every rejected / feasible record for explanations

    # ------------------------------------------------------------------ single-variable search (point model)
    lims = {}
    for v in variables:
        lo, hi = allowed_range(v, cfg.safety)
        cur = engine.current[v]
        span = hi - lo
        lims[v] = {"increase": min(cfg.safety.max_change_fraction * span, hi - cur), "decrease": min(cfg.safety.max_change_fraction * span, cur - lo)}
    singles: dict[tuple[str, str], list[tuple[float, _Cand]]] = {}
    for v in variables:
        for d in ("increase", "decrease"):
            lim = lims[v][d]
            if lim < 1e-6:
                records.append({"variables": [v], "direction": d, "code": "no_room", "message": f"{v} is already at its {'upper' if d == 'increase' else 'lower'} operating limit."})
                continue
            sign = 1 if d == "increase" else -1
            pts = []
            for m in np.linspace(0, lim, opt.grid_points)[1:]:
                spec = InterventionSpec(variable=v, type="set", value=engine.current[v] + sign * float(m))
                try:
                    r = engine.resolve([spec], effects=False)
                except InterventionError:
                    continue
                ev = engine.evaluate(r, ensemble=False)
                n_eval += 1
                pts.append((float(m), _Cand([spec], ev)))
            singles[(v, d)] = pts

    finalists: list[_Cand] = []
    best_partial: list[_Cand] = []
    for (v, d), pts in singles.items():
        feas = [(m, c) for m, c in pts if c.ev.met_c and c.ev.safety_ok]
        if feas:
            m0, c0 = feas[0]
            robust = _robustify(engine, [c0.specs[0]], lims, [v], [d], m0, min_p)
            n_eval += robust[1]
            if robust[0] is not None:
                finalists.append(robust[0])
            else:
                records.append({"variables": [v], "direction": d, "code": "not_robust", "message": f"{v} {d} meets the target with the point model but not in {min_p:.0%} of bootstrap models within its allowed range."})
        else:
            if pts:
                bestc = min((c for _, c in pts), key=lambda c: (c.worst_z, c.ev.objective))
                records.append({"variables": [v], "direction": d, "code": "cannot_reach_target",
                                "message": f"{v} {d}: best reachable worst-target |z| = {bestc.worst_z:.1f} (target {cfg.target.z_target:g}).",
                                "best_worst_z": round(bestc.worst_z, 2), "safe": bestc.ev.safety_ok})
                if not bestc.ev.safety_ok:
                    records.append({"variables": [v], "direction": d, "code": "violates_safety", "message": f"{v} {d}: " + "; ".join(x["message"] for x in bestc.ev.violations if not x.get("pre_existing"))})
                best_partial.extend(c for _, c in pts if c.ev.safety_ok)

    # ------------------------------------------------------------------ combinations (coarse grid)
    pair_cands: list[_Cand] = []
    if opt.consider_combinations and opt.max_interventions >= 2 and len(variables) >= 2:
        for k in range(2, min(opt.max_interventions, len(variables)) + 1):
            g = opt.pair_grid if k == 2 else min(opt.pair_grid, 5)
            for combo in itertools.combinations(variables, k):
                for dirs in itertools.product(("increase", "decrease"), repeat=k):
                    if any(lims[v][d] < 1e-6 for v, d in zip(combo, dirs)):
                        continue
                    for fr in itertools.product(range(1, g + 1), repeat=k):
                        specs = [InterventionSpec(variable=v, type="set", value=engine.current[v] + (1 if d == "increase" else -1) * lims[v][d] * f / g)
                                 for v, d, f in zip(combo, dirs, fr)]
                        try:
                            r = engine.resolve(specs, effects=False)
                        except InterventionError as exc:
                            if any(i["code"] == "incompatible_combination" for i in exc.issues) and fr == (1,) * k:
                                records.append({"variables": list(combo), "direction": "/".join(dirs), "code": "incompatible_combination", "message": exc.issues[-1]["message"]})
                            continue
                        ev = engine.evaluate(r, ensemble=False)
                        n_eval += 1
                        c = _Cand(specs, ev)
                        pair_cands.append(c)
        feas_pairs = sorted((c for c in pair_cands if c.ev.met_c and c.ev.safety_ok), key=lambda c: c.ev.objective)
        seen = set()
        for c in feas_pairs:
            key = tuple(sorted((s.variable, 1 if s.value > engine.current[s.variable] else -1) for s in c.specs))
            if key in seen:
                continue
            seen.add(key)
            if len(seen) > opt.top_pairs:
                break
            robust = _robustify_combo(engine, c, lims, min_p)
            n_eval += robust[1]
            if robust[0] is not None:
                finalists.append(robust[0])
        if not feas_pairs and pair_cands:
            best_partial.extend(c for c in pair_cands if c.ev.safety_ok)

    # ------------------------------------------------------------------ selection
    th = cfg.target.z_target
    all_idx = list(range(len(engine.targets)))
    point_cands = [c for pts in singles.values() for _, c in pts] + pair_cands
    finalists.sort(key=lambda c: (c.ev.objective, len(c.specs), c.ev.cost))
    selected: _Cand | None = finalists[0] if finalists else None
    cands: list[CandidateSummary] = []
    for c in finalists:
        cands.append(_summary(c, "selected" if c is selected else "feasible", [] if c is selected else [
            {"code": "higher_objective", "message": f"Objective {c.ev.objective:.3f} vs {selected.ev.objective:.3f} for the selected option." if selected else ""}]))
    status = "optimal"
    infeasibility: list[dict] = []
    notes: list[str] = []
    unreachable: list[int] = []
    if selected is None:
        # Which targets can be brought within the threshold by ANY safe candidate, and jointly? (greedy maximal set)
        safe = [c for c in point_cands if c.ev.safety_ok]
        counts = [sum(1 for c in safe if c.ev.z_settled_c[i] <= th) for i in all_idx]
        sat = lambda c: [i for i in all_idx if c.ev.z_settled_c[i] <= th]  # noqa: E731
        best_c = max(safe, key=lambda c: (len(sat(c)), -c.ev.objective), default=None)
        req = sat(best_c) if best_c is not None else []
        unreachable = [i for i in all_idx if i not in req]
        if req:
            ok = sorted((c for c in safe if (c.ev.z_settled_c[req] <= th).all()), key=lambda c: (c.ev.objective, len(c.specs)))
            seen: set = set()
            partials: list[_Cand] = []
            for c in ok:
                key = tuple(sorted((s.variable, s.value > engine.current[s.variable]) for s in c.specs))
                if key in seen:
                    continue
                seen.add(key)
                if len(seen) > opt.top_pairs + 3:
                    break
                rb = _robustify_combo(engine, c, lims, min_p, req)
                n_eval += rb[1]
                if rb[0] is not None:
                    partials.append(rb[0])
            partials.sort(key=lambda c: (c.ev.objective, len(c.specs), c.ev.cost))
            if partials:
                selected = partials[0]
                status = "partial"
                for c in partials:
                    cands.append(_summary(c, "selected" if c is selected else "feasible", [
                        {"code": "partial_only", "message": "Meets the reachable targets only."}] if c is selected else [
                        {"code": "higher_objective", "message": f"Objective {c.ev.objective:.3f} vs {selected.ev.objective:.3f}."}]))
        if selected is None:
            status = "infeasible"
        infeasibility = _infeasibility(engine, base, point_cands, unreachable if req else all_idx, variables)
        if status == "partial":
            notes.append("Not all targets can be reached; the option below fixes the reachable ones and the rest are listed under infeasibility.")
    for r in records:
        cands.append(CandidateSummary(label=" + ".join(r["variables"]) + f" ({r.get('direction', '')})", interventions=[], n_interventions=len(r["variables"]),
                                      cost=0.0, disruption=0.0, residual_risk=base.risk_c, objective=0.0,
                                      worst_target_z=float(r.get("best_worst_z", 0.0)), target_met=False, target_probability=None,
                                      safe=r["code"] != "violates_safety", status="rejected", reasons=[r]))
    out_sel = None
    smallest = None
    if selected is not None:
        r = engine.resolve(selected.specs, effects=True)
        ev = selected.ev if selected.ev.ens is not None else engine.evaluate(r, ensemble=True)
        ev.resolved = [x[1] for x in r]
        out_sel = engine.outcome("optimized", "optimized", ev)
        smallest = _smallest(engine, selected, singles, lims, min_p)
    if len(cands) > 60:
        cands = [c for c in cands if c.status != "rejected"] + [c for c in cands if c.status == "rejected"][:20]
    notes.append("Constraints and costs are illustrative and configurable; confidence covers parameter uncertainty only.")
    return OptimizationResult(status=status, selected=out_sel, baseline=base_out, candidates=cands, infeasibility=infeasibility,
                              smallest_effective=smallest, weights=weights, constraints=constraints, n_evaluated=n_eval, notes=notes)


# ----------------------------------------------------------------------------------------------- helpers
def _is_actuator(v: str) -> bool:
    from app.intervention.interventions import role_of
    return role_of(v) == "controllable"


def _robustify(engine: InterventionEngine, specs: list[InterventionSpec], lims: dict, vs: list[str], ds: list[str], m0: float, min_p: float
               ) -> tuple[_Cand | None, int]:
    """Widen a single move from its point-model minimum until the bootstrap criterion holds (or the range is exhausted)."""
    v, d = vs[0], ds[0]
    sign = 1 if d == "increase" else -1
    lim = lims[v][d]
    n = 0
    for k in range(ROBUST_STEPS + 1):
        m = min(lim, m0 * (1 + 0.1 * k) + (0.01 * lim if k else 0))
        spec = InterventionSpec(variable=v, type="set", value=engine.current[v] + sign * m)
        try:
            r = engine.resolve([spec], effects=False)
        except InterventionError:
            break
        ev = engine.evaluate(r, ensemble=True)
        n += 1
        if ev.safety_ok and ev.prob is not None and ev.prob >= min_p and ev.met_c:
            return _Cand([spec], ev), n
        if m >= lim - 1e-9:
            break
    return None, n


def _ok(engine: InterventionEngine, ev: Eval, req: list[int] | None, min_p: float) -> bool:
    if req is None:
        return ev.safety_ok and ev.prob is not None and ev.prob >= min_p and ev.met_c
    th = engine.cfg.target.z_target
    p = float((ev.z_settled_e[:, req] <= th).all(axis=1).mean()) if ev.z_settled_e is not None else 0.0
    return ev.safety_ok and p >= min_p and bool((ev.z_settled_c[req] <= th).all())


def _robustify_combo(engine: InterventionEngine, c: _Cand, lims: dict, min_p: float, req: list[int] | None = None
                     ) -> tuple[_Cand | None, int]:
    n = 0
    for k in range(ROBUST_STEPS + 1):
        scale = 1.0 + 0.1 * k
        specs = []
        for s in c.specs:
            cur = engine.current[s.variable]
            d = "increase" if s.value > cur else "decrease"
            move = min(lims[s.variable][d], abs(s.value - cur) * scale)
            specs.append(InterventionSpec(variable=s.variable, type="set", value=cur + (move if d == "increase" else -move)))
        try:
            r = engine.resolve(specs, effects=False)
        except InterventionError:
            break
        ev = engine.evaluate(r, ensemble=True)
        n += 1
        if _ok(engine, ev, req, min_p):
            return _Cand(specs, ev), n
    return None, n


def _summary(c: _Cand, status: str, reasons: list[dict]) -> CandidateSummary:
    ev = c.ev
    return CandidateSummary(
        label=c.label, n_interventions=len(c.specs),
        interventions=[{"variable": r.variable, "from": r.current_value, "to": r.proposed_value, "unit": r.unit} for r in ev.resolved],
        cost=round(ev.cost, 3), disruption=round(float(ev.disruption_e.mean()) if ev.disruption_e is not None else ev.disruption_c, 4),
        residual_risk=round(float(ev.risk_e.mean()) if ev.risk_e is not None else ev.risk_c, 4), objective=round(ev.objective, 4),
        worst_target_z=round(c.worst_z, 2), target_met=ev.met_c, target_probability=round(ev.prob, 3) if ev.prob is not None else None,
        safe=ev.safety_ok, status=status, reasons=reasons)  # type: ignore[arg-type]


def _smallest(engine: InterventionEngine, sel: _Cand, singles: dict, lims: dict, min_p: float) -> dict:
    """Why the selected move is the smallest effective one: magnitude just below it fails (point model)."""
    out = {"interventions": []}
    for s in sel.specs:
        cur = engine.current[s.variable]
        d = "increase" if s.value > cur else "decrease"
        mag = abs(s.value - cur)
        pts = singles.get((s.variable, d), [])
        below = [(m, c) for m, c in pts if m < mag - 1e-9]
        fails = [m for m, c in below if not (c.ev.met_c and c.ev.safety_ok)]
        first_ok = next((m for m, c in pts if c.ev.met_c and c.ev.safety_ok), None)
        out["interventions"].append({"variable": s.variable, "direction": d, "selected_move": round(mag, 4),
                                     "point_model_minimum_move": round(first_ok, 4) if first_ok is not None and len(sel.specs) == 1 else None,
                                     "robustness_margin": round(mag - first_ok, 4) if first_ok is not None and len(sel.specs) == 1 else None,
                                     "largest_move_that_fails": round(max(fails), 4) if fails and len(sel.specs) == 1 else None})
    out["note"] = ("Moves below the point-model minimum do not bring every target within the threshold; the selected move adds a margin so that "
                   f"at least {min_p:.0%} of the bootstrap models meet the target.")
    return out


def _infeasibility(engine: InterventionEngine, base: Eval, point_cands: list, idx: list[int], variables: list[str]) -> list[dict]:
    th = engine.cfg.target.z_target
    out = []
    safe = [c for c in point_cands if c.ev.safety_ok]
    for i in idx:
        t = engine.targets[i]
        z_best = min([float(c.ev.z_settled_c[i]) for c in safe] + [float(base.z_settled_c[i])])
        reach = [a for a in variables if a == t or engine.paths(a, t)]
        off = engine.state.offsets.get(t, 0.0)
        reasons = []
        if not reach:
            reasons.append("no modelled actuator has a causal path to this variable")
        if abs(off) > 0 and engine.state.offset_tstats.get(t, 0) >= engine.cfg.simulation.offset_tstat and t not in variables:
            reasons.append(f"a persistent shift of {off:+.3g} in its own mechanism (t={engine.state.offset_tstats[t]:.0f}) is not removable "
                           "by any allowed actuator move - consistent with a fault at this component (e.g. wear) rather than an operating setting")
        if not reasons:
            reasons.append("the allowed operating range / single-move limit is exhausted before the target is reached, or reaching it needs an unsafe state")
        alone = z_best <= th
        if alone:
            reasons = [f"reachable on its own, but not together with the other targets within {engine.cfg.optimizer.max_interventions} "
                       "simultaneous interventions"]
        out.append({"variable": t, "z_best": round(z_best, 2), "z_baseline": round(float(base.z_settled_c[i]), 2),
                    "target_z": th, "actuators_with_path": reach, "reasons": reasons})
    return out
