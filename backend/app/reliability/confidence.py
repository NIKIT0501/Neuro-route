"""Confidence and reliability engine.

Five separate assessments, each built only from *measured* signals (no hand-typed percentages):

  data_quality           missing/frozen/spike share on the involved sensors, history length
  anomaly_detection      detector agreement, excess over threshold, persistence, residual calibration on held-out normal rows
  causal_structure       bootstrap stability, supported-vs-tentative share, direction and lag stability of the edges on the
                         incident subgraph
  root_cause             score margin to the runner-up, temporal consistency, mechanism-shift size, share of the incident
                         explained, sensor-ambiguity of the root variable
  intervention_prediction  ensemble agreement, extrapolation, backtest skill of the structural model, tentative edges
  optimization           status, robust margin, runner-up gap (and optionally stability across ensemble seeds)

Each signal is mapped to [0, 1] by a documented piecewise-linear ramp between a "poor" and a "good" anchor (anchors are
conventions in ``ReliabilityConfig``). A component's score is the geometric mean of its signals, so one very weak signal
drags it down. Hard *caps* (e.g. a single detector, an unclassifiable sensor shift, extrapolation) limit the level
regardless of the score. The overall level is the WEAKEST component: a chain is as reliable as its weakest link.

Scores are an evidence index, not probabilities. Whether higher levels really go with higher success rates is measured
separately in the Phase 9 calibration evaluation. Causal statements are always hypotheses under stated assumptions.
"""

from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from app.anomaly.results import AnomalyReport
from app.causal.graph import CausalEdge, CausalGraph
from app.causal.rootcause import Incident
from app.reliability.sensors import PropagationCheck, SensorDiagnostics

Level = Literal["high", "medium", "low", "insufficient"]
ORDER = {"insufficient": 0, "low": 1, "medium": 2, "high": 3}

CAUSAL_STATEMENT = ("Root causes and effects are hypotheses consistent with the data under the causal assumptions "
                    "(no hidden confounders, approximately linear and stable mechanisms). They are not proven causation.")


class ReliabilityConfig(BaseModel):
    high_at: float = Field(0.75, description="Component score for level 'high'.")
    medium_at: float = Field(0.5, description="Component score for level 'medium'.")
    min_baseline_rows: int = Field(500, description="Below this, causal evidence is called insufficient.")
    min_edge_confidence: float = Field(0.6, description="Edges below this bootstrap frequency are 'unstable'.")
    excess_poor: float = 1.0
    excess_good: float = 4.0
    persistence_poor: int = 5
    persistence_good: int = 60
    calibration_exceed_poor: float = 20.0
    calibration_exceed_good: float = 3.0
    margin_poor: float = 0.0
    margin_good: float = 0.3
    backtest_poor: float = 0.0
    backtest_good: float = 0.5
    backtest_anchors: int = 4
    backtest_horizon: int = 30


class Signal(BaseModel):
    name: str
    value: float | None
    score: float = Field(description="0 (poor) .. 1 (good) after the documented mapping.")
    basis: str


class Component(BaseModel):
    component: str
    level: Level
    score: float
    signals: list[Signal]
    caps: list[str] = []
    warnings: list[str] = []
    insufficient_evidence: bool = False
    covers: str


class RunReliability(BaseModel):
    incident_id: str | None
    overall: Level
    limiting_component: str
    components: dict[str, Component]
    warnings: list[str]
    causal_statement: str = CAUSAL_STATEMENT
    method_note: str = ("Evidence index from measured signals; weakest-link combination. Not a probability; see the calibration "
                        "evaluation for how levels relate to observed success.")


# ------------------------------------------------------------------------------------------------- helpers
def ramp(x: float | None, poor: float, good: float) -> float:
    if x is None or not np.isfinite(x):
        return 0.0
    if good == poor:
        return 1.0
    return float(np.clip((x - poor) / (good - poor), 0.0, 1.0))


def _sig(name: str, value: float | None, poor: float, good: float, basis: str) -> Signal:
    return Signal(name=name, value=None if value is None else round(float(value), 4), score=round(ramp(value, poor, good), 3), basis=basis)


def _component(name: str, signals: list[Signal], cfg: ReliabilityConfig, covers: str, caps: list[tuple[Level, str]] | None = None,
               warnings: list[str] | None = None, insufficient: bool = False) -> Component:
    if insufficient or not signals:
        return Component(component=name, level="insufficient", score=0.0, signals=signals, caps=[c for _, c in caps or []],
                         warnings=warnings or [], insufficient_evidence=True, covers=covers)
    score = float(np.exp(np.mean(np.log(np.clip([s.score for s in signals], 0.02, 1.0)))))
    level: Level = "high" if score >= cfg.high_at else "medium" if score >= cfg.medium_at else "low"
    for cap, _ in caps or []:
        if ORDER[cap] < ORDER[level]:
            level = cap
    return Component(component=name, level=level, score=round(score, 3), signals=signals, caps=[c for _, c in caps or []],
                     warnings=warnings or [], covers=covers)


def _overlap(start: str, end: str, a: pd.Timestamp, b: pd.Timestamp) -> bool:
    return pd.Timestamp(start) <= b and pd.Timestamp(end) >= a


# ------------------------------------------------------------------------------------------------- run level
def assess_run(*, incident: Incident | None, graph: CausalGraph, anomalies: AnomalyReport, sensors: SensorDiagnostics,
               frame: pd.DataFrame, context, guard: np.ndarray | None, cfg: ReliabilityConfig | None = None) -> RunReliability:
    cfg = cfg or ReliabilityConfig()
    comps: dict[str, Component] = {}
    warnings: list[str] = []
    if incident is None:
        comp = _component("data_quality", [], cfg, "No failure incident in this run.", insufficient=True,
                          warnings=["No incident to assess."])
        return RunReliability(incident_id=None, overall="insufficient", limiting_component="data_quality",
                              components={"data_quality": comp}, warnings=["No failure incident in this run."])
    a, b = pd.Timestamp(incident.start), pd.Timestamp(incident.end)
    involved = list(dict.fromkeys(incident.anomalous_variables + [h.root_variable for h in incident.hypotheses[:1]]))
    comps["data_quality"] = _data_quality(involved, a, b, graph, sensors, cfg)
    comps["anomaly_detection"] = _anomaly(incident, a, b, anomalies, frame, context, guard, cfg)
    comps["causal_structure"] = _causal(involved, graph, cfg)
    comps["root_cause"] = _root_cause(incident, a, b, sensors, cfg)
    for c in comps.values():
        warnings += c.warnings
    worst = min(comps.values(), key=lambda c: (ORDER[c.level], c.score))
    return RunReliability(incident_id=incident.id, overall=worst.level, limiting_component=worst.component, components=comps,
                          warnings=list(dict.fromkeys(warnings)))


def _data_quality(involved: list[str], a, b, graph: CausalGraph, sensors: SensorDiagnostics, cfg: ReliabilityConfig) -> Component:
    q = {v.variable: v for v in sensors.variables}
    rel = [q[v].reliability for v in involved if v in q]
    miss = [q[v].missing_fraction for v in involved if v in q]
    in_window = [f for f in sensors.flags if f.variable in involved and f.kind in ("frozen_or_filled", "spike", "missing")
                 and _overlap(f.start, f.end, a, b)]
    sigs = [
        _sig("min_sensor_reliability", min(rel) if rel else None, 0.8, 1.0, "1 - share of rows with frozen/missing/spike problems; worst involved sensor"),
        _sig("max_missing_fraction", 1 - max(miss) if miss else None, 0.9, 1.0, "1 - largest raw missing share among involved sensors"),
        _sig("history_rows", graph.n_baseline_rows, cfg.min_baseline_rows / 2, cfg.min_baseline_rows * 4, "clean baseline rows used for discovery"),
    ]
    warns, caps = [], []
    for f in in_window:
        warns.append(f"{f.variable}: {f.kind.replace('_', ' ')} during the incident ({f.evidence})")
        caps.append(("low", f"{f.variable} data problem inside the incident window"))
    insuff = graph.n_baseline_rows < cfg.min_baseline_rows
    if insuff:
        warns.append(f"Only {graph.n_baseline_rows} clean baseline rows (< {cfg.min_baseline_rows}): evidence is insufficient.")
    return _component("data_quality", sigs, cfg, "Whether the involved readings can be taken at face value.", caps, warns, insuff)


def _anomaly(incident: Incident, a, b, report: AnomalyReport, frame: pd.DataFrame, context, guard, cfg: ReliabilityConfig) -> Component:
    inc = [x for x in report.anomalies if x.variable in incident.anomalous_variables + ["multivariate"]
           and pd.Timestamp(x.onset_at) <= b and pd.Timestamp(x.end_at) >= a]
    methods = {x.method for x in inc}
    n_methods = len(report.methods)
    excess = max((x.score / x.threshold for x in inc if x.threshold > 0), default=None)
    duration = max((x.duration_steps for x in inc), default=0)
    exceed = _calibration_exceedance(frame, context, guard, report, incident.anomalous_variables)
    sigs = [
        _sig("detector_agreement", len(methods) / max(n_methods, 1), 1 / max(n_methods, 1) - 1e-9, 1.0,
             f"{len(methods)} of {n_methods} detection methods alarmed on this incident"),
        _sig("excess_over_threshold", excess, cfg.excess_poor, cfg.excess_good, "peak score / alarm threshold"),
        _sig("persistence_steps", duration, cfg.persistence_poor, cfg.persistence_good, "longest alarm episode (steps)"),
        _sig("calibration_exceedance_ratio", None if exceed is None else exceed, cfg.calibration_exceed_poor,
             cfg.calibration_exceed_good, "held-out normal rows: observed share of |z|>3 divided by the Gaussian expectation (0.27 %)"),
    ]
    warns, caps = [], []
    if len(methods) <= 1 and n_methods > 1:
        caps.append(("medium", "only one detection method alarmed"))
        warns.append("Only one anomaly detector confirmed this incident.")
    if exceed is not None and exceed > cfg.calibration_exceed_poor:
        warns.append(f"Residuals have heavy tails on held-out normal data ({exceed:.0f}x the Gaussian exceedance): alarm thresholds are less reliable.")
    if not inc:
        return _component("anomaly_detection", [], cfg, "Whether the anomaly signal itself is trustworthy.", insufficient=True,
                          warnings=["No detector alarm overlaps this incident."])
    return _component("anomaly_detection", sigs, cfg, "Whether the anomaly signal itself is trustworthy (not whether the cause is right).",
                      caps, warns)


def _calibration_exceedance(frame, context, guard, report: AnomalyReport, variables: list[str]) -> float | None:
    """|z|>3 share on the held-out calibration slice of the training window, relative to the Gaussian expectation."""
    if context is None:
        return None
    t = report.train_steps
    lo = int((1 - getattr(context, "calibration_fraction", 0.4)) * t)
    cols = [v for v in variables if v in getattr(context, "columns_", [])]
    if not cols or t - lo < 30:
        return None
    _, z = context.residual_z(frame[context.columns_].iloc[: t])
    seg = z[cols].iloc[lo:t].to_numpy(dtype=float)
    seg = seg[np.isfinite(seg)]
    if seg.size < 100:
        return None
    return float((np.abs(seg) > 3).mean() / 0.0027)


def _incident_edges(involved: list[str], graph: CausalGraph) -> list[CausalEdge]:
    s = set(involved)
    return [e for e in graph.edges if e.source in s and e.target in s]


def _causal(involved: list[str], graph: CausalGraph, cfg: ReliabilityConfig) -> Component:
    edges = _incident_edges(involved, graph)
    if not edges:
        return _component("causal_structure", [], cfg, "Stability of the discovered cause-effect links.", insufficient=True,
                          warnings=["No discovered edge connects the incident variables; no causal pathway can be assessed."])
    conf = [e.confidence for e in edges]
    sigs = [
        _sig("min_edge_bootstrap_frequency", min(conf), 0.3, 0.9, "least stable edge among the incident variables"),
        _sig("mean_edge_bootstrap_frequency", float(np.mean(conf)), 0.5, 0.95, "mean bootstrap frequency of those edges"),
        _sig("supported_share", float(np.mean([e.status == "supported" for e in edges])), 0.3, 1.0, "share of edges marked supported (not tentative)"),
        _sig("directed_share", float(np.mean([e.direction == "directed" for e in edges])), 0.3, 1.0, "share with a resolved direction"),
        _sig("mean_lag_stability", float(np.mean([e.lag_confidence for e in edges])), 0.4, 0.9, "bootstrap frequency of the same lag"),
    ]
    unstable = [e for e in edges if e.confidence < cfg.min_edge_confidence]
    warns = [f"Unstable relationship {e.source} -> {e.target} (appeared in {e.confidence:.0%} of resamples)." for e in unstable]
    undirected = [e for e in edges if e.direction != "directed"]
    warns += [f"Direction of {e.source} - {e.target} is unresolved." for e in undirected]
    caps: list[tuple[Level, str]] = [("medium", "at least one unstable edge")] if unstable else []
    insuff = graph.n_baseline_rows < cfg.min_baseline_rows
    return _component("causal_structure", sigs, cfg, "Stability of the discovered cause-effect links (structure only).", caps, warns, insuff)


def _root_cause(incident: Incident, a, b, sensors: SensorDiagnostics, cfg: ReliabilityConfig) -> Component:
    hyps = incident.hypotheses
    if not hyps:
        return _component("root_cause", [], cfg, "Confidence in the top root-cause hypothesis.", insufficient=True,
                          warnings=["No root-cause hypothesis was produced for this incident."])
    top = hyps[0]
    margin = (top.score - hyps[1].score) / top.score if len(hyps) > 1 and top.score > 0 else 1.0
    temporal = [d.temporally_consistent for d in top.downstream if d.temporally_consistent is not None]
    covered = {top.root_variable} | {d.variable for d in top.downstream}
    share = len(covered & set(incident.anomalous_variables)) / max(len(incident.anomalous_variables), 1)
    sigs = [
        _sig("score_margin_to_runner_up", margin, cfg.margin_poor, cfg.margin_good, "(top - second) / top hypothesis score"),
        _sig("phase4_hypothesis_confidence", top.confidence, 0.3, 0.9, "confidence reported by the root-cause ranking"),
        _sig("temporal_consistency", float(np.mean(temporal)) if temporal else None, 0.3, 1.0, "downstream effects that start after the root onset"),
        _sig("mechanism_shift_z", abs(top.mechanism_shift_z) if top.mechanism_shift_z is not None else None, 2.0, 6.0,
             "size of the shift of the root variable's own mechanism"),
        _sig("incident_explained_share", share, 0.3, 1.0, "share of the anomalous variables reached by the hypothesis"),
    ]
    warns = [CAUSAL_STATEMENT]
    caps: list[tuple[Level, str]] = []
    amb = [p for p in sensors.propagation if p.variable == top.root_variable and _overlap(p.start, p.end, a, b)]
    for p in amb:
        if p.verdict in ("ambiguous_leaf", "inconsistent_with_physical"):
            caps.append(("low", f"{top.root_variable}: {p.verdict}"))
            warns.append(f"{top.root_variable}: {p.explanation}")
    if len(hyps) > 1 and margin < 0.1:
        warns.append(f"{hyps[1].root_variable} is almost as likely a cause as {top.root_variable}; the ranking does not separate them.")
        caps.append(("medium", "runner-up hypothesis within 10 % of the top score"))
    return _component("root_cause", sigs, cfg, "Confidence that the top-ranked variable is the origin (a hypothesis, not a proof).", caps, warns)
