"""Synthetic industrial manufacturing data generator.

`generate(config)` is deterministic: the same config (incl. seed) always yields
identical output. Independent random streams per component keep results stable
when one part of the model changes.
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.data.generators.config import GeneratorConfig
from app.data.generators.events import derive_events
from app.data.generators.faults import (
    ABNORMAL_SEVERITY_THRESHOLD,
    ScenarioEpisode,
    build_simulation_inputs,
    default_schedule,
)
from app.data.generators.ground_truth import build_ground_truth
from app.data.generators.quality_issues import inject_quality_issues
from app.data.generators.scm import BURN_IN_STEPS, EQUATIONS, EXOGENOUS
from app.data.variables import (
    FAULT_NODES,
    FAULT_SENSOR,
    METRIC_COLUMNS,
    TIMESTAMP_COLUMN,
    VARIABLE_BY_NAME,
)

GENERATOR_VERSION = "1.0"
_STREAMS = ["load", "ambient", "quality"] + [e.target for e in EQUATIONS] + [f"meas_{e.target}" for e in EQUATIONS] + ["meas_ambient"]
LABEL_COLUMNS = ["episode_id", "scenario", "is_abnormal"] + [f"{f}_severity" for f in FAULT_NODES]


@dataclass
class GeneratedDataset:
    metrics_raw: pd.DataFrame  # with injected quality issues; `timestamp` column
    events: pd.DataFrame
    labels: pd.DataFrame  # evaluation only; never used as a feature
    ground_truth: dict[str, Any]
    metadata: dict[str, Any]
    measured_clean: pd.DataFrame  # measured values before quality issues (timestamp index)
    true_states: pd.DataFrame  # noise-free physical states (timestamp index); for tests
    schedule: list[ScenarioEpisode] = field(default_factory=list)
    issues_log: dict[str, Any] = field(default_factory=dict)  # row-level, for tests


def _ar1(rng: np.random.Generator, n: int, rho: float, sd: float) -> np.ndarray:
    eps = rng.normal(0.0, sd, n)
    out = np.zeros(n)
    for t in range(1, n):
        out[t] = rho * out[t - 1] + eps[t]
    return out


def _exogenous(
    index: pd.DatetimeIndex, rng_load: np.random.Generator, rng_amb: np.random.Generator,
    ambient_shift: float = 0.0, shift_row: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    n = len(index)
    hours = index.hour.to_numpy() + index.minute.to_numpy() / 60.0
    day = (index.normalize() - index[0].normalize()).days.to_numpy()
    n_days = int(day.max()) + 1

    levels = np.array([72.0, 88.0, 58.0])  # three 8 h shifts
    shift = ((hours // 8) % 3).astype(int)
    target = levels[shift] + rng_load.normal(0, 4, n_days)[day]
    load = np.zeros(n)
    load[0] = target[0]
    for t in range(1, n):  # smooth shift changes instead of instant jumps
        load[t] = load[t - 1] + 0.1 * (target[t] - load[t - 1])
    load = np.clip(load + _ar1(rng_load, n, 0.98, 0.8), 20.0, 100.0)

    ambient = (27.0 + 5.0 * np.sin(2 * np.pi * (hours - 9.0) / 24.0)
               + rng_amb.normal(0, 1.5, n_days)[day] + _ar1(rng_amb, n, 0.97, 0.12))
    if ambient_shift:
        ambient = ambient + ambient_shift * (np.arange(n) >= shift_row)
    return load, ambient


def generate(config: GeneratorConfig | None = None) -> GeneratedDataset:
    cfg = config or GeneratorConfig()
    streams = dict(zip(_STREAMS, np.random.SeedSequence(cfg.seed).spawn(len(_STREAMS))))
    rng = {k: np.random.default_rng(v) for k, v in streams.items()}

    schedule = default_schedule(cfg.n_steps, cfg.scenarios)
    n_total = cfg.n_steps + BURN_IN_STEPS
    full_index = pd.date_range(
        cfg.start - pd.Timedelta(seconds=cfg.step_seconds * BURN_IN_STEPS),
        periods=n_total, freq=f"{cfg.step_seconds}s",
    )
    sim = build_simulation_inputs(schedule, cfg.n_steps, BURN_IN_STEPS)

    load_cmd, ambient = _exogenous(full_index, rng["load"], rng["ambient"], cfg.ambient_shift_c,
                                   BURN_IN_STEPS + int(cfg.ambient_shift_at * cfg.n_steps))
    load_cmd = np.where(sim.maintenance_mask, 0.0, load_cmd)  # do(load = 0) during maintenance

    # --- physical simulation (noise-free except process noise) -----------------
    state: dict[str, np.ndarray] = {"load_setpoint_pct": load_cmd, "ambient_temp_c": ambient}
    noise = {e.target: rng[e.target].normal(0.0, e.process_sd, n_total) for e in EQUATIONS}
    for eq in EQUATIONS:
        state[eq.target] = np.full(n_total, VARIABLE_BY_NAME[eq.target].nominal, dtype=float)
    for t in range(2, n_total):
        for eq in EQUATIONS:
            drive = eq.intercept
            for p in eq.parents:
                drive += p.coef * state[p.name][t - p.lag]
            for fe in eq.fault_effects:
                if fe.kind == "physical":
                    drive += fe.coef * sim.severity_effective[fe.fault][t]
            value = eq.ar * state[eq.target][t - 1] + (1 - eq.ar) * drive + noise[eq.target][t]
            state[eq.target][t] = max(value, VARIABLE_BY_NAME[eq.target].plausible_min)

    # --- measurement layer ------------------------------------------------------
    measured: dict[str, np.ndarray] = {
        "load_setpoint_pct": load_cmd.copy(),
        "ambient_temp_c": ambient + rng["meas_ambient"].normal(0.0, 0.2, n_total),
    }
    for eq in EQUATIONS:
        sensor_sev = sim.severity_effective[FAULT_SENSOR]
        noise_scale = 1.0
        bias = np.zeros(n_total)
        for fe in eq.fault_effects:
            if fe.kind == "measurement":
                bias = fe.coef * sensor_sev
                noise_scale = 1.0 + 2.0 * sensor_sev
        measured[eq.target] = (
            state[eq.target] + bias + rng[f"meas_{eq.target}"].normal(0.0, 1.0, n_total)
            * eq.measurement_sd * noise_scale
        )

    keep = slice(BURN_IN_STEPS, None)
    index = full_index[keep]
    index.name = TIMESTAMP_COLUMN

    def to_frame(data: dict[str, np.ndarray], decimals: int | None) -> pd.DataFrame:
        frame = pd.DataFrame({c: data[c][keep] for c in METRIC_COLUMNS}, index=index)
        return frame.round(decimals) if decimals is not None else frame

    measured_clean = to_frame(measured, 4)
    for col in measured_clean.columns:  # physical lower bounds apply to readings too
        measured_clean[col] = measured_clean[col].clip(lower=VARIABLE_BY_NAME[col].plausible_min)
    true_states = to_frame(state, None)

    # --- labels, events, ground truth ----------------------------------------
    sev_eff = {f: sim.severity_effective[f][keep] for f in FAULT_NODES}
    labels = pd.DataFrame({
        TIMESTAMP_COLUMN: index,
        "episode_id": sim.episode_id[keep],
        "scenario": sim.scenario[keep],
        "is_abnormal": np.any([sev_eff[f] >= ABNORMAL_SEVERITY_THRESHOLD for f in FAULT_NODES], axis=0),
        **{f"{f}_severity": sev_eff[f].round(4) for f in FAULT_NODES},
    })[[TIMESTAMP_COLUMN] + LABEL_COLUMNS]

    events = derive_events(measured_clean, schedule, sev_eff[FAULT_SENSOR])
    ground_truth = build_ground_truth(schedule, index)

    if cfg.inject_quality_issues:
        metrics_raw, issues_log = inject_quality_issues(measured_clean, cfg, rng["quality"])
    else:
        metrics_raw = measured_clean.reset_index()
        issues_log = {"spikes": [], "gaps": [], "missing_cells": 0, "duplicate_rows": 0}

    metadata = {
        "generator": "industrial_manufacturing", "generator_version": GENERATOR_VERSION,
        "config": cfg.model_dump(mode="json"),
        "n_observations": cfg.n_steps, "n_raw_rows": int(len(metrics_raw)),
        "variables": list(METRIC_COLUMNS),
        "scenarios": [
            {"episode_id": e.episode_id, "name": e.name,
             "start_step": e.start, "maintenance_start_step": e.end,
             "n_faults": len(e.faults)} for e in schedule
        ],
        "injected_quality_issues": {
            "spikes": len(issues_log["spikes"]), "gaps": issues_log["gaps"],
            "missing_cells": issues_log["missing_cells"],
            "duplicate_rows": issues_log["duplicate_rows"],
        },
        "label_columns": LABEL_COLUMNS,
    }
    return GeneratedDataset(metrics_raw, events, labels, ground_truth, metadata,
                            measured_clean, true_states, schedule, issues_log)
