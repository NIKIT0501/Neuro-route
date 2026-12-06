"""Simulation engine facade: builds the structural model at an anchor time and evaluates interventions.

Anchor rule: the simulation starts at 'now' = a row inside (or at the end of) an incident; only rows up to 'now' are
used for the initial state, the hidden offsets and the equation fits. Future rows are never read.
"""

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.anomaly.config import SeverityThresholds
from app.anomaly.context import ContextModel
from app.causal.graph import CausalGraph
from app.causal.rootcause import Incident
from app.data.variables import VARIABLE_BY_NAME
from app.intervention.config import FullConfig
from app.intervention.fitting import build_fit_masks
from app.intervention.interventions import (
    ExpectedEffect, InterventionError, InterventionSpec, ResolvedIntervention, validate)
from app.intervention.model import AnchorState, Imposed, ModelError, StructuralModel
from app.intervention.results import (
    ConfidenceOut, CostOut, DownstreamImpact, SafetyOut, ScenarioOutcome, SeriesOut, TargetOutcome)
from app.intervention.risk import frozen_expectation, risk_from_z, settled_z, severity_label, z_from_frozen, z_series

logger = logging.getLogger(__name__)
HISTORY_ROWS = 300


@dataclass
class Eval:
    resolved: list[ResolvedIntervention]
    imposed: list[Imposed]
    central: np.ndarray                   # (H, p)
    ens: np.ndarray | None                # (K, H, p)
    zc: np.ndarray                        # (H, T)
    ze: np.ndarray | None                 # (K, H, T)
    z_settled_c: np.ndarray               # (T,)
    z_settled_e: np.ndarray | None        # (K, T)
    risk_c: float
    risk_e: np.ndarray | None
    met_c: bool
    met_e: np.ndarray | None
    prob: float | None
    cost: float
    disruption_c: float
    disruption_e: np.ndarray | None
    objective: float
    terms: dict[str, float]
    safety_ok: bool
    violations: list[dict]
    extrap: dict[str, float] = field(default_factory=dict)


class InterventionEngine:
    def __init__(self, model: StructuralModel, state: AnchorState, history: pd.DataFrame, context: ContextModel, cfg: FullConfig,
                 targets: list[str], current: dict[str, float], incident: Incident | None, anchor_row: int, frame: pd.DataFrame,
                 graph: CausalGraph) -> None:
        self.model, self.state, self.history, self.context, self.cfg = model, state, history, context, cfg
        self.targets, self.current, self.incident, self.anchor_row = targets, current, incident, anchor_row
        self.frame, self.graph = frame, graph
        self.names = model.names
        self.H = cfg.simulation.horizon_steps
        self.anchor_time = history.index[-1]
        self._baseline: Eval | None = None
        self._frozen = None
        self._z_now, self.sign = self._observed_z()
        self.suspects = self._measurement_suspects()

    # ------------------------------------------------------------------------------------- build
    @classmethod
    def build(cls, frame: pd.DataFrame, graph: CausalGraph, incidents: list[Incident], context: ContextModel,
              guard: np.ndarray | None, cfg: FullConfig, incident_id: str | None = None) -> "InterventionEngine":
        names = [n.id for n in graph.nodes]
        index = pd.DatetimeIndex(frame.index)
        exogenous = [n for n in names if (VARIABLE_BY_NAME.get(n) and VARIABLE_BY_NAME[n].role == "exogenous")]
        incident = cls._pick_incident(incidents, incident_id) if (incident_id or cfg.simulation.anchor_at is None) else None
        if cfg.simulation.anchor_at is not None:
            anchor = int(index.searchsorted(pd.Timestamp(cfg.simulation.anchor_at), side="right")) - 1
            if incident_id is None:
                incident = next((i for i in incidents if pd.Timestamp(i.start) <= index[max(anchor, 0)] <= pd.Timestamp(i.end)), incident)
        else:
            assert incident is not None
            lo = int(index.searchsorted(pd.Timestamp(incident.start)))
            hi = int(index.searchsorted(pd.Timestamp(incident.end)))
            anchor = lo + int(cfg.simulation.anchor_position * max(hi - lo, 0))
        if anchor < 0 or anchor >= len(index):
            raise ModelError("Anchor time is outside the dataset.")
        masks = build_fit_masks(index, incidents, guard, names, cfg.simulation.fit_pad_steps)
        past = frame.iloc[: anchor + 1]
        model = StructuralModel.fit(past, graph, {k: v[: anchor + 1] for k, v in masks.items()}, exogenous, cfg.simulation)
        state = model.anchor(frame, anchor, cfg.simulation)
        keep = list(dict.fromkeys(names + [c for c in context.columns_ if c in frame.columns]
                                  + [c for c in context.context_cols if c in frame.columns]))
        history = frame[keep].iloc[max(0, anchor + 1 - HISTORY_ROWS): anchor + 1]
        current = {n: float(frame[n].iloc[max(0, anchor - 4): anchor + 1].mean()) for n in names}
        targets = cls._targets(cfg, incident, model)
        return cls(model, state, history, context, cfg, targets, current, incident, anchor, frame, graph)

    @staticmethod
    def _pick_incident(incidents: list[Incident], incident_id: str | None) -> Incident:
        if incident_id:
            inc = next((i for i in incidents if i.id == incident_id), None)
            if inc is None:
                raise ModelError(f"Incident '{incident_id}' was not found in this causal run.")
            return inc
        cands = [i for i in incidents if i.kind in ("failure", "unexplained")]
        if not cands:
            raise ModelError("This causal run contains no failure incident to analyse; pass anchor_at to simulate a chosen time.")
        rank = {"CRITICAL": 3, "HIGH": 2, "MEDIUM": 1, "LOW": 0}
        return max(cands, key=lambda i: (rank.get(str(i.max_severity).upper(), 0), pd.Timestamp(i.end)))

    @staticmethod
    def _targets(cfg: FullConfig, incident: Incident | None, model: StructuralModel) -> list[str]:
        eq = set(model.equations)
        if cfg.target.variables:
            bad = [v for v in cfg.target.variables if v not in eq]
            if bad:
                raise ModelError(f"Target variables {bad} are not modelled outputs (inputs cannot be targets). Options: {sorted(eq)}.")
            return list(cfg.target.variables)
        if incident is None:
            raise ModelError("No incident at the anchor time: specify target.variables.")
        t = [v for v in incident.anomalous_variables if v in eq]
        if not t:
            raise ModelError("The incident has no modelled anomalous variable; specify target.variables.")
        return t

    # -------------------------------------------------------------------------------- helpers
    def _measurement_suspects(self) -> list[str]:
        """Targets whose deviation is a persistent shift of their own mechanism AND that have no downstream sensor to
        corroborate it: a physical fault and a sensor fault look the same from this variable alone."""
        out = []
        sources = {e["source"] for e in self.model.used_edges}
        for t in self.targets:
            if t in self.model.equations and abs(self.state.offsets.get(t, 0.0)) > 0 and t not in sources:
                out.append(t)
        return out

    def _observed_z(self) -> tuple[np.ndarray, np.ndarray]:
        """Observed anomaly score now (|mean z| over the last settle window) and the direction of the failure (+1/-1)."""
        _, z = self.context.residual_z(self.history)
        m = np.nan_to_num(z[self.targets].iloc[-self.cfg.target.settle_steps:].mean().to_numpy(dtype=float))
        return np.abs(m), np.where(m >= 0, 1.0, -1.0)

    def _z(self, values: np.ndarray) -> np.ndarray:
        """Excess deviation in the direction of the observed failure (negative = better than expected).
        Accepts (H, p) or (K, H, p); with a frozen operating context the expected values are cached (identical numbers)."""
        if self.cfg.target.context == "frozen":
            if self._frozen is None:
                self._frozen = frozen_expectation(self.context, self.history, self.names, self.state.step_seconds, self.targets,
                                                  values.shape[-2], self.state.exogenous)
            idx = [self.names.index(t) for t in self.targets]
            return z_from_frozen(values, idx, *self._frozen) * self.sign
        if values.ndim == 3:
            return np.stack([self._z(v) for v in values])
        z = z_series(self.context, self.history, values, self.names, self.state.step_seconds, self.targets,
                     freeze_context=self.cfg.target.context == "frozen", hold=self.state.exogenous)
        return z * self.sign

    def resolve(self, specs: list[InterventionSpec], allow_hypothetical: bool = False, max_interventions: int | None = None,
                effects: bool = True) -> list[tuple[InterventionSpec, ResolvedIntervention, Imposed]]:
        out = validate(specs, self.current, self.names, list(self.model.equations) + self.model.held, self.cfg.safety, self.cfg.cost,
                       allow_hypothetical, max_interventions)
        if effects:
            for _, res, _ in out:
                res.expected_effects = self.expected_effects(res.variable)
        return out

    # ----------------------------------------------------------------------------- graph paths
    def paths(self, source: str, target: str, max_len: int = 5) -> list[list[dict]]:
        adj: dict[str, list[dict]] = {}
        for e in self.model.used_edges:
            adj.setdefault(e["source"], []).append(e)
        found: list[list[dict]] = []

        def dfs(node: str, trail: list[dict], seen: set[str]) -> None:
            if node == target and trail:
                found.append(list(trail))
                return
            if len(trail) >= max_len:
                return
            for e in adj.get(node, []):
                if e["target"] not in seen:
                    dfs(e["target"], trail + [e], seen | {e["target"]})

        dfs(source, [], {source})
        return found

    def _path_sign(self, path: list[dict]) -> int:
        s = 1
        for e in path:
            eq = self.model.equations[e["target"]]
            i = next(k for k, (pn, lag) in enumerate(eq.parents) if pn == e["source"] and lag == e["lag"])
            s *= 1 if eq.beta[2 + i] >= 0 else -1
        return s

    def expected_effects(self, variable: str) -> list[ExpectedEffect]:
        out = []
        for v in self.names:
            if v == variable or v in self.model.exogenous:
                continue
            ps = self.paths(variable, v)
            if ps:
                best = min(ps, key=lambda p: (len(p), -min(e["confidence"] for e in p)))
                out.append(ExpectedEffect(variable=v, path=[variable] + [e["target"] for e in best], lags=[e["lag"] for e in best],
                                          sign="increase" if self._path_sign(best) > 0 else "decrease"))
        return out

    @staticmethod
    def edge_label(e: dict) -> str:
        return f"{e['source']} -> {e['target']} (lag {e['lag']}, {e['status']}, conf {e['confidence']:.2f})"

    def edges_between(self, sources: list[str], target: str) -> list[str]:
        edge_labels: dict[str, str] = {}
        for s in sources:
            for p in self.paths(s, target):
                for e in p:
                    edge_labels[f"{e['source']}>{e['target']}"] = self.edge_label(e)
        return list(edge_labels.values())

    # --------------------------------------------------------------------------------- evaluate
    def evaluate(self, resolved: list[tuple[InterventionSpec, ResolvedIntervention, Imposed]] | None, ensemble: bool = True) -> Eval:
        cfg, H = self.cfg, self.H
        imposed = [r[2] for r in resolved] if resolved else []
        res = [r[1] for r in resolved] if resolved else []
        c = self.model.simulate(self.state, imposed, H, ensemble=False)
        e = self.model.simulate(self.state, imposed, H, ensemble=True) if ensemble else None
        central = c.values[0]
        ens = e.values if e is not None else None
        zc = self._z(central)
        ze = self._z(ens) if ens is not None else None
        settle = cfg.target.settle_steps
        zs_c, zs_e = settled_z(zc, settle), (settled_z(ze, settle) if ze is not None else None)
        risk_c = float(risk_from_z(zs_c[None], cfg.target)[0])
        risk_e = risk_from_z(zs_e, cfg.target) if zs_e is not None else None
        bounds_ok_c = self._bounds_ok(central[None], settle)[0]
        met_c = bool((zs_c <= cfg.target.z_target).all() and bounds_ok_c)
        met_e = ((zs_e <= cfg.target.z_target).all(axis=1) & self._bounds_ok(ens, settle)) if zs_e is not None else None
        prob = float(met_e.mean()) if met_e is not None else None
        cost = float(sum(r.cost for r in res))
        base = self._baseline if (self._baseline is not None and resolved) else None
        d_c, d_e = self._disruption(central, ens, base)
        w = cfg.optimizer.weights
        risk_term = float(risk_e.mean()) if risk_e is not None else risk_c
        dis_term = float(d_e.mean()) if d_e is not None else d_c
        terms = {"cost": w.cost * cost / cfg.cost.cost_scale, "disruption": w.disruption * dis_term, "risk": w.risk * risk_term}
        ok, viol = self._safety(central, ens, settle, self._baseline if resolved else None)
        extrap = (e or c).extrapolation
        return Eval(res, imposed, central, ens, zc, ze, zs_c, zs_e, risk_c, risk_e, met_c, met_e, prob, cost, d_c, d_e,
                    float(sum(terms.values())), terms, ok, viol, extrap)

    def baseline(self) -> Eval:
        if self._baseline is None:
            self._baseline = self.evaluate(None, ensemble=True)
        return self._baseline

    def _bounds_ok(self, vals: np.ndarray, settle: int) -> np.ndarray:
        ok = np.ones(vals.shape[0], dtype=bool)
        for v, (lo, hi) in self.cfg.target.bounds.items():
            if v not in self.names:
                continue
            m = vals[:, -settle:, self.names.index(v)].mean(axis=1)
            if lo is not None:
                ok &= m >= lo
            if hi is not None:
                ok &= m <= hi
        return ok

    def _disruption(self, central: np.ndarray, ens: np.ndarray | None, base: "Eval | None") -> tuple[float, np.ndarray | None]:
        kpi = "production_output_upm"
        if base is None or kpi not in self.names:
            return 0.0, (np.zeros(ens.shape[0]) if ens is not None else None)
        j = self.names.index(kpi)
        nominal = VARIABLE_BY_NAME[kpi].nominal or 1.0
        dc = float(np.maximum(base.central[:, j] - central[:, j], 0).mean() / nominal)
        de = None
        if ens is not None and base.ens is not None:
            de = np.maximum(base.ens[:, :, j] - ens[:, :, j], 0).mean(axis=1) / nominal
        return dc, de

    def _safety(self, central: np.ndarray, ens: np.ndarray | None, settle: int, base: "Eval | None" = None
                ) -> tuple[bool, list[dict]]:
        """Limits on PREDICTED settled values. A limit already exceeded in the no-intervention forecast is reported as
        pre-existing and does not block an option unless the option makes that variable worse."""
        viol: list[dict] = []
        for v, (lo, hi) in self.cfg.safety.predicted_limits.items():
            if v not in self.names:
                continue
            j = self.names.index(v)
            val = float(central[-self.cfg.safety.settle_steps:, j].mean())
            share = 0.0
            if ens is not None:
                m = ens[:, -self.cfg.safety.settle_steps:, j].mean(axis=1)
                share = float(((m > hi) if hi is not None else (m < lo)).mean()) if (hi is not None or lo is not None) else 0.0
                if hi is not None and lo is not None:
                    share = float(((m > hi) | (m < lo)).mean())
            bad = (hi is not None and val > hi) or (lo is not None and val < lo)
            if bad or share >= 0.2:
                pre = False
                if base is not None:
                    bv = float(base.central[-self.cfg.safety.settle_steps:, j].mean())
                    base_bad = (hi is not None and bv > hi) or (lo is not None and bv < lo)
                    worse = (hi is not None and val > bv + 1e-6 and val > hi) or (lo is not None and val < bv - 1e-6 and val < lo)
                    pre = base_bad and not worse
                viol.append({"code": "predicted_limit", "variable": v, "predicted_settled": round(val, 3),
                             "limit": [lo, hi], "ensemble_share_violating": round(share, 2), "pre_existing": pre,
                             "message": f"Predicted settled {v} = {val:.3g} vs illustrative limit [{lo}, {hi}]"
                                        + (" (already exceeded without intervention; not made worse)." if pre else ".")})
        return (not any(not x["pre_existing"] for x in viol) if base is not None else not viol), viol

    # ---------------------------------------------------------------------------------- outcome
    def outcome(self, name: str, kind: str, ev: Eval) -> ScenarioOutcome:
        cfg, base = self.cfg, self.baseline()
        is_base = kind == "baseline"
        steps = list(range(cfg.simulation.report_every - 1, self.H, cfg.simulation.report_every))
        if steps[-1] != self.H - 1:
            steps.append(self.H - 1)
        lo_q, hi_q = cfg.simulation.band
        obs_n = 30
        series: dict[str, SeriesOut] = {}
        for v in self.names:
            if v in self.model.exogenous:
                continue
            j = self.names.index(v)
            hist = self.history[v].to_numpy(dtype=float)[-obs_n:]
            o_steps = list(range(-len(hist) + 1, 1, cfg.simulation.report_every))
            o_vals = [float(hist[s + len(hist) - 1]) for s in o_steps]
            band = ev.ens[:, :, j] if ev.ens is not None else None
            series[v] = SeriesOut(
                variable=v, unit=VARIABLE_BY_NAME[v].unit if v in VARIABLE_BY_NAME else None,
                provenance="model_estimated" if is_base else "simulated_counterfactual",
                observed_steps=o_steps, observed=[round(x, 4) for x in o_vals], steps=steps,
                central=[round(float(ev.central[s, j]), 4) for s in steps],
                lo=[round(float(x), 4) for x in np.percentile(band[:, steps], lo_q, axis=0)] if band is not None else None,
                hi=[round(float(x), 4) for x in np.percentile(band[:, steps], hi_q, axis=0)] if band is not None else None)
        targets = []
        for t_i, t in enumerate(self.targets):
            zs = ev.z_settled_e[:, t_i] if ev.z_settled_e is not None else None
            cps = {str(c): round(float(ev.zc[c - 1, t_i]), 3) for c in cfg.simulation.checkpoints if c <= self.H}
            targets.append(TargetOutcome(
                variable=t, z_now_observed=round(float(self._z_now[t_i]), 3), z_end=round(float(ev.z_settled_c[t_i]), 3),
                z_end_lo=round(float(np.percentile(zs, lo_q)), 3) if zs is not None else None,
                z_end_hi=round(float(np.percentile(zs, hi_q)), 3) if zs is not None else None,
                z_baseline_end=round(float(base.z_settled_c[t_i]), 3),
                severity_now=severity_label(self._z_now[t_i], cfg.target), severity_end=severity_label(max(float(ev.z_settled_c[t_i]), 0.0), cfg.target),
                met=bool(ev.z_settled_c[t_i] <= cfg.target.z_target),
                met_probability=round(float((zs <= cfg.target.z_target).mean()), 3) if zs is not None else None, checkpoints=cps))
        downstream, edges_all = self._downstream(ev, base, [r.variable for r in ev.resolved])
        settle_step = self._settle_step(ev.zc)
        conf = self._confidence(ev, base, is_base)
        flag = any(r > cfg.simulation.extrapolation_limit for r in ev.extrap.values())
        warnings = []
        sus = [t for t in self.suspects if t not in {r.variable for r in ev.resolved}]
        if sus and ev.resolved:
            warnings.append("; ".join(f"{t} shows a persistent shift of {self.state.offsets[t]:+.3g} with no downstream sensor to corroborate it" for t in sus)
                            + ". A sensor fault cannot be ruled out: verify the sensor before acting on this option.")
            levels = ["low", "medium", "high"]
            conf.level = levels[max(levels.index(conf.level) - 1, 0)]  # type: ignore[assignment]
            conf.basis.append("deviation of " + ", ".join(sus) + " cannot be separated from a possible sensor fault")
        comp = [t for t in self.targets if t not in {r.variable for r in ev.resolved} and abs(self.state.offsets.get(t, 0.0)) > 0
                and t not in self.suspects and t in self.model.equations and t not in self.model.exogenous]
        if comp and ev.resolved:
            warnings.append("; ".join(f"{t} carries a persistent shift of {self.state.offsets[t]:+.3g}" for t in comp)
                            + ". The option offsets that shift through other variables instead of removing it, so its predicted size "
                              "depends on slope estimates whose bias the bootstrap bands do not cover (evaluation: often over-optimistic).")
            conf.level = "low"  # type: ignore[assignment]
            conf.basis.append("relies on offsetting a persistent hidden shift (" + ", ".join(comp) + ") rather than removing it")
        return ScenarioOutcome(
            name=name, kind=kind, provenance="model_estimated" if is_base else "simulated_counterfactual",  # type: ignore[arg-type]
            interventions=ev.resolved, series=series, targets=targets, downstream=downstream,
            cost=CostOut(total=round(ev.cost, 3), items={r.variable: r.cost for r in ev.resolved}, label=cfg.cost.label),
            disruption=round(float(ev.disruption_e.mean()) if ev.disruption_e is not None else ev.disruption_c, 4),
            disruption_note="mean production shortfall vs the no-intervention forecast, as a fraction of nominal output",
            residual_risk=round(float(ev.risk_e.mean()) if ev.risk_e is not None else ev.risk_c, 4),
            residual_risk_lo=round(float(np.percentile(ev.risk_e, lo_q)), 4) if ev.risk_e is not None else None,
            residual_risk_hi=round(float(np.percentile(ev.risk_e, hi_q)), 4) if ev.risk_e is not None else None,
            objective=round(ev.objective, 4), objective_terms={k: round(v, 4) for k, v in ev.terms.items()},
            target_met=ev.met_c, target_probability=round(ev.prob, 3) if ev.prob is not None else None, settle_step=settle_step,
            safety=SafetyOut(ok=ev.safety_ok, violations=ev.violations), extrapolation={k: round(v, 2) for k, v in ev.extrap.items()},
            extrapolation_flag=flag, confidence=conf, edges_used=edges_all, warnings=warnings)

    def _settle_step(self, z: np.ndarray) -> int | None:
        ok = (z <= self.cfg.target.z_target).all(axis=1)
        if not ok[-1]:
            return None
        bad = np.where(~ok)[0]
        return int(bad[-1] + 1) if len(bad) else 0

    def _downstream(self, ev: Eval, base: Eval, intervened: list[str]) -> tuple[list[DownstreamImpact], list[str]]:
        out: list[DownstreamImpact] = []
        edge_labels: dict[str, str] = {}
        if not intervened:
            return out, []
        s = self.cfg.target.settle_steps
        for v in self.names:
            if v in intervened or v in self.model.exogenous:
                continue
            j = self.names.index(v)
            end, b_end = float(ev.central[-s:, j].mean()), float(base.central[-s:, j].mean())
            delta = end - b_end
            scale = max(self.context.scale_.get(v, 0.0), 1e-9)
            d_lo = d_hi = None
            if ev.ens is not None and base.ens is not None:
                d = ev.ens[:, -s:, j].mean(axis=1) - base.ens[:, -s:, j].mean(axis=1)
                d_lo, d_hi = float(np.percentile(d, self.cfg.simulation.band[0])), float(np.percentile(d, self.cfg.simulation.band[1]))
            edges = self.edges_between(intervened, v)
            if abs(delta) / scale >= 1.0 and edges:
                for lab in edges:
                    edge_labels[lab] = lab
                out.append(DownstreamImpact(variable=v, unit=VARIABLE_BY_NAME[v].unit if v in VARIABLE_BY_NAME else None,
                                            baseline_end=round(b_end, 4), end=round(end, 4), delta=round(delta, 4),
                                            delta_lo=round(d_lo, 4) if d_lo is not None else None,
                                            delta_hi=round(d_hi, 4) if d_hi is not None else None,
                                            delta_z=round(delta / scale, 2), edges_used=edges))
        out.sort(key=lambda d: -abs(d.delta_z))
        return out, list(edge_labels)

    def _confidence(self, ev: Eval, base: Eval, is_base: bool) -> ConfidenceOut:
        basis: list[str] = []
        prob = ev.prob if ev.prob is not None else 0.0
        consistency = 1.0
        if not is_base and ev.z_settled_e is not None and base.z_settled_e is not None:
            consistency = float((ev.z_settled_e.max(axis=1) <= base.z_settled_e.max(axis=1)).mean())
            basis.append(f"{consistency:.0%} of bootstrap models agree the intervention lowers the worst target deviation")
        basis.append(f"target met in {prob:.0%} of bootstrap models")
        ratio = max(ev.extrap.values()) if ev.extrap else 0.0
        extrap_ok = ratio <= self.cfg.simulation.extrapolation_limit
        basis.append("simulated states stay inside the range seen in training" if extrap_ok else
                     f"simulated states leave the training range (distance ratio {ratio:.2f}); extrapolation")
        weak = [e for e in self.model.used_edges if e["status"] != "supported"]
        if weak:
            basis.append(f"{len(weak)} tentative edge(s) are part of the model")
        score = 0.5 * prob + 0.3 * consistency + 0.2 * (1.0 if extrap_ok else 0.0)
        level = "high" if score >= 0.85 and extrap_ok else "medium" if score >= 0.6 else "low"
        if is_base:
            level, score = ("medium" if extrap_ok else "low"), round(score, 3)
        return ConfidenceOut(level=level, score=round(score, 3), basis=basis)  # type: ignore[arg-type]
