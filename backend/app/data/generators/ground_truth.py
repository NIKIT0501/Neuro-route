"""Ground-truth causal graph and episode metadata exported from the SCM."""

from typing import Any

import pandas as pd

from app.data.generators.faults import ScenarioEpisode
from app.data.generators.scm import BEARING_COOLING_INTERACTION, EQUATIONS, EXOGENOUS
from app.data.variables import (
    FAULT_BEARING,
    FAULT_COOLING,
    FAULT_NODES,
    FAULT_PRESSURE,
    FAULT_SENSOR,
    INDUSTRIAL_VARIABLES,
)

RECOMMENDED_FIX = {
    FAULT_COOLING: "Restore cooling capacity (service coolant pump / heat exchanger).",
    FAULT_PRESSURE: "Repair hydraulic leak or replace pump seals.",
    FAULT_BEARING: "Replace the motor bearing.",
    FAULT_SENSOR: "Recalibrate or replace the motor temperature sensor.",
}

SIMPLIFICATIONS = [
    "Linear additive dynamics with Gaussian noise; no feedback loops (all edges point forward in time).",
    "Motor heat is not fed back into coolant temperature (kept acyclic for evaluation).",
    "Sensor faults corrupt only the measured value; the physical process is unaffected.",
    "Maintenance shutdown is an intervention do(load_setpoint_pct = 0) for 30 steps.",
    "Lags are in sampling steps; they correspond to seconds only at the default 60 s sampling.",
]


def build_edges() -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    for eq in EQUATIONS:
        for p in eq.parents:
            edges.append({
                "source": p.name, "target": eq.target, "lag": p.lag,
                "coefficient": p.coef, "effective_coefficient": round((1 - eq.ar) * p.coef, 6),
                "sign": "+" if p.coef > 0 else "-", "type": "physical",
                "description": f"{p.name} influences {eq.target} (lag {p.lag})",
            })
        for fe in eq.fault_effects:
            edges.append({
                "source": fe.fault, "target": eq.target, "lag": 0,
                "coefficient": fe.coef, "effective_coefficient": fe.coef,
                "sign": "+" if fe.coef > 0 else "-", "type": fe.kind,
                "description": f"{fe.fault} shifts {eq.target} by {fe.coef} at severity 1",
            })
    edges.append({
        "source": FAULT_COOLING, "target": FAULT_BEARING, "lag": 0,
        "coefficient": BEARING_COOLING_INTERACTION,
        "effective_coefficient": BEARING_COOLING_INTERACTION, "sign": "+",
        "type": "interaction",
        "description": "Overheating from cooling loss accelerates bearing wear.",
    })
    return edges


def downstream(edges: list[dict[str, Any]], fault: str) -> dict[str, list[str]]:
    """Variables affected by a fault.

    Measurement edges mark a variable as *affected* but stop propagation, because
    a sensor error does not change the physical process.
    """
    direct = [e for e in edges if e["source"] == fault]
    affected: set[str] = set()
    physical: set[str] = set()
    frontier: list[tuple[str, bool]] = []
    for e in direct:
        if e["type"] == "interaction":
            continue
        affected.add(e["target"])
        if e["type"] != "measurement":
            physical.add(e["target"])
            frontier.append((e["target"], True))
    while frontier:
        node, _ = frontier.pop()
        for e in edges:
            if e["source"] == node and e["target"] not in affected and e["source"] not in FAULT_NODES:
                affected.add(e["target"])
                physical.add(e["target"])
                frontier.append((e["target"], True))
    return {"affected": sorted(affected), "physical": sorted(physical)}


def build_ground_truth(
    schedule: list[ScenarioEpisode], timestamps: pd.DatetimeIndex, burn_in: int = 0
) -> dict[str, Any]:
    edges = build_edges()
    nodes: list[dict[str, Any]] = [
        {"name": v.name, "kind": "observed", "role": v.role, "unit": v.unit,
         "exogenous": v.name in EXOGENOUS}
        for v in INDUSTRIAL_VARIABLES
    ] + [{"name": f, "kind": "latent_fault", "role": "fault", "unit": "severity", "exogenous": True}
         for f in FAULT_NODES]

    def ts(step: int) -> str:
        return timestamps[min(max(step, 0), len(timestamps) - 1)].isoformat()

    episodes: list[dict[str, Any]] = []
    for ep in schedule:
        faults = []
        for spec in ep.faults:
            ds = downstream(edges, spec.fault)
            faults.append({
                "fault": spec.fault, "onset": ts(spec.start), "ramp_steps": spec.ramp,
                "peak_severity": spec.peak,
                "root_cause_node": spec.fault,
                "direct_effects": sorted(e["target"] for e in edges
                                         if e["source"] == spec.fault and e["type"] != "interaction"),
                "affected_variables": ds["affected"],
                "physically_affected_variables": ds["physical"],
                "recommended_fix": RECOMMENDED_FIX[spec.fault],
            })
        episodes.append({
            "episode_id": ep.episode_id, "name": ep.name, "description": ep.description,
            "start": ts(ep.start), "maintenance_start": ts(ep.end),
            "maintenance_end": ts(ep.end + ep.maintenance_steps),
            "faults": faults,
        })
    return {"nodes": nodes, "edges": edges, "episodes": episodes,
            "simplifications": SIMPLIFICATIONS}
