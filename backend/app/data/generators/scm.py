"""Structural causal model (SCM) of the industrial system.

This table is the single source of truth: the generator simulates from it and
the ground-truth graph is exported from it, so the two cannot drift apart.

Discrete-time dynamics for each non-exogenous variable x:

    x[t] = ar * x[t-1] + (1 - ar) * drive[t] + process_noise
    drive[t] = intercept + sum(coef * parent[t - lag]) + sum(coef * fault_severity[t])

All physical lags are in *sampling steps* (60 s by default). Measurement noise
is added afterwards; sensor faults act only in the measurement layer.
"""

from dataclasses import dataclass

from app.data.variables import (
    FAULT_BEARING,
    FAULT_COOLING,
    FAULT_PRESSURE,
    FAULT_SENSOR,
)

EXOGENOUS = ("load_setpoint_pct", "ambient_temp_c")
BURN_IN_STEPS = 60  # discarded warm-up so the first kept row is in steady state
BEARING_COOLING_INTERACTION = 0.5  # overheating accelerates bearing wear


@dataclass(frozen=True)
class Parent:
    name: str
    lag: int
    coef: float


@dataclass(frozen=True)
class FaultEffect:
    fault: str
    coef: float  # steady-state shift at severity 1.0
    kind: str = "physical"  # "physical" | "measurement"


@dataclass(frozen=True)
class Equation:
    target: str
    intercept: float
    parents: tuple[Parent, ...]
    fault_effects: tuple[FaultEffect, ...]
    ar: float
    process_sd: float
    measurement_sd: float


EQUATIONS: tuple[Equation, ...] = (
    Equation("motor_rpm", 0.0,
             (Parent("load_setpoint_pct", 1, 17.0),), (), 0.5, 5.0, 4.0),
    Equation("coolant_flow_lpm", 40.0,
             (), (FaultEffect(FAULT_COOLING, -30.0),), 0.7, 0.35, 0.3),
    Equation("coolant_temp_c", 36.5,
             (Parent("ambient_temp_c", 1, 0.5), Parent("coolant_flow_lpm", 1, -0.5)),
             (), 0.6, 0.12, 0.15),
    Equation("motor_temp_c", 14.8,
             (Parent("coolant_temp_c", 2, 1.4), Parent("motor_rpm", 1, 0.012)),
             (FaultEffect(FAULT_BEARING, 9.0),
              FaultEffect(FAULT_SENSOR, 27.0, "measurement")),
             0.6, 0.2, 0.3),
    Equation("motor_vibration_mm_s", 0.0,
             (Parent("motor_rpm", 1, 0.00165),),
             (FaultEffect(FAULT_BEARING, 3.5),), 0.5, 0.04, 0.06),
    Equation("hydraulic_pressure_bar", -4.0,
             (Parent("motor_rpm", 1, 0.14),),
             (FaultEffect(FAULT_PRESSURE, -60.0),), 0.6, 0.6, 0.8),
    Equation("conveyor_speed_mps", 0.0,
             (Parent("hydraulic_pressure_bar", 1, 0.01),), (), 0.5, 0.008, 0.01),
    Equation("power_kw", 0.0,
             (Parent("motor_rpm", 1, 0.0138), Parent("motor_vibration_mm_s", 1, 0.8)),
             (), 0.5, 0.12, 0.15),
    Equation("production_output_upm", 0.0,
             (Parent("conveyor_speed_mps", 1, 24.0),), (), 0.5, 0.25, 0.3),
)

EQUATION_BY_TARGET: dict[str, Equation] = {e.target: e for e in EQUATIONS}
