"""Configuration for the intervention engine.

Every number here is a configurable, ILLUSTRATIVE assumption (operating ranges, safety limits, costs, weights).
None of them is real industrial data; they must be replaced by plant-specific values before any real use.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.data.variables import VARIABLE_BY_NAME

DEFAULT_OPERATING_RANGES: dict[str, tuple[float, float]] = {
    "load_setpoint_pct": (20.0, 100.0),
    "coolant_flow_lpm": (10.0, 70.0),
    "hydraulic_pressure_bar": (100.0, 200.0),
}


class IncompatibleRule(BaseModel):
    """Two simultaneous moves that must not be combined (direction is relative to the current value)."""

    a: str
    a_direction: Literal["increase", "decrease"]
    b: str
    b_direction: Literal["increase", "decrease"]
    reason: str


DEFAULT_INCOMPATIBLE = [
    IncompatibleRule(a="load_setpoint_pct", a_direction="increase", b="coolant_flow_lpm", b_direction="decrease",
                     reason="Raising load while cutting cooling would overheat the motor (illustrative rule)."),
]


class SafetyConfig(BaseModel):
    """Illustrative and configurable safety constraints."""

    operating_ranges: dict[str, tuple[float, float]] = Field(default_factory=lambda: dict(DEFAULT_OPERATING_RANGES))
    max_change_fraction: float = Field(0.6, gt=0, le=1, description="Largest single move, as a fraction of the allowed range.")
    predicted_limits: dict[str, tuple[float | None, float | None]] = Field(
        default_factory=lambda: {"motor_temp_c": (None, 95.0), "motor_vibration_mm_s": (None, 7.0),
                                 "coolant_temp_c": (None, 60.0), "hydraulic_pressure_bar": (60.0, 220.0)},
        description="Limits on PREDICTED values (min, max); None = unbounded. Illustrative, not manufacturer limits.")
    settle_steps: int = Field(20, ge=1, description="Final window in which the settled state must respect the limits.")
    incompatible: list[IncompatibleRule] = Field(default_factory=lambda: list(DEFAULT_INCOMPATIBLE))
    max_interventions: int = Field(3, ge=1, le=5, description="Hard cap on simultaneous interventions in a scenario.")
    illustrative: bool = Field(True, description="Always true unless the operator supplies plant-verified values.")

    @field_validator("operating_ranges")
    @classmethod
    def _ranges(cls, v: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
        for name, (lo, hi) in v.items():
            if not lo < hi:
                raise ValueError(f"Operating range of {name} must have min < max.")
        return v


class CostModel(BaseModel):
    """Synthetic effort points (NOT currency): fixed + unit_cost x (|change| / allowed range / span_unit)."""

    unit_cost: dict[str, float] = Field(default_factory=dict, description="Per-variable override; default from the variable catalogue.")
    fixed_cost: float = Field(1.0, ge=0, description="Effort points per intervention (setup / coordination).")
    span_unit: float = Field(0.1, gt=0, le=1, description="Cost is charged per this fraction of the allowed range.")
    cost_scale: float = Field(10.0, gt=0, description="Effort points that count as 1.0 in the objective.")
    label: str = "synthetic effort points (illustrative, not real cost data)"

    def unit(self, variable: str) -> float:
        if variable in self.unit_cost:
            return self.unit_cost[variable]
        spec = VARIABLE_BY_NAME.get(variable)
        return spec.action_cost if spec and spec.action_cost is not None else 1.0


class ObjectiveWeights(BaseModel):
    """J = cost_weight*cost/cost_scale + disruption_weight*disruption + risk_weight*residual_risk."""

    cost: float = Field(1.0, ge=0)
    disruption: float = Field(3.0, ge=0)
    risk: float = Field(5.0, ge=0)


class TargetSpec(BaseModel):
    """What 'recovered' means. z = Phase 3 context-conditioned residual z-score (alarm threshold is 4)."""

    variables: list[str] | None = Field(None, description="Default: the non-input variables anomalous in the incident.")
    z_target: float = Field(3.0, gt=0, description="Mean |z| over the settle window must be at most this.")
    z_saturation: float = Field(8.0, gt=0, description="|z| at which a variable's residual risk reaches 1.")
    bounds: dict[str, tuple[float | None, float | None]] = Field(
        default_factory=dict, description="Optional absolute bounds on the settled value of a variable.")
    settle_steps: int = Field(20, ge=1)
    min_target_probability: float = Field(0.8, ge=0, le=1, description="Share of ensemble models that must meet the target.")
    context: Literal["frozen", "follow"] = Field(
        "frozen", description="frozen: deviation is measured against what is normal for the operating conditions at the anchor, in the "
                              "direction of the observed failure (an anomaly cannot be 'cured' merely by moving the operating point); "
                              "follow: Phase 3 behaviour (expected values move with the simulated load).")
    alarm_z: float = Field(4.0, gt=0, description="Phase 3 alarm threshold; used to express severity as a ratio.")

    @model_validator(mode="after")
    def _sat(self) -> "TargetSpec":
        if self.z_saturation <= self.z_target:
            raise ValueError("z_saturation must exceed z_target.")
        return self


class SimulationConfig(BaseModel):
    horizon_steps: int = Field(120, ge=5, le=1000)
    ensemble_size: int = Field(30, ge=1, le=200)
    block_length: int = Field(100, ge=5)
    ridge: float = Field(1e-3, ge=0)
    seed: int = 42
    exogenous: Literal["hold_last", "baseline_mean"] = "hold_last"
    held_inputs: list[str] = Field(default_factory=lambda: ["load_setpoint_pct"],
                                   description="Operator-set inputs with no structural equation: held at their current value unless intervened on.")
    exogenous_window: int = Field(10, ge=1)
    offset_window: int = Field(20, ge=3, description="Recent rows used to estimate hidden mechanism shifts (fault offsets).")
    offset_tstat: float = Field(3.0, ge=0)
    offset_mode: Literal["fixed", "adaptive"] = Field(
        "adaptive", description="'fixed': Phase 5 behaviour (one window of `offset_window` rows). 'adaptive': try several windows, keep the "
        "shortest significant one (slow variables need long windows to expose a persistent shift) and carry the offset's "
        "standard error into the bootstrap ensemble.")
    offset_windows: list[int] = Field(default_factory=lambda: [20, 40, 80, 120, 200], description="Candidate windows (adaptive mode).")
    offset_tstat_adaptive: float = Field(3.3, ge=0, description="Threshold used with several windows (adjusted for the repeated test).")
    anchor_position: float = Field(0.75, ge=0, le=1, description="Where in the incident the 'now' of the simulation is placed.")
    anchor_at: str | None = Field(None, description="ISO timestamp of 'now'; overrides anchor_position. History only up to it is used.")
    fit_pad_steps: int = Field(30, ge=0)
    report_every: int = Field(5, ge=1)
    checkpoints: list[int] = Field(default_factory=lambda: [10, 30, 60, 120])
    extrapolation_limit: float = Field(1.0, gt=0, description="Design distance / 99th training percentile above which a result is flagged.")
    band: tuple[float, float] = (5.0, 95.0)


class OptimizerConfig(BaseModel):
    max_interventions: int = Field(2, ge=1, le=3)
    variables: list[str] | None = Field(None, description="Candidate actuators; default: all controllable variables.")
    grid_points: int = Field(41, ge=5, le=201)
    pair_grid: int = Field(7, ge=3, le=15)
    top_pairs: int = Field(3, ge=0, le=10)
    weights: ObjectiveWeights = Field(default_factory=ObjectiveWeights)
    consider_combinations: bool = True


class FullConfig(BaseModel):
    simulation: SimulationConfig = Field(default_factory=SimulationConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    cost: CostModel = Field(default_factory=CostModel)
    target: TargetSpec = Field(default_factory=TargetSpec)
    optimizer: OptimizerConfig = Field(default_factory=OptimizerConfig)
