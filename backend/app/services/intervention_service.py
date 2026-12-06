"""Intervention service: causal run -> structural model -> what-if / comparison / optimization -> persistence.

Inference uses only observed data up to the anchor time. Ground truth is never read here (only by evaluation).
"""

import hashlib
import logging
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import func, select

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.causal.graph import CausalGraph
from app.causal.rootcause import RootCauseReport
from app.core.errors import BadRequestError, NotFoundError
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.explain import Explanation, explain_optimization, explain_scenario
from app.intervention.interventions import InterventionError, InterventionSpec
from app.intervention.model import ModelError
from app.intervention.optimizer import optimize
from app.intervention.results import ScenarioOutcome
from app.models.orm import InterventionScenario, SimulationRecord
from app.schemas.intervention import (
    CompareRequest, ComparisonResult, ComparisonRow, ExplanationOut, OptimizationOut, OptimizeRequest, ScenarioCreate,
    ScenarioDetail, ScenarioList, ScenarioOut, SimulationDetail, SimulationList, SimulationOut, WhatIfRequest, WhatIfResult)
from app.services.causal_service import CausalService

logger = logging.getLogger(__name__)
KINDS = ("whatif", "comparison", "optimization")
ENGINE_CACHE = 8


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class InterventionService:
    def __init__(self, causal: CausalService) -> None:
        self.causal = causal
        self.anomalies = causal.anomalies
        self.storage = causal.storage
        self.session_factory = causal.session_factory
        self._base: dict[str, tuple[pd.DataFrame, Any, np.ndarray, CausalGraph, RootCauseReport]] = {}
        self._engines: "OrderedDict[str, InterventionEngine]" = OrderedDict()

    # ------------------------------------------------------------------------------------- engine
    def _inputs(self, run_id: str):
        if run_id in self._base:
            return self._base[run_id]
        record = self.causal._record(run_id)  # 404 on unknown / malformed id
        graph, data = self.causal._graph(run_id)
        roots = RootCauseReport.model_validate(data["root_causes"])
        frame, _f, _l, _s = self.anomalies._load(record.dataset_id)  # labels are NOT used
        _, adata = self.anomalies._report(record.anomaly_run_id)
        eng = AnomalyEngine(AnomalyConfig.model_validate(adata["config"]))
        try:
            eng.fit(frame)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        guard = eng.context.out_of_context(frame).to_numpy()
        self._base = {k: v for k, v in list(self._base.items())[-3:]}
        self._base[run_id] = (frame, eng.context, guard, graph, roots)
        return self._base[run_id]

    def engine(self, run_id: str, config: FullConfig, incident_id: str | None) -> InterventionEngine:
        key = hashlib.sha1(f"{run_id}|{incident_id}|{config.model_dump_json()}".encode()).hexdigest()
        if key in self._engines:
            self._engines.move_to_end(key)
            return self._engines[key]
        frame, context, guard, graph, roots = self._inputs(run_id)
        try:
            eng = InterventionEngine.build(frame, graph, roots.incidents, context, guard, config, incident_id)
        except (ModelError, ValueError) as exc:
            raise BadRequestError(str(exc)) from exc
        self._engines[key] = eng
        while len(self._engines) > ENGINE_CACHE:
            self._engines.popitem(last=False)
        return eng

    @staticmethod
    def _bad(exc: InterventionError) -> BadRequestError:
        return BadRequestError(str(exc), issues=exc.issues)

    # ----------------------------------------------------------------------------------- scenarios
    def create_scenario(self, run_id: str, req: ScenarioCreate) -> ScenarioDetail:
        eng = self.engine(run_id, req.config, req.incident_id)
        try:
            eng.resolve(req.interventions, req.allow_hypothetical)  # validates range / safety / combinations now
        except InterventionError as exc:
            raise self._bad(exc) from exc
        record = self.causal._record(run_id)
        sid = self.storage.new_intervention_id("scn")
        created = _now()
        payload = req.model_dump(mode="json")
        self.storage.write_intervention(sid, {"scenario_id": sid, "causal_run_id": run_id, "dataset_id": record.dataset_id,
                                              "created_at": created.isoformat(), **payload})
        with self.session_factory.begin() as session:
            session.add(InterventionScenario(id=sid, dataset_id=record.dataset_id, causal_run_id=run_id, name=req.name,
                                             incident_id=req.incident_id, created_at=created))
        return self.get_scenario(sid)

    def _scenario_data(self, scenario_id: str) -> dict[str, Any]:
        if not scenario_id.startswith("scn_"):
            raise NotFoundError(f"Scenario '{scenario_id}' was not found.")
        with self.session_factory() as session:
            if session.get(InterventionScenario, scenario_id) is None:
                raise NotFoundError(f"Scenario '{scenario_id}' was not found.")
        return self.storage.read_intervention(scenario_id)

    def get_scenario(self, scenario_id: str) -> ScenarioDetail:
        d = self._scenario_data(scenario_id)
        return ScenarioDetail(scenario_id=d["scenario_id"], causal_run_id=d["causal_run_id"], dataset_id=d["dataset_id"], name=d["name"],
                              description=d.get("description"), incident_id=d.get("incident_id"), interventions=d["interventions"],
                              allow_hypothetical=d["allow_hypothetical"], created_at=d["created_at"], config=d["config"])

    def list_scenarios(self, run_id: str) -> ScenarioList:
        self.causal._record(run_id)
        with self.session_factory() as session:
            ids = [r.id for r in session.scalars(select(InterventionScenario).where(InterventionScenario.causal_run_id == run_id)
                                                 .order_by(InterventionScenario.created_at.desc()))]
        return ScenarioList(items=[ScenarioOut(**self.get_scenario(i).model_dump(exclude={"config"})) for i in ids])

    # ------------------------------------------------------------------------------------- what-if
    def what_if(self, scenario_id: str, req: WhatIfRequest) -> WhatIfResult:
        d = self._scenario_data(scenario_id)
        cfg = FullConfig.model_validate(d["config"])
        if req.horizon_steps:
            cfg.simulation.horizon_steps = req.horizon_steps
        eng = self.engine(d["causal_run_id"], cfg, d.get("incident_id"))
        specs = [InterventionSpec.model_validate(s) for s in d["interventions"]]
        base = eng.outcome("no_intervention", "baseline", eng.baseline())
        try:
            resolved = eng.resolve(specs, d["allow_hypothetical"])
        except InterventionError as exc:
            raise self._bad(exc) from exc
        outcome = eng.outcome(d["name"], "scenario", eng.evaluate(resolved, ensemble=req.ensemble))
        expl = explain_scenario(eng, outcome, base)
        sim_id, created = self._save(d["causal_run_id"], d["dataset_id"], "whatif", scenario_id,
                                     {"baseline": base.model_dump(mode="json"), "outcome": outcome.model_dump(mode="json"),
                                      "explanation": expl.model_dump(mode="json")},
                                     f"{d['name']}: target {'met' if outcome.target_met else 'not met'}, cost {outcome.cost.total:g}")
        return WhatIfResult(simulation_id=sim_id, scenario_id=scenario_id, created_at=created, baseline=base, outcome=outcome, explanation=expl)

    # ----------------------------------------------------------------------------------- compare
    def compare(self, run_id: str, req: CompareRequest) -> ComparisonResult:
        record = self.causal._record(run_id)
        eng = self.engine(run_id, req.config, req.incident_id)
        named: list[tuple[str, list[InterventionSpec]]] = [(s.name, s.interventions) for s in req.scenarios]
        for sid in req.saved_scenario_ids:
            d = self._scenario_data(sid)
            if d["causal_run_id"] != run_id:
                raise BadRequestError(f"Scenario '{sid}' belongs to a different causal run.")
            named.append((d["name"], [InterventionSpec.model_validate(s) for s in d["interventions"]]))
        if not named and not req.include_optimized:
            raise BadRequestError("Give at least one scenario (or include_optimized) to compare.")
        names = [n for n, _ in named]
        if len(set(names)) != len(names):
            raise BadRequestError("Scenario names must be unique.", issues=[{"code": "duplicate_name", "message": "Duplicate scenario names."}])
        base = eng.outcome("no_intervention", "baseline", eng.baseline())
        outcomes: list[ScenarioOutcome] = [base]
        skipped: list[dict[str, Any]] = []
        valid: list[tuple[str, list[InterventionSpec]]] = []
        for name, specs in named:
            try:
                r = eng.resolve(specs, req.allow_hypothetical)
            except InterventionError as exc:
                skipped.append({"name": name, "reason": str(exc), "issues": exc.issues})
                continue
            outcomes.append(eng.outcome(name, "scenario", eng.evaluate(r, ensemble=True)))
            valid.append((name, specs))
        kinds = {base.name: "baseline", **{n: "scenario" for n, _ in valid}}
        if req.include_combined and len(valid) >= 2:
            merged: dict[str, InterventionSpec] = {}
            conflict = None
            for _, specs in valid:
                for s in specs:
                    if s.variable in merged and merged[s.variable] != s:
                        conflict = s.variable
                    merged.setdefault(s.variable, s)
            if conflict:
                skipped.append({"name": "combined", "reason": f"Scenarios propose different values for {conflict}; cannot combine.",
                                "issues": [{"code": "conflicting_values", "variable": conflict}]})
            else:
                try:
                    r = eng.resolve(list(merged.values()), req.allow_hypothetical)
                    outcomes.append(eng.outcome("combined", "combined", eng.evaluate(r, ensemble=True)))
                    kinds["combined"] = "combined"
                except InterventionError as exc:
                    skipped.append({"name": "combined", "reason": str(exc), "issues": exc.issues})
        opt = None
        if req.include_optimized:
            opt = optimize(eng)
            if opt.selected is not None and opt.status != "no_intervention_needed":
                outcomes.append(opt.selected)
                kinds["optimized"] = "optimized"
            else:
                skipped.append({"name": "optimized", "reason": f"Optimizer status: {opt.status}.", "issues": opt.infeasibility})
        kinds["optimized"] = "optimized"
        rows = [self._row(o, kinds.get(o.name, "scenario"), eng) for o in outcomes]
        ok = [r for r in rows if r.kind != "baseline" and r.target_met and r.safety_ok and (r.target_probability or 0) >= req.config.target.min_target_probability]
        best = min(ok, key=lambda r: r.objective).name if ok else None
        expls = {o.name: explain_scenario(eng, o, base) for o in outcomes if o.kind != "baseline"}
        if opt is not None and opt.selected is not None:
            expls["optimized"] = explain_optimization(eng, opt)
        sim_id, created = self._save(run_id, record.dataset_id, "comparison", None,
                                     {"rows": [r.model_dump(mode="json") for r in rows], "outcomes": [o.model_dump(mode="json") for o in outcomes],
                                      "skipped": skipped, "best": best, "explanations": {k: v.model_dump(mode="json") for k, v in expls.items()}},
                                     f"{len(rows) - 1} option(s) compared; best: {best or 'none meets the target safely'}")
        return ComparisonResult(simulation_id=sim_id, causal_run_id=run_id, created_at=created, rows=rows, outcomes=outcomes,
                                skipped=skipped, explanations=expls, best=best)

    @staticmethod
    def _row(o: ScenarioOutcome, kind: str, eng: InterventionEngine) -> ComparisonRow:
        return ComparisonRow(
            name=o.name, kind=kind, interventions=[f"{i.variable} {i.current_value:g}->{i.proposed_value:g}" for i in o.interventions],  # type: ignore[arg-type]
            target_met=o.target_met, target_probability=o.target_probability,
            worst_target_z_now=max((t.z_now_observed for t in o.targets), default=0.0),
            worst_target_z_end=max((t.z_end for t in o.targets), default=0.0), cost=o.cost.total, disruption=o.disruption,
            residual_risk=o.residual_risk, objective=o.objective, safety_ok=o.safety.ok, confidence=o.confidence.level,
            extrapolation_flag=o.extrapolation_flag)

    # --------------------------------------------------------------------------------- optimize
    def optimize(self, run_id: str, req: OptimizeRequest) -> OptimizationOut:
        record = self.causal._record(run_id)
        eng = self.engine(run_id, req.config, req.incident_id)
        try:
            result = optimize(eng)
        except InterventionError as exc:
            raise self._bad(exc) from exc
        expl = explain_optimization(eng, result)
        sel = result.selected
        summary = (f"{result.status}: " + (", ".join(f"{i.variable} {i.current_value:g}->{i.proposed_value:g}" for i in sel.interventions)
                                           if sel and sel.interventions else "no intervention"))
        sim_id, created = self._save(run_id, record.dataset_id, "optimization", None,
                                     {"result": result.model_dump(mode="json"), "explanation": expl.model_dump(mode="json")}, summary,
                                     status=result.status)
        return OptimizationOut(simulation_id=sim_id, causal_run_id=run_id, created_at=created, result=result, explanation=expl)

    # ------------------------------------------------------------------------------- persistence
    def _save(self, run_id: str, dataset_id: str, kind: str, scenario_id: str | None, result: dict[str, Any], summary: str,
              status: str = "completed") -> tuple[str, datetime]:
        sim_id = self.storage.new_intervention_id("sim")
        created = _now()
        self.storage.write_intervention(sim_id, {"simulation_id": sim_id, "kind": kind, "causal_run_id": run_id, "scenario_id": scenario_id,
                                                 "created_at": created.isoformat(), "result": result})
        with self.session_factory.begin() as session:
            session.add(SimulationRecord(id=sim_id, dataset_id=dataset_id, causal_run_id=run_id, scenario_id=scenario_id, kind=kind,
                                         status=status, summary=summary[:500], created_at=created))
        return sim_id, created

    @staticmethod
    def _sim_out(r: SimulationRecord) -> SimulationOut:
        return SimulationOut(simulation_id=r.id, kind=r.kind, status=r.status, causal_run_id=r.causal_run_id,  # type: ignore[arg-type]
                             scenario_id=r.scenario_id, summary=r.summary, created_at=r.created_at)

    def _sim_record(self, sim_id: str) -> SimulationRecord:
        self.storage.intervention_path(sim_id)  # validates id format
        if not sim_id.startswith("sim_"):
            raise NotFoundError(f"Simulation '{sim_id}' was not found.")
        with self.session_factory() as session:
            r = session.get(SimulationRecord, sim_id)
            if r is None:
                raise NotFoundError(f"Simulation '{sim_id}' was not found.")
            session.expunge(r)
            return r

    def history(self, run_id: str, *, kind: str | None, limit: int, offset: int) -> SimulationList:
        self.causal._record(run_id)
        if kind is not None and kind not in KINDS:
            raise BadRequestError(f"Unknown kind '{kind}'. Use one of {list(KINDS)}.")
        q = select(SimulationRecord).where(SimulationRecord.causal_run_id == run_id)
        if kind:
            q = q.where(SimulationRecord.kind == kind)
        with self.session_factory() as session:
            total = session.scalar(select(func.count()).select_from(q.subquery())) or 0
            rows = session.scalars(q.order_by(SimulationRecord.created_at.desc(), SimulationRecord.id).limit(limit).offset(offset)).all()
            return SimulationList(total=total, limit=limit, offset=offset, items=[self._sim_out(r) for r in rows])

    def get_simulation(self, sim_id: str) -> SimulationDetail:
        r = self._sim_record(sim_id)
        data = self.storage.read_intervention(sim_id)
        return SimulationDetail(**self._sim_out(r).model_dump(), result=data["result"])

    def explanation(self, sim_id: str) -> ExplanationOut:
        r = self._sim_record(sim_id)
        res = self.storage.read_intervention(sim_id)["result"]
        if r.kind == "comparison":
            ex = {k: Explanation.model_validate(v) for k, v in res["explanations"].items()}
            main = ex.get(res["best"] or "") or ex.get("optimized") or next(iter(ex.values()), None)
            if main is None:
                raise NotFoundError("This comparison has no explanation (no option was simulated).")
            return ExplanationOut(simulation_id=sim_id, kind=r.kind, explanation=main, explanations=ex)
        return ExplanationOut(simulation_id=sim_id, kind=r.kind, explanation=Explanation.model_validate(res["explanation"]))
