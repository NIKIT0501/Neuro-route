"""Failure scenarios: timing, severity profiles and maintenance windows."""

from dataclasses import dataclass, field

import numpy as np

from app.data.generators.scm import BEARING_COOLING_INTERACTION
from app.data.variables import (
    FAULT_BEARING,
    FAULT_COOLING,
    FAULT_NODES,
    FAULT_PRESSURE,
    FAULT_SENSOR,
)

MAINTENANCE_STEPS = 30
ABNORMAL_SEVERITY_THRESHOLD = 0.1  # label is_abnormal when any severity >= this

SCENARIO_NAMES = (
    "cooling_degradation",
    "hydraulic_pressure_loss",
    "bearing_degradation",
    "sensor_malfunction",
    "multi_fault",
    "preventive_maintenance",
)


@dataclass(frozen=True)
class FaultSpec:
    fault: str
    start: int  # step index (0 = first kept observation)
    ramp: int  # steps to reach peak severity
    peak: float  # 0..1


@dataclass(frozen=True)
class ScenarioEpisode:
    episode_id: int
    name: str
    description: str
    faults: tuple[FaultSpec, ...]
    end: int  # step where maintenance starts; faults drop to 0 here
    maintenance_steps: int = MAINTENANCE_STEPS

    @property
    def start(self) -> int:
        return min((f.start for f in self.faults), default=self.end)


@dataclass
class SimulationInputs:
    """Per-step arrays covering burn-in + observed period."""

    severity_base: dict[str, np.ndarray]
    severity_effective: dict[str, np.ndarray]
    maintenance_mask: np.ndarray
    episode_id: np.ndarray
    scenario: np.ndarray = field(default_factory=lambda: np.array([], dtype=object))


def default_schedule(n_steps: int, names: list[str] | None = None) -> list[ScenarioEpisode]:
    """Deterministic episode layout proportional to the series length."""
    selected = list(names) if names else list(SCENARIO_NAMES)
    unknown = sorted(set(selected) - set(SCENARIO_NAMES))
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}. Valid: {list(SCENARIO_NAMES)}")

    scale = min(1.0, n_steps / 10_000)

    def s(x: int) -> int:
        return max(10, int(x * scale))

    def at(fraction: float) -> int:
        return int(fraction * n_steps)

    t = {k: at(f) for k, f in [
        ("cooling_degradation", 0.07), ("hydraulic_pressure_loss", 0.24),
        ("bearing_degradation", 0.40), ("sensor_malfunction", 0.58),
        ("multi_fault", 0.72), ("preventive_maintenance", 0.93),
    ]}
    catalog: dict[str, tuple[str, tuple[FaultSpec, ...], int]] = {
        "cooling_degradation": (
            "Cooling system degradation raises coolant and motor temperature.",
            (FaultSpec(FAULT_COOLING, t["cooling_degradation"], s(250), 0.8),),
            t["cooling_degradation"] + s(500)),
        "hydraulic_pressure_loss": (
            "Hydraulic pressure loss slows the conveyor and cuts production.",
            (FaultSpec(FAULT_PRESSURE, t["hydraulic_pressure_loss"], s(150), 0.8),),
            t["hydraulic_pressure_loss"] + s(400)),
        "bearing_degradation": (
            "Bearing wear raises vibration and motor temperature.",
            (FaultSpec(FAULT_BEARING, t["bearing_degradation"], s(500), 0.9),),
            t["bearing_degradation"] + s(700)),
        "sensor_malfunction": (
            "Motor temperature sensor drifts high; the motor itself is healthy.",
            (FaultSpec(FAULT_SENSOR, t["sensor_malfunction"], s(100), 0.9),),
            t["sensor_malfunction"] + s(300)),
        "multi_fault": (
            "Cooling loss, bearing wear (accelerated by overheating) and a minor pressure leak overlap.",
            (FaultSpec(FAULT_COOLING, t["multi_fault"], s(250), 0.7),
             FaultSpec(FAULT_BEARING, t["multi_fault"] + s(200), s(500), 0.7),
             FaultSpec(FAULT_PRESSURE, t["multi_fault"] + s(450), s(150), 0.4)),
            t["multi_fault"] + s(1000)),
        "preventive_maintenance": (
            "Routine preventive maintenance shutdown (no fault present).",
            (), t["preventive_maintenance"]),
    }

    episodes: list[ScenarioEpisode] = []
    for name in SCENARIO_NAMES:
        if name not in selected:
            continue
        desc, faults, end = catalog[name]
        episodes.append(ScenarioEpisode(len(episodes) + 1, name, desc, faults, end))

    for ep in episodes:
        if ep.end + ep.maintenance_steps >= n_steps:
            raise ValueError(
                f"Scenario '{ep.name}' does not fit in n_steps={n_steps}; increase n_steps."
            )
    return episodes


def build_simulation_inputs(
    schedule: list[ScenarioEpisode], n_steps: int, burn_in: int
) -> SimulationInputs:
    n_total = n_steps + burn_in
    base = {f: np.zeros(n_total) for f in FAULT_NODES}
    maintenance = np.zeros(n_total, dtype=bool)
    episode_id = np.zeros(n_total, dtype=int)
    scenario = np.full(n_total, "normal", dtype=object)

    for ep in schedule:
        end = ep.end + burn_in
        for spec in ep.faults:
            start = spec.start + burn_in
            idx = np.arange(start, end)
            ramp = np.clip((idx - start + 1) / max(spec.ramp, 1), 0.0, 1.0)
            base[spec.fault][start:end] = np.maximum(
                base[spec.fault][start:end], spec.peak * ramp
            )
        window = slice(ep.start + burn_in, end)
        episode_id[window] = ep.episode_id
        scenario[window] = ep.name
        m = slice(end, end + ep.maintenance_steps)
        maintenance[m] = True
        episode_id[m] = ep.episode_id
        scenario[m] = "maintenance"

    effective = {k: v.copy() for k, v in base.items()}
    # Interaction: overheating from cooling loss accelerates bearing wear.
    effective[FAULT_BEARING] = np.clip(
        base[FAULT_BEARING] * (1.0 + BEARING_COOLING_INTERACTION * base[FAULT_COOLING]),
        0.0, 1.3,
    )
    return SimulationInputs(base, effective, maintenance, episode_id, scenario)
