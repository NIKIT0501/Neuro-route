"""Intervention definition, validation and resolution.

An intervention is a do() on one variable of the project's own catalogue. Only controllable variables (actuators) are
valid by default. Internal sensors may be used only as an explicitly labelled hypothetical; exogenous inputs and
latent fault nodes are rejected.
"""

from typing import Literal

from pydantic import BaseModel, Field

from app.data.variables import VARIABLE_BY_NAME
from app.intervention.config import CostModel, SafetyConfig
from app.intervention.model import Imposed


class InterventionError(ValueError):
    """Invalid or unsafe intervention. `issues` carries machine-readable reasons."""

    def __init__(self, message: str, issues: list[dict] | None = None) -> None:
        super().__init__(message)
        self.issues = issues or [{"code": "invalid_intervention", "message": message}]


class InterventionSpec(BaseModel):
    variable: str
    type: Literal["set", "delta", "scale"] = Field("set", description="set: absolute value; delta: add; scale: multiply the current value.")
    value: float
    start_step: int = Field(0, ge=0)
    ramp_steps: int = Field(0, ge=0, description="0 = immediate step change; otherwise a linear ramp.")


class ExpectedEffect(BaseModel):
    variable: str
    path: list[str]
    lags: list[int]
    sign: Literal["increase", "decrease"]


class ResolvedIntervention(BaseModel):
    variable: str
    unit: str | None
    role: str
    type: str
    current_value: float
    proposed_value: float
    change: float
    direction: Literal["increase", "decrease", "none"]
    allowed_range: tuple[float, float]
    start_step: int
    ramp_steps: int
    cost: float
    cost_label: str
    hypothetical: bool = False
    safety_constraints: list[str]
    expected_effects: list[ExpectedEffect] = []
    note: str | None = None


def role_of(variable: str) -> str | None:
    spec = VARIABLE_BY_NAME.get(variable)
    return spec.role if spec else None


def allowed_range(variable: str, safety: SafetyConfig) -> tuple[float, float]:
    if variable in safety.operating_ranges:
        return safety.operating_ranges[variable]
    spec = VARIABLE_BY_NAME[variable]
    return (spec.plausible_min, spec.plausible_max)


def intervention_cost(variable: str, change: float, safety: SafetyConfig, cost: CostModel) -> float:
    lo, hi = allowed_range(variable, safety)
    return cost.fixed_cost + cost.unit(variable) * (abs(change) / (hi - lo)) / cost.span_unit


def direction(change: float) -> str:
    return "increase" if change > 1e-9 else "decrease" if change < -1e-9 else "none"


def validate(specs: list[InterventionSpec], current: dict[str, float], model_variables: list[str], equation_variables: list[str],
             safety: SafetyConfig, cost: CostModel, allow_hypothetical: bool, max_interventions: int | None = None
             ) -> list[tuple[InterventionSpec, ResolvedIntervention, Imposed]]:
    """Validate a combination; raise InterventionError listing EVERY problem found."""
    issues: list[dict] = []
    if not specs:
        raise InterventionError("At least one intervention is required.", [{"code": "empty", "message": "No intervention given."}])
    limit = max_interventions or safety.max_interventions
    if len(specs) > limit:
        issues.append({"code": "too_many_interventions", "message": f"{len(specs)} interventions exceed the limit of {limit}."})
    seen: set[str] = set()
    resolved: list[tuple[InterventionSpec, ResolvedIntervention, Imposed]] = []
    for s in specs:
        v = s.variable
        if v in seen:
            issues.append({"code": "duplicate_variable", "variable": v, "message": f"{v} is targeted more than once."})
            continue
        seen.add(v)
        if v not in VARIABLE_BY_NAME or v not in model_variables:
            issues.append({"code": "unknown_variable", "variable": v,
                           "message": f"'{v}' is not a variable of this causal model. Available: {sorted(model_variables)}."})
            continue
        role = role_of(v)
        if role == "exogenous" or v not in equation_variables:
            issues.append({"code": "not_intervenable", "variable": v,
                           "message": f"{v} is an external plant input / has no structural equation; it cannot be intervened on."})
            continue
        hypothetical = role != "controllable"
        if hypothetical and not allow_hypothetical:
            issues.append({"code": "not_actuatable", "variable": v,
                           "message": f"{v} is a {role} variable, not an actuator. Set allow_hypothetical=true to simulate it as a "
                                      f"clearly-labelled hypothetical (it will never be recommended)."})
            continue
        cur = current[v]
        target = s.value if s.type == "set" else cur + s.value if s.type == "delta" else cur * s.value
        lo, hi = allowed_range(v, safety)
        if not (lo - 1e-9 <= target <= hi + 1e-9):
            issues.append({"code": "outside_operating_range", "variable": v, "proposed": round(target, 4), "range": [lo, hi],
                           "message": f"Proposed {v} = {target:.4g} is outside the allowed operating range [{lo:g}, {hi:g}]."})
            continue
        if not hypothetical and abs(target - cur) > safety.max_change_fraction * (hi - lo) + 1e-9:
            issues.append({"code": "change_too_large", "variable": v,
                           "message": f"Change of {abs(target - cur):.4g} exceeds the maximum allowed single move "
                                      f"({safety.max_change_fraction:.0%} of the range = {safety.max_change_fraction * (hi - lo):.4g})."})
            continue
        change = target - cur
        c = intervention_cost(v, change, safety, cost)
        spec = VARIABLE_BY_NAME[v]
        res = ResolvedIntervention(
            variable=v, unit=spec.unit, role=role or "unknown", type=s.type, current_value=round(cur, 4),
            proposed_value=round(target, 4), change=round(change, 4), direction=direction(change), allowed_range=(lo, hi),
            start_step=s.start_step, ramp_steps=s.ramp_steps, cost=round(c, 3), cost_label=cost.label, hypothetical=hypothetical,
            safety_constraints=[f"operating range [{lo:g}, {hi:g}] {spec.unit or ''}".strip(),
                                f"single move <= {safety.max_change_fraction:.0%} of range", "illustrative constraints"],
            note="Hypothetical: not an actuator; never recommended." if hypothetical else None)
        resolved.append((s, res, Imposed(v, cur, target, s.start_step, s.ramp_steps)))
    for rule in safety.incompatible:
        a = next((r for _, r, _ in resolved if r.variable == rule.a and r.direction == rule.a_direction), None)
        b = next((r for _, r, _ in resolved if r.variable == rule.b and r.direction == rule.b_direction), None)
        if a and b:
            issues.append({"code": "incompatible_combination", "variables": [rule.a, rule.b], "message": rule.reason})
    if issues:
        raise InterventionError("; ".join(i["message"] for i in issues[:3]) + (f" (+{len(issues) - 3} more)" if len(issues) > 3 else ""),
                                issues)
    return resolved
