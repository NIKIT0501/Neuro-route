"""Pydantic result models (also used verbatim by the API and the stored payloads)."""

from typing import Literal

from pydantic import BaseModel

from app.intervention.interventions import ResolvedIntervention

PROVENANCE_NOTE = {
    "observed": "measured sensor values from the data (up to the anchor time)",
    "model_estimated": "forecast of the fitted structural model with NO intervention (what likely happens if nothing is done)",
    "simulated_counterfactual": "what the model predicts WOULD happen under the intervention (do-operator); never observed",
}


class SeriesOut(BaseModel):
    variable: str
    unit: str | None
    provenance: Literal["model_estimated", "simulated_counterfactual"]
    observed_steps: list[int]
    observed: list[float]
    steps: list[int]
    central: list[float]
    lo: list[float] | None = None
    hi: list[float] | None = None


class TargetOutcome(BaseModel):
    variable: str
    z_now_observed: float
    z_end: float
    z_end_lo: float | None
    z_end_hi: float | None
    z_baseline_end: float
    severity_now: str
    severity_end: str
    met: bool
    met_probability: float | None
    checkpoints: dict[str, float]


class DownstreamImpact(BaseModel):
    variable: str
    unit: str | None
    baseline_end: float
    end: float
    delta: float
    delta_lo: float | None
    delta_hi: float | None
    delta_z: float
    edges_used: list[str]


class CostOut(BaseModel):
    total: float
    items: dict[str, float]
    label: str


class SafetyOut(BaseModel):
    ok: bool
    violations: list[dict]
    illustrative: bool = True


class ConfidenceOut(BaseModel):
    level: Literal["high", "medium", "low"]
    score: float
    basis: list[str]
    covers: str = "parameter uncertainty of the fitted equations only (bootstrap); not structural or hidden-confounder error"


class ScenarioOutcome(BaseModel):
    name: str
    kind: Literal["baseline", "scenario", "combined", "optimized"]
    provenance: Literal["model_estimated", "simulated_counterfactual"]
    interventions: list[ResolvedIntervention]
    series: dict[str, SeriesOut]
    targets: list[TargetOutcome]
    downstream: list[DownstreamImpact]
    cost: CostOut
    disruption: float
    disruption_note: str
    residual_risk: float
    residual_risk_lo: float | None
    residual_risk_hi: float | None
    objective: float
    objective_terms: dict[str, float]
    target_met: bool
    target_probability: float | None
    settle_step: int | None
    safety: SafetyOut
    extrapolation: dict[str, float]
    extrapolation_flag: bool
    confidence: ConfidenceOut
    edges_used: list[str]
    warnings: list[str] = []
