"""Pydantic schemas of the intervention / what-if API."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.intervention.config import FullConfig
from app.intervention.explain import Explanation
from app.intervention.interventions import InterventionSpec
from app.intervention.optimizer import OptimizationResult
from app.intervention.results import ScenarioOutcome


class ScenarioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = Field(None, max_length=500)
    incident_id: str | None = Field(None, description="Incident to analyse; default: the most severe recent failure incident.")
    interventions: list[InterventionSpec] = Field(..., min_length=1, max_length=5)
    allow_hypothetical: bool = Field(False, description="Allow do() on non-actuator variables as a labelled hypothetical.")
    config: FullConfig = Field(default_factory=FullConfig)


class ScenarioOut(BaseModel):
    scenario_id: str
    causal_run_id: str
    dataset_id: str
    name: str
    description: str | None
    incident_id: str | None
    interventions: list[InterventionSpec]
    allow_hypothetical: bool
    created_at: datetime


class ScenarioDetail(ScenarioOut):
    config: FullConfig


class ScenarioList(BaseModel):
    items: list[ScenarioOut]


class WhatIfRequest(BaseModel):
    ensemble: bool = True
    horizon_steps: int | None = Field(None, ge=5, le=1000, description="Override the scenario's simulation horizon.")


class WhatIfResult(BaseModel):
    simulation_id: str
    scenario_id: str
    created_at: datetime
    baseline: ScenarioOutcome
    outcome: ScenarioOutcome
    explanation: Explanation


class CompareScenario(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    interventions: list[InterventionSpec] = Field(..., min_length=1, max_length=5)


class CompareRequest(BaseModel):
    incident_id: str | None = None
    scenarios: list[CompareScenario] = Field(default_factory=list, max_length=5)
    saved_scenario_ids: list[str] = Field(default_factory=list, max_length=5)
    include_combined: bool = True
    include_optimized: bool = True
    allow_hypothetical: bool = False
    config: FullConfig = Field(default_factory=FullConfig)


class ComparisonRow(BaseModel):
    name: str
    kind: Literal["baseline", "scenario", "combined", "optimized"]
    interventions: list[str]
    target_met: bool
    target_probability: float | None
    worst_target_z_now: float
    worst_target_z_end: float
    cost: float
    disruption: float
    residual_risk: float
    objective: float
    safety_ok: bool
    confidence: str
    extrapolation_flag: bool


class ComparisonResult(BaseModel):
    simulation_id: str
    causal_run_id: str
    created_at: datetime
    rows: list[ComparisonRow]
    outcomes: list[ScenarioOutcome]
    skipped: list[dict[str, Any]]
    explanations: dict[str, Explanation]
    best: str | None = Field(None, description="Lowest-objective option that meets the targets safely; null if none does.")


class OptimizeRequest(BaseModel):
    incident_id: str | None = None
    config: FullConfig = Field(default_factory=FullConfig)


class OptimizationOut(BaseModel):
    simulation_id: str
    causal_run_id: str
    created_at: datetime
    result: OptimizationResult
    explanation: Explanation


class SimulationOut(BaseModel):
    simulation_id: str
    kind: Literal["whatif", "comparison", "optimization"]
    status: str
    causal_run_id: str
    scenario_id: str | None
    summary: str
    created_at: datetime


class SimulationList(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[SimulationOut]


class SimulationDetail(SimulationOut):
    result: dict[str, Any]


class ExplanationOut(BaseModel):
    simulation_id: str
    kind: str
    explanation: Explanation
    explanations: dict[str, Explanation] | None = None
