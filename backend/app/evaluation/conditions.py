"""Evaluation conditions: how a clean synthetic run is degraded, with the injected ground truth kept for scoring.

Every condition is deterministic given (seed, condition). Nothing here is visible to the engines under test.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import GeneratedDataset, generate

PLANT_INPUTS = ("load_setpoint_pct", "ambient_temp_c")
CONDITIONS = ("base", "noise_high", "missing_10pct", "sensor_faults", "ambient_shift")
DESCRIPTIONS = {
    "base": "Default generator settings (0.4% missing, 0.1% spikes).",
    "noise_high": "Extra Gaussian noise added to every non-input sensor, sd = the sensor's own robust one-step noise level "
                  "(roughly doubles the short-term noise variance). Ground truth and true states untouched.",
    "missing_10pct": "10% of values missing at random plus longer gaps (3, 5, 10, 30 steps).",
    "sensor_faults": "10 injected sensor faults in normal periods (2 each: frozen, spike, drift, bias, disconnect) on non-input sensors.",
    "ambient_shift": "Sudden persistent +6 C shift of the true ambient temperature half-way through the series (distribution shift).",
}
KINDS = ("frozen", "spike", "drift", "bias", "disconnect")


@dataclass
class Injection:
    variable: str
    kind: str
    start: pd.Timestamp
    end: pd.Timestamp


@dataclass
class Prepared:
    data: GeneratedDataset
    raw: pd.DataFrame
    condition: str
    injections: list[Injection] = field(default_factory=list)


def prepare(seed: int, n_steps: int, condition: str) -> Prepared:
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition {condition}")
    kw: dict = {}
    if condition == "missing_10pct":
        kw = {"missing_rate": 0.10, "gap_lengths": (3, 5, 10, 30)}
    if condition == "ambient_shift":
        kw = {"ambient_shift_c": 6.0, "ambient_shift_at": 0.5}
    data = generate(GeneratorConfig(seed=seed, n_steps=n_steps, **kw))
    raw = data.metrics_raw.copy()
    rng = np.random.default_rng([seed, 9091, CONDITIONS.index(condition)])
    inj: list[Injection] = []
    sensors = [c for c in raw.columns if c != "timestamp" and c not in PLANT_INPUTS]
    if condition == "noise_high":
        for c in sensors:
            d = raw[c].astype(float).diff().dropna()
            sd = 1.4826 * float(np.nanmedian(np.abs(d - np.nanmedian(d)))) / np.sqrt(2.0)
            raw[c] = raw[c].astype(float) + rng.normal(0.0, sd, len(raw))
    if condition == "sensor_faults":
        inj = _inject(raw, data, sensors, rng)
    return Prepared(data, raw, condition, inj)


def _inject(raw: pd.DataFrame, data: GeneratedDataset, sensors: list[str], rng: np.random.Generator) -> list[Injection]:
    lab = data.labels
    ts = pd.DatetimeIndex(pd.to_datetime(lab["timestamp"]))
    normal = (lab["scenario"].astype(str).to_numpy() == "normal") & ~lab["is_abnormal"].astype(bool).to_numpy()
    n = len(lab)
    # window must be clear of any fault / maintenance / transition by a 200-row margin on both sides
    clear = np.convolve((~normal).astype(float), np.ones(401), mode="same") == 0
    clear[: int(0.15 * n)] = False  # keep the training region free of injected faults
    clear[n - 300:] = False  # the window and its margin must fit inside the series
    candidates = np.flatnonzero(clear)
    rts = pd.DatetimeIndex(pd.to_datetime(raw["timestamp"]))
    kinds = [k for k in KINDS for _ in range(2)]
    rng.shuffle(kinds)
    out: list[Injection] = []
    used: list[int] = []
    for k, kind in enumerate(kinds):
        for _ in range(200):
            s = int(rng.choice(candidates))
            if all(abs(s - u) > 500 for u in used):
                break
        else:
            continue
        used.append(s)
        var = sensors[(k + int(rng.integers(0, len(sensors)))) % len(sensors)]
        sd = float(np.nanstd(raw.loc[rts.isin(ts[normal]), var].astype(float)))
        length = {"frozen": 40, "spike": 1, "drift": 120, "bias": 100, "disconnect": 30}[kind]
        e = min(s + length - 1, n - 1)
        sel = np.asarray((rts >= ts[s]) & (rts <= ts[e]))
        col = raw[var].astype(float).to_numpy().copy()
        idx = np.flatnonzero(sel)
        if kind == "frozen":
            col[idx] = col[idx[0]]
        elif kind == "spike":
            col[idx] = col[idx] + 15.0 * sd
        elif kind == "drift":
            col[idx] = col[idx] + 4.0 * sd * np.minimum(np.arange(len(idx)) / 80.0, 1.0)
        elif kind == "bias":
            col[idx] = col[idx] + 3.0 * sd
        else:
            col[idx] = np.nan
        raw[var] = col
        out.append(Injection(var, kind, ts[s], ts[e]))
    return out
