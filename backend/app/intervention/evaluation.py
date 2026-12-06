"""Evaluation of the intervention engine against KNOWN structural equations (synthetic data only).

The oracle re-simulates the TRUE equations (app.data.generators.scm) noise-free from the true physical state at the
anchor, with the true fault severities held at their anchor level and the same plant inputs as the engine. It is used
ONLY here, after the engine has produced its answers; the engine never sees it.

Model performance (engine vs oracle under identical assumptions) is reported separately from simulator assumptions
(oracle vs what actually happened next in the data: load changes, fault growth, noise).
"""

import itertools
import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.data.generators.scm import EQUATIONS
from app.data.variables import VARIABLE_BY_NAME
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.interventions import InterventionError, InterventionSpec
from app.intervention.model import Imposed
from app.intervention.optimizer import OptimizationResult, optimize

logger = logging.getLogger(__name__)
FAULTS = ("fault_cooling", "fault_pressure", "fault_bearing", "fault_sensor")


class Oracle:
    """Noise-free true dynamics from the true state, faults frozen at their anchor severity."""

    def __init__(self, true_states: pd.DataFrame, labels: pd.DataFrame, index: pd.DatetimeIndex, names: list[str]) -> None:
        self.states = true_states.reindex(index)
        lab = labels.set_index(pd.DatetimeIndex(pd.to_datetime(labels["timestamp"]))) if "timestamp" in labels.columns else labels
        self.labels = lab.reindex(index)
        self.names = names
        self.L = 4

    def severities(self, anchor_row: int) -> dict[str, float]:
        row = self.labels.iloc[anchor_row]
        return {f: float(row.get(f"{f}_severity", 0.0) or 0.0) for f in FAULTS}

    def simulate(self, anchor_row: int, inputs: dict[str, float], imposed: list[Imposed], horizon: int) -> np.ndarray:
        names, p, L = self.names, len(self.names), self.L
        col = {n: i for i, n in enumerate(names)}
        X = np.zeros((L + horizon, p))
        X[:L] = self.states[names].iloc[anchor_row - L + 1: anchor_row + 1].to_numpy(dtype=float)
        for n, v in inputs.items():
            X[L:, col[n]] = v
        sev = self.severities(anchor_row)
        do = {i.variable: i for i in imposed}
        eqs = {e.target: e for e in EQUATIONS}
        for step in range(horizon):
            t = L + step
            for v, i in do.items():
                if v not in eqs:
                    X[t, col[v]] = i.value(step)
            for v, e in eqs.items():
                if v not in col:
                    continue
                if v in do:
                    X[t, col[v]] = do[v].value(step)
                    continue
                drive = e.intercept + sum(pr.coef * X[t - pr.lag, col[pr.name]] for pr in e.parents)
                drive += sum(fe.coef * sev.get(fe.fault, 0.0) for fe in e.fault_effects if fe.kind == "physical")
                X[t, col[v]] = e.ar * X[t - 1, col[v]] + (1 - e.ar) * drive
        return X[L:]


class IncidentEval(BaseModel):
    incident_id: str
    anchor: str
    root_candidates: list[str]
    status: str
    selected: list[str]
    selected_cost: float | None
    predicted_met: bool | None
    predicted_probability: float | None
    true_met: bool | None
    true_worst_z: float | None
    oracle_feasible: bool
    baseline_true_worst_z: float
    baseline_true_met: bool
    infeasibility_agrees: bool | None
    forecast_mae_model_pct: dict[str, float]
    forecast_mae_persistence_pct: dict[str, float]
    model_vs_oracle_baseline_pct: float
    assumption_gap_pct: float
    effect_abs_error_pct: float
    effect_abs_error_z: float
    effect_sign_accuracy: float
    effect_n: int
    naive_restore_cost: float | None
    naive_restore_true_met: bool | None
    naive_best_improvement_cost: float | None
    stable: bool | None = None
    stability_cost_range_pct: float | None = None
    seconds: float


@dataclass
class _Scorer:
    engine: InterventionEngine
    oracle: Oracle

    def nominal(self, v: str) -> float:
        n = VARIABLE_BY_NAME[v].nominal if v in VARIABLE_BY_NAME else None
        return abs(n) if n else 1.0

    def true_z(self, imposed: list[Imposed]) -> np.ndarray:
        e = self.engine
        vals = self.oracle.simulate(e.anchor_row, e.state.exogenous, imposed, e.H)
        return e._z(vals)

    def true_settled(self, imposed: list[Imposed]) -> np.ndarray:
        return self.true_z(imposed)[-self.engine.cfg.target.settle_steps:].mean(axis=0)


def _imposed(engine: InterventionEngine, specs: list[InterventionSpec]) -> tuple[list[Imposed], float] | None:
    try:
        r = engine.resolve(specs, effects=False)
    except InterventionError:
        return None
    return [x[2] for x in r], sum(x[1].cost for x in r)


def evaluate_incident(engine: InterventionEngine, oracle: Oracle, incident_id: str, opt: OptimizationResult,
                      stability: list[OptimizationResult] | None = None) -> IncidentEval:
    import time
    t0 = time.time()
    sc = _Scorer(engine, oracle)
    cfg, H = engine.cfg, engine.H
    th = cfg.target.z_target
    names = engine.names
    nonin = [v for v in engine.model.equations]
    scale = {v: max(engine.context.scale_.get(v, 1e-9), 1e-9) for v in nonin}
    # ---- baseline: model vs oracle (same assumptions) and oracle vs what actually happened
    base = engine.baseline().central
    o_base = oracle.simulate(engine.anchor_row, engine.state.exogenous, [], H)
    j = {n: i for i, n in enumerate(names)}
    model_vs_oracle = float(np.mean([np.abs(base[:, j[v]] - o_base[:, j[v]]).mean() / sc.nominal(v) for v in nonin]) * 100)
    fut = engine.frame[names].iloc[engine.anchor_row + 1: engine.anchor_row + 1 + H].to_numpy(dtype=float)
    last = engine.frame[names].iloc[engine.anchor_row].to_numpy(dtype=float)
    mae_m, mae_p = {}, {}
    ahead_gap = []
    for h in (10, 30, 60):
        if len(fut) >= h:
            mae_m[str(h)] = float(np.mean([np.nanmean(np.abs(base[:h, j[v]] - fut[:h, j[v]])) / sc.nominal(v) for v in nonin]) * 100)
            mae_p[str(h)] = float(np.mean([np.nanmean(np.abs(last[j[v]] - fut[:h, j[v]])) / sc.nominal(v) for v in nonin]) * 100)
    hh = min(30, len(fut))
    gap = float(np.mean([np.nanmean(np.abs(o_base[:hh, j[v]] - fut[:hh, j[v]])) / sc.nominal(v) for v in nonin]) * 100) if hh else float("nan")
    # ---- effect estimation on a panel of single-actuator moves
    abs_pct, abs_z, signs = [], [], []
    base_settle = o_base[-cfg.target.settle_steps:].mean(axis=0)
    for v in [x for x in names if VARIABLE_BY_NAME.get(x) and VARIABLE_BY_NAME[x].role == "controllable"]:
        lo, hi = cfg.safety.operating_ranges[v]
        for frac in (-0.4, -0.2, -0.1, 0.1, 0.2, 0.4):
            val = engine.current[v] + frac * (hi - lo)
            if not lo <= val <= hi:
                continue
            res = _imposed(engine, [InterventionSpec(variable=v, type="set", value=val)])
            if res is None:
                continue
            imp, _ = res
            est = engine.model.simulate(engine.state, imp, H, ensemble=False).values[0]
            tru = oracle.simulate(engine.anchor_row, engine.state.exogenous, imp, H)
            e_eff = est[-cfg.target.settle_steps:].mean(axis=0) - base[-cfg.target.settle_steps:].mean(axis=0)
            t_eff = tru[-cfg.target.settle_steps:].mean(axis=0) - base_settle
            for w in nonin:
                if w == v:
                    continue
                if abs(t_eff[j[w]]) / scale[w] >= 1.0:  # a real, detectable effect
                    abs_pct.append(abs(e_eff[j[w]] - t_eff[j[w]]) / sc.nominal(w) * 100)
                    abs_z.append(abs(e_eff[j[w]] - t_eff[j[w]]) / scale[w])
                    signs.append(float(np.sign(e_eff[j[w]]) == np.sign(t_eff[j[w]])))
    # ---- recommendation checked against the oracle
    sel = opt.selected
    sel_vars = [i.variable for i in sel.interventions] if sel else []
    true_met = true_worst = None
    if sel and sel.interventions:
        imp = [Imposed(i.variable, i.current_value, i.proposed_value, i.start_step, i.ramp_steps) for i in sel.interventions]
        z = sc.true_settled(imp)
        req = list(range(len(engine.targets)))
        if opt.status == "partial":
            req = [i for i, t in enumerate(engine.targets) if t not in {x["variable"] for x in opt.infeasibility}]
        true_met = bool((z[req] <= th).all())
        true_worst = float(z[req].max())
    base_true = sc.true_settled([])
    # ---- is ANY candidate feasible in the oracle? (singles grid + coarse pairs, same candidate space as the optimizer)
    oracle_feasible, best_improve_cost, best_improve_z = False, None, np.inf
    acts = [x for x in names if VARIABLE_BY_NAME.get(x) and VARIABLE_BY_NAME[x].role == "controllable"]
    lims = {}
    for v in acts:
        lo, hi = cfg.safety.operating_ranges[v]
        for d, sgn in (("up", 1), ("down", -1)):
            room = (hi - engine.current[v]) if sgn > 0 else (engine.current[v] - lo)
            lims[(v, sgn)] = min(cfg.safety.max_change_fraction * (hi - lo), room)
    combos: list[list[tuple[str, int, float]]] = []
    for v in acts:
        for sgn in (1, -1):
            if lims[(v, sgn)] > 1e-6:
                combos += [[(v, sgn, lims[(v, sgn)] * f / 20)] for f in range(1, 21)]
    for a, b in itertools.combinations(acts, 2):
        for sa, sb in itertools.product((1, -1), repeat=2):
            if lims[(a, sa)] > 1e-6 and lims[(b, sb)] > 1e-6:
                combos += [[(a, sa, lims[(a, sa)] * fa / 5), (b, sb, lims[(b, sb)] * fb / 5)] for fa in range(1, 6) for fb in range(1, 6)]
    for combo in combos:
        specs = [InterventionSpec(variable=v, type="set", value=engine.current[v] + s * m) for v, s, m in combo]
        res = _imposed(engine, specs)
        if res is None:
            continue
        z = sc.true_settled(res[0])
        if (z <= th).all():
            oracle_feasible = True
        if float(z.max()) < best_improve_z:
            best_improve_z, best_improve_cost = float(z.max()), res[1]
    agree = None
    if opt.status == "infeasible":
        agree = not oracle_feasible
    elif opt.status in ("optimal", "partial"):
        agree = bool(true_met) if opt.status == "optimal" else None
    # ---- naive strategies
    nominal_specs = []
    for v in acts:
        nom = VARIABLE_BY_NAME[v].nominal
        lo, hi = cfg.safety.operating_ranges[v]
        cur = engine.current[v]
        tgt = float(np.clip(nom, cur - cfg.safety.max_change_fraction * (hi - lo), cur + cfg.safety.max_change_fraction * (hi - lo)))
        if abs(tgt - cur) > 1e-6:
            nominal_specs.append(InterventionSpec(variable=v, type="set", value=tgt))
    naive_cost = naive_met = None
    if nominal_specs:
        try:
            r = engine.resolve(nominal_specs, effects=False, max_interventions=len(nominal_specs))
            naive_cost = sum(x[1].cost for x in r)
            naive_met = bool((sc.true_settled([x[2] for x in r]) <= th).all())
        except InterventionError:
            pass
    stable = cost_rng = None
    if stability:
        sets = [tuple(sorted(i.variable for i in o.selected.interventions)) if o.selected else () for o in [opt] + stability]
        costs = [o.selected.cost.total for o in [opt] + stability if o.selected]
        stable = len(set(sets)) == 1
        cost_rng = float((max(costs) - min(costs)) / max(np.mean(costs), 1e-9) * 100) if costs else None
    inc = next((i for i in [None]), None)
    return IncidentEval(
        incident_id=incident_id, anchor=str(engine.anchor_time), root_candidates=[], status=opt.status, selected=sel_vars,
        selected_cost=sel.cost.total if sel else None, predicted_met=sel.target_met if sel else None,
        predicted_probability=sel.target_probability if sel else None, true_met=true_met, true_worst_z=true_worst,
        oracle_feasible=oracle_feasible, baseline_true_worst_z=float(base_true.max()), baseline_true_met=bool((base_true <= th).all()), infeasibility_agrees=agree,
        forecast_mae_model_pct=mae_m, forecast_mae_persistence_pct=mae_p, model_vs_oracle_baseline_pct=model_vs_oracle,
        assumption_gap_pct=gap, effect_abs_error_pct=float(np.mean(abs_pct)) if abs_pct else float("nan"),
        effect_abs_error_z=float(np.median(abs_z)) if abs_z else float("nan"),
        effect_sign_accuracy=float(np.mean(signs)) if signs else float("nan"), effect_n=len(signs), naive_restore_cost=naive_cost,
        naive_restore_true_met=naive_met, naive_best_improvement_cost=best_improve_cost if oracle_feasible else None,
        stable=stable, stability_cost_range_pct=cost_rng, seconds=round(time.time() - t0, 1))


def summarise(evals: list[IncidentEval]) -> dict:
    def m(xs: list[float]) -> float | None:
        xs = [x for x in xs if x is not None and not np.isnan(x)]
        return float(np.mean(xs)) if xs else None

    real = [e for e in evals if not e.baseline_true_met]          # incidents with a real physical deviation
    artefact = [e for e in evals if e.baseline_true_met]          # measurement-only deviation (e.g. sensor malfunction)
    opt = [e for e in real if e.status == "optimal"]
    part = [e for e in real if e.status == "partial"]
    inf = [e for e in real if e.status == "infeasible"]
    both = [e for e in opt if e.true_met and e.naive_restore_cost and e.selected_cost]
    return {
        "n_incidents": len(evals),
        "status_counts": {s: sum(e.status == s for e in evals) for s in ("optimal", "partial", "infeasible", "no_intervention_needed")},
        "n_real_physical": len(real),
        "n_measurement_artefact": len(artefact),
        "artefact_unnecessary_action": sum(e.status in ("optimal", "partial") for e in artefact),
        "artefact_no_action": sum(e.status == "infeasible" for e in artefact),
        "optimization_feasibility_rate": m([float(e.status == "optimal") for e in evals]),
        "optimal_rate_real_problems": m([float(e.status == "optimal") for e in real]),
        "oracle_feasible_rate_real_problems": m([float(e.oracle_feasible) for e in real]),
        "target_achievement_rate_oracle": m([float(e.true_met) for e in opt if e.true_met is not None]),
        "false_assurance_rate": m([float(not e.true_met) for e in opt if e.predicted_met and e.true_met is not None]),
        "partial_reachable_target_achievement_oracle": m([float(e.true_met) for e in part if e.true_met is not None]),
        "partial_worst_deviation_reduction": m([1.0 - max(e.true_worst_z, 0.0) / e.baseline_true_worst_z for e in part
                                                if e.true_worst_z is not None and e.baseline_true_worst_z > 0]),
        "infeasible_claims_confirmed_real": m([float(not e.oracle_feasible) for e in inf]),
        "baseline_forecast_mae_pct_30": m([e.forecast_mae_model_pct.get("30") for e in evals]),
        "persistence_mae_pct_30": m([e.forecast_mae_persistence_pct.get("30") for e in evals]),
        "model_vs_oracle_baseline_pct": m([e.model_vs_oracle_baseline_pct for e in evals]),
        "assumption_gap_pct_30": m([e.assumption_gap_pct for e in evals]),
        "effect_abs_error_pct_of_nominal": m([e.effect_abs_error_pct for e in evals]),
        "effect_abs_error_z_median": m([e.effect_abs_error_z for e in evals]),
        "effect_sign_accuracy": m([e.effect_sign_accuracy for e in evals]),
        "cost_vs_restore_all_nominal": m([e.selected_cost / e.naive_restore_cost for e in both]),
        "cost_vs_best_improvement_ignoring_cost": m([e.selected_cost / e.naive_best_improvement_cost for e in opt
                                                      if e.selected_cost and e.naive_best_improvement_cost]),
        "restore_all_meets_target_rate": m([float(e.naive_restore_true_met) for e in real if e.naive_restore_true_met is not None]),
        "stability_same_selection_rate": m([float(e.stable) for e in evals if e.stable is not None]),
        "stability_cost_range_pct": m([e.stability_cost_range_pct for e in evals if e.stability_cost_range_pct is not None]),
    }
