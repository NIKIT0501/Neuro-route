"""Variable catalogue for the synthetic industrial manufacturing system.

Roles follow docs/database_schema.md: kpi | controllable | exogenous | internal.
`plausible_min/max` are wide physical limits used only to flag impossible
readings (e.g. negative RPM); they are deliberately wider than fault values so
genuine failures are never treated as invalid data.
"""

from dataclasses import dataclass

TIMESTAMP_COLUMN = "timestamp"

# Latent fault nodes (never observed; used for ground truth and labels only).
FAULT_COOLING = "fault_cooling"
FAULT_PRESSURE = "fault_pressure"
FAULT_BEARING = "fault_bearing"
FAULT_SENSOR = "fault_sensor"
FAULT_NODES = (FAULT_COOLING, FAULT_PRESSURE, FAULT_BEARING, FAULT_SENSOR)


@dataclass(frozen=True)
class VariableSpec:
    name: str
    unit: str
    role: str
    component: str
    description: str
    plausible_min: float
    plausible_max: float
    nominal: float
    action_cost: float | None = None


INDUSTRIAL_VARIABLES: tuple[VariableSpec, ...] = (
    VariableSpec("load_setpoint_pct", "%", "controllable", "production_line",
                 "Commanded production load", 0, 100, 65, 1.0),
    VariableSpec("ambient_temp_c", "°C", "exogenous", "environment",
                 "Ambient air temperature", -10, 60, 27),
    VariableSpec("motor_rpm", "rpm", "internal", "motor",
                 "Motor shaft speed", 0, 2200, 1100),
    VariableSpec("coolant_flow_lpm", "L/min", "controllable", "cooling_system",
                 "Coolant flow rate", 0, 80, 40, 2.0),
    VariableSpec("coolant_temp_c", "°C", "internal", "cooling_system",
                 "Coolant temperature", 0, 100, 30),
    VariableSpec("motor_temp_c", "°C", "internal", "motor",
                 "Motor winding temperature (temperature sensor)", 0, 150, 70),
    VariableSpec("motor_vibration_mm_s", "mm/s", "internal", "motor",
                 "Motor vibration RMS velocity (vibration sensor)", 0, 30, 1.8),
    VariableSpec("hydraulic_pressure_bar", "bar", "controllable", "hydraulic_pump",
                 "Hydraulic line pressure (pressure sensor)", 0, 250, 150, 3.0),
    VariableSpec("conveyor_speed_mps", "m/s", "internal", "conveyor_belt",
                 "Conveyor belt speed", 0, 3, 1.5),
    VariableSpec("power_kw", "kW", "internal", "motor",
                 "Electrical power consumption (power monitor)", 0, 60, 16.7),
    VariableSpec("production_output_upm", "units/min", "kpi", "conveyor_belt",
                 "Production output", 0, 80, 36),
)

METRIC_COLUMNS: tuple[str, ...] = tuple(v.name for v in INDUSTRIAL_VARIABLES)
VARIABLE_BY_NAME: dict[str, VariableSpec] = {v.name: v for v in INDUSTRIAL_VARIABLES}


def specs_for_columns(columns: list[str] | tuple[str, ...]) -> list[VariableSpec]:
    """Known columns get their catalogue spec; unknown columns get a generic one."""
    specs: list[VariableSpec] = []
    for name in columns:
        if name in VARIABLE_BY_NAME:
            specs.append(VARIABLE_BY_NAME[name])
        else:
            specs.append(
                VariableSpec(name, "", "internal", "unknown", "Uploaded variable",
                             float("-inf"), float("inf"), float("nan"))
            )
    return specs
