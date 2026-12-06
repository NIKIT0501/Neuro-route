"""Event log derived from the *measured* signals and the maintenance schedule.

Alarm events are threshold rules on measured data, like a real alarm system, so
a faulty sensor produces misleading alarms. Sensor-malfunction and maintenance
events come from diagnostics / work orders.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.data.generators.faults import ScenarioEpisode
from app.data.variables import FAULT_BEARING, FAULT_COOLING, FAULT_PRESSURE, FAULT_SENSOR

CONSECUTIVE_STEPS = 3
COOLDOWN_STEPS = 200
SENSOR_DIAGNOSTIC_DELAY = 20

EVENT_COLUMNS = ["event_id", "timestamp", "component", "event_type", "severity", "description"]


@dataclass(frozen=True)
class AlarmRule:
    event_type: str
    component: str
    column: str
    above: bool
    limit: float
    escalate: float  # beyond this the severity is raised
    unit: str
    text: str


ALARM_RULES = (
    AlarmRule("motor_overheating_warning", "motor", "motor_temp_c", True, 85.0, 95.0, "°C",
              "Motor temperature {v:.1f} °C exceeded the {limit:.0f} °C alarm limit"),
    AlarmRule("cooling_system_degradation", "cooling_system", "coolant_flow_lpm", False, 30.0, 20.0, "L/min",
              "Coolant flow {v:.1f} L/min fell below the {limit:.0f} L/min limit"),
    AlarmRule("pressure_drop", "hydraulic_pump", "hydraulic_pressure_bar", False, 120.0, 100.0, "bar",
              "Hydraulic pressure {v:.1f} bar fell below the {limit:.0f} bar limit"),
    AlarmRule("abnormal_vibration", "motor", "motor_vibration_mm_s", True, 4.0, 6.0, "mm/s",
              "Vibration {v:.2f} mm/s exceeded the {limit:.1f} mm/s limit"),
)

_FAULT_COMPONENT = {
    FAULT_COOLING: "cooling_system", FAULT_PRESSURE: "hydraulic_pump",
    FAULT_BEARING: "motor", FAULT_SENSOR: "temperature_sensor",
}


RUNNING_RPM = 330.0  # alarms are inhibited while the motor is effectively stopped
STARTUP_INHIBIT_STEPS = 15


def _alarm_events(measured: pd.DataFrame, rule: AlarmRule) -> list[dict]:
    values = measured[rule.column].to_numpy()
    # inhibit while stopped and during the 15 steps of start-up after a restart
    running = (pd.Series(measured["motor_rpm"].to_numpy() > RUNNING_RPM)
               .rolling(STARTUP_INHIBIT_STEPS).sum().to_numpy() == STARTUP_INHIBIT_STEPS)
    cond = (values > rule.limit if rule.above else values < rule.limit) & running
    run = pd.Series(cond).rolling(CONSECUTIVE_STEPS).sum().to_numpy() == CONSECUTIVE_STEPS
    events: list[dict] = []
    last = -COOLDOWN_STEPS
    for i in np.flatnonzero(run):
        if i - last < COOLDOWN_STEPS:
            continue
        last = int(i)
        v = float(values[i])
        escalated = v > rule.escalate if rule.above else v < rule.escalate
        events.append({
            "timestamp": measured.index[i], "component": rule.component,
            "event_type": rule.event_type, "severity": "critical" if escalated else "high",
            "description": rule.text.format(v=v, limit=rule.limit),
        })
    return events


def derive_events(
    measured: pd.DataFrame,
    schedule: list[ScenarioEpisode],
    sensor_severity: np.ndarray,
) -> pd.DataFrame:
    """`measured` is indexed by timestamp (observed period only)."""
    rows: list[dict] = []
    for rule in ALARM_RULES:
        rows.extend(_alarm_events(measured, rule))

    n = len(measured)

    def ts(step: int):
        return measured.index[min(max(step, 0), n - 1)]

    for ep in schedule:
        for spec in ep.faults:
            if spec.fault == FAULT_SENSOR:
                onset = int(np.argmax(sensor_severity >= 0.3))
                rows.append({
                    "timestamp": ts(onset + SENSOR_DIAGNOSTIC_DELAY), "component": "temperature_sensor",
                    "event_type": "sensor_malfunction", "severity": "medium",
                    "description": "Self-diagnostic: temperature sensor reading inconsistent with reference channels",
                })
        rows.append({
            "timestamp": ts(ep.end), "component": "motor", "event_type": "equipment_shutdown",
            "severity": "medium" if ep.faults else "low",
            "description": ("Planned shutdown for corrective maintenance" if ep.faults
                            else "Planned shutdown for preventive maintenance"),
        })
        fixed = sorted({_FAULT_COMPONENT[f.fault] for f in ep.faults}) or ["motor"]
        rows.append({
            "timestamp": ts(ep.end + ep.maintenance_steps), "component": fixed[0],
            "event_type": "maintenance_activity", "severity": "low",
            "description": ("Corrective maintenance completed: " if ep.faults else "Preventive maintenance completed: ")
                           + ", ".join(fixed),
        })

    events = pd.DataFrame(rows, columns=[c for c in EVENT_COLUMNS if c != "event_id"])
    events = events.sort_values(["timestamp", "event_type"], kind="stable").reset_index(drop=True)
    events.insert(0, "event_id", [f"evt_{i + 1:04d}" for i in range(len(events))])
    return events[EVENT_COLUMNS]
