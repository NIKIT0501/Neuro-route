"""Confidence in intervention predictions and in the optimizer's recommendation (needs the intervention engine)."""

import logging
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.intervention.engine import InterventionEngine
from app.intervention.model import ModelError
from app.intervention.optimizer import OptimizationResult
from app.intervention.results import ScenarioOutcome
from app.reliability.confidence import (CAUSAL_STATEMENT, ORDER, Component, Level, ReliabilityConfig, RunReliability, Signal,
                                         _component, _sig)

logger = logging.getLogger(__name__)
STATUS_SCORE = {"optimal": 1.0, "no_intervention_needed": 1.0, "partial": 0.3, "infeasible": 0.0}


class Backtest(BaseModel):
    n_anchors: int
    horizon: int
    model_mae_z: float | None
    persistence_mae_z: float | None
    skill: float | None
    note: str


class RecommendationReliability(BaseModel):
    overall: Level
    limiting_component: str
    run: RunReliability
    intervention_prediction: Component
    optimization: Component | None
    backtest: Backtest
    warnings: list[str]
    causal_statement: str = CAUSAL_STATEMENT


def backtest(engine: InterventionEngine, incidents: list, cfg: ReliabilityConfig) -> Backtest:
    """Free-run forecasts from earlier anchors in normal operation vs the observed future (and vs persistence).

    Coefficients were fitted on rows up to the final anchor, so this is an IN-SAMPLE check of the structure: the state
    and the hidden offsets at each earlier anchor use only data before that anchor. It detects a model that cannot even
    reproduce normal behaviour; it is not an out-of-sample guarantee.
    """
    frame, sc, H = engine.frame, engine.cfg.simulation, cfg.backtest_horizon
    index = pd.DatetimeIndex(frame.index)
    bad = np.zeros(len(frame), dtype=bool)
    for inc in incidents:
        lo, hi = int(index.searchsorted(pd.Timestamp(inc.start))), int(index.searchsorted(pd.Timestamp(inc.end)))
        bad[max(lo - 150, 0): hi + 150] = True
    first = sc.offset_window + engine.model.max_lag + 20
    last = engine.anchor_row - H - 1
    cand = [r for r in range(first, last, 25) if not bad[max(r - 50, 0): r + H + 1].any()]
    if len(cand) < cfg.backtest_anchors:
        return Backtest(n_anchors=len(cand), horizon=H, model_mae_z=None, persistence_mae_z=None, skill=None,
                        note="Too few quiet anchors before the incident for a backtest.")
    pick = [cand[int(i)] for i in np.linspace(0, len(cand) - 1, cfg.backtest_anchors)]
    cols = [engine.names.index(t) for t in engine.targets]
    scale = np.array([max(engine.model.equations[t].sigma, 1e-9) for t in engine.targets])
    m_err, p_err = [], []
    for r in pick:
        try:
            state = engine.model.anchor(frame, r, sc)
        except ModelError:
            continue
        traj = engine.model.simulate(state, [], H, ensemble=False).values[0][:, cols]
        actual = frame[engine.targets].iloc[r + 1: r + 1 + H].to_numpy(dtype=float)
        if actual.shape[0] < H or np.isnan(actual).any():
            continue
        last_obs = frame[engine.targets].iloc[r].to_numpy(dtype=float)
        m_err.append(np.mean(np.abs(traj - actual) / scale))
        p_err.append(np.mean(np.abs(last_obs[None] - actual) / scale))
    if not m_err:
        return Backtest(n_anchors=0, horizon=H, model_mae_z=None, persistence_mae_z=None, skill=None, note="No usable anchors.")
    m, p = float(np.mean(m_err)), float(np.mean(p_err))
    return Backtest(n_anchors=len(m_err), horizon=H, model_mae_z=round(m, 3), persistence_mae_z=round(p, 3),
                    skill=round(1 - m / max(p, 1e-9), 3),
                    note="In-sample structure check (coefficients fitted on these rows; states use only earlier data). "
                         "MAE in units of the equation residual sigma.")


def assess_intervention(engine: InterventionEngine, outcome: ScenarioOutcome, base: ScenarioOutcome, bt: Backtest,
                        cfg: ReliabilityConfig) -> Component:
    p = outcome.target_probability
    r_out = max(outcome.extrapolation.values(), default=0.0)
    r_base = max(base.extrapolation.values(), default=0.0)
    rel_extrap = r_out / max(r_base, 1.0)
    sigs = [
        _sig("decision_certainty", None if p is None else abs(2 * p - 1), 0.2, 0.9,
             "|2p-1| with p = share of bootstrap models in which the targets are met (0 = coin flip)"),
        _sig("extrapolation_vs_no_action", rel_extrap, 2.0, 1.0,
             "distance of simulated states from the training data, relative to the no-action forecast (<=1: the option moves "
             "towards the data; a fault state itself is usually outside the normal training range)"),
        _sig("backtest_skill", bt.skill, cfg.backtest_poor, cfg.backtest_good, f"1 - MAE(model)/MAE(persistence) over {bt.n_anchors} quiet anchors"),
        _sig("tentative_edge_share", 1 - float(np.mean([e["status"] != "supported" for e in engine.model.used_edges]))
             if engine.model.used_edges else None, 0.3, 1.0, "share of model edges that are 'supported'"),
    ]
    if outcome.kind != "baseline":
        b = base.targets
        better = [t.z_end <= bt_.z_end for t, bt_ in zip(outcome.targets, b)]
        sigs.append(_sig("effect_direction_consistent", float(np.mean(better)) if better else None, 0.3, 1.0,
                         "targets whose end deviation is lower than in the no-action forecast"))
    caps: list[tuple[Level, str]] = []
    warns: list[str] = []
    if outcome.extrapolation_flag:
        warns.append("Simulated states lie outside the normal training range (expected while the system is in a fault state); "
                     "treat the numbers as extrapolation.")
    if rel_extrap > 2.0:
        caps.append(("low", "the option pushes the system further outside the training data than doing nothing"))
    sus = [t for t in engine.suspects if t in engine.targets]
    if sus:
        caps.append(("low", "target deviation may be a measurement fault"))
        warns.append(f"{', '.join(sus)}: deviation could be a sensor fault; the predicted benefit would not be physical in that case.")
    if bt.skill is not None and bt.skill < 0:
        caps.append(("low", "model forecasts quiet periods worse than persistence"))
        warns.append("The structural model does not beat persistence on quiet historical periods.")
    if any(e["status"] != "supported" for e in engine.model.used_edges):
        caps.append(("medium", "tentative edges are part of the model"))
    warns += [w for w in outcome.warnings if w not in warns]
    return _component("intervention_prediction", sigs, cfg,
                      "Parameter uncertainty and fit quality of the structural simulation; not hidden confounders or model misspecification.",
                      caps, warns)


def assess_optimization(result: OptimizationResult, engine: InterventionEngine, cfg: ReliabilityConfig,
                        stability: float | None = None) -> Component:
    sel = result.selected
    sigs = [_sig("status", STATUS_SCORE[result.status], 0.0, 1.0, f"optimizer status '{result.status}'")]
    caps: list[tuple[Level, str]] = []
    warns: list[str] = []
    if sel is not None:
        sigs.append(_sig("robust_probability", sel.target_probability, engine.cfg.target.min_target_probability, 1.0,
                         "share of bootstrap models in which the selected option meets the target"))
        # NOT scored: the margin to the target and the gap to the runner-up. The optimizer returns the smallest effective option,
        # so both sit near zero by construction; scoring them made every optimal recommendation 'low' (Phase 9, round 1).
    if stability is not None:
        sigs.append(_sig("selection_stability", stability, 0.5, 1.0, "share of ensemble seeds that select the same interventions at similar cost"))
    if result.status == "partial":
        caps.append(("medium", "targets not jointly reachable"))
        warns.append("Not every target can be reached with the allowed actions: the recommendation is partial by construction. "
                     "Reachable targets were usually met in synthetic evaluation (evaluation/comparison_report.md), "
                     "but the unreachable ones stay unmet.")
    elif result.status == "infeasible":
        caps.append(("low", "no feasible intervention"))
    if sel is not None and sel.warnings:
        caps.append(("low", "compensating or measurement-suspect option"))
    return _component("optimization", sigs, cfg, "Whether the selected option is robustly the smallest effective one under the model.",
                      caps, warns)


def combine(run: RunReliability, interv: Component, opt: Component | None, bt: Backtest) -> RecommendationReliability:
    parts = {**run.components, "intervention_prediction": interv}
    if opt is not None:
        parts["optimization"] = opt
    worst = min(parts.values(), key=lambda c: (ORDER[c.level], c.score))
    warns = list(dict.fromkeys(run.warnings + interv.warnings + (opt.warnings if opt else [])))
    return RecommendationReliability(overall=worst.level, limiting_component=worst.component, run=run, intervention_prediction=interv,
                                     optimization=opt, backtest=bt, warnings=warns)
