"""Leakage-safe feature engineering.

Every feature at time t uses only observations at times <= t (trailing windows
and positive shifts). Features never use labels. Originals stay untouched; all
engineered columns are added next to them in original units.

Component health indicators are simple, interpretable ratios against *design*
(nominal) values, not values learned from the data:
- health__cooling    = rolling mean coolant flow / nominal flow
- health__hydraulic  = rolling mean pressure / nominal pressure
- health__bearing    = 1 - (vibration / speed-expected vibration - 1) / 1.5, clipped to [0, 1]
- health__thermal    = (alarm limit - motor temp) / (alarm limit - nominal temp)
Indicators are NaN while the motor is stopped.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.data.variables import VARIABLE_BY_NAME

ALARM_TEMP_C = 85.0
VIBRATION_LIMIT_RATIO = 2.5
STOPPED_RPM_FRACTION = 0.3


@dataclass
class FeatureConfig:
    window: int = 10
    long_window: int = 60
    lags: tuple[int, ...] = (1, 2, 3)
    include_health: bool = True
    exclude: tuple[str, ...] = field(default_factory=tuple)


def _has(df: pd.DataFrame, *cols: str) -> bool:
    return all(c in df.columns for c in cols)


def feature_names(columns: list[str], cfg: FeatureConfig) -> list[str]:
    names: list[str] = []
    for c in columns:
        names += [f"{c}__roll_mean_{cfg.window}", f"{c}__roll_std_{cfg.window}",
                  f"{c}__ma_{cfg.long_window}", f"{c}__roc_1"]
        names += [f"{c}__lag_{k}" for k in cfg.lags]
    return names


def build_features(clean: pd.DataFrame, config: FeatureConfig | None = None) -> pd.DataFrame:
    """Return only the engineered columns, aligned to `clean`'s index."""
    cfg = config or FeatureConfig()
    cols = [c for c in clean.columns if c not in cfg.exclude]
    feats: dict[str, pd.Series] = {}
    w, lw = cfg.window, cfg.long_window
    for c in cols:
        x = clean[c]
        feats[f"{c}__roll_mean_{w}"] = x.rolling(w, min_periods=w).mean()
        feats[f"{c}__roll_std_{w}"] = x.rolling(w, min_periods=w).std()
        feats[f"{c}__ma_{lw}"] = x.rolling(lw, min_periods=lw).mean()
        feats[f"{c}__roc_1"] = x.diff(1)
        for k in cfg.lags:
            feats[f"{c}__lag_{k}"] = x.shift(k)
    out = pd.DataFrame(feats, index=clean.index)
    if cfg.include_health:
        out = pd.concat([out, _health_indicators(clean, w)], axis=1)
    return out


def _health_indicators(clean: pd.DataFrame, w: int) -> pd.DataFrame:
    nom = {k: v.nominal for k, v in VARIABLE_BY_NAME.items()}
    rm = lambda col: clean[col].rolling(w, min_periods=w).mean()  # noqa: E731
    running = (rm("motor_rpm") > STOPPED_RPM_FRACTION * nom["motor_rpm"]) if _has(clean, "motor_rpm") \
        else pd.Series(True, index=clean.index)
    out: dict[str, pd.Series] = {}
    if _has(clean, "coolant_flow_lpm"):
        out["health__cooling"] = (rm("coolant_flow_lpm") / nom["coolant_flow_lpm"]).clip(0, 1.5)
    if _has(clean, "hydraulic_pressure_bar"):
        out["health__hydraulic"] = (rm("hydraulic_pressure_bar") / nom["hydraulic_pressure_bar"]).clip(0, 1.5)
    if _has(clean, "motor_vibration_mm_s", "motor_rpm"):
        expected = nom["motor_vibration_mm_s"] * rm("motor_rpm") / nom["motor_rpm"]
        ratio = rm("motor_vibration_mm_s") / expected.replace(0, np.nan)
        out["health__bearing"] = (1 - (ratio - 1) / (VIBRATION_LIMIT_RATIO - 1)).clip(0, 1)
    if _has(clean, "motor_temp_c"):
        out["health__thermal"] = ((ALARM_TEMP_C - rm("motor_temp_c"))
                                  / (ALARM_TEMP_C - nom["motor_temp_c"])).clip(-1, 2)
    frame = pd.DataFrame(out, index=clean.index)
    return frame.where(running, np.nan)
