"""Cleaning for metric and event tables.

Policy: repair data-quality defects, but never hide genuine failures.
- Duplicates and impossible values are removed/nullified.
- Outliers are *flagged* with a centered Hampel filter (robust median/MAD).
- Only isolated spikes (<= `max_spike_len` steps) are corrected; sustained
  deviations are real behaviour and stay untouched.
- Original units are preserved; scaling lives in `scaling.py`.
"""

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
import pandas as pd

from app.data.variables import TIMESTAMP_COLUMN, VariableSpec
from app.data.validation.validator import VALID_SEVERITIES

MAD_TO_SD = 1.4826


@dataclass
class CleaningConfig:
    fill_method: str = "ffill"  # "ffill" (no future data) | "interpolate"
    fill_limit: int = 5  # max consecutive steps to fill
    outlier_window: int = 15
    outlier_threshold: float = 6.0  # flag
    despike_threshold: float = 12.0  # auto-correct only isolated, extreme points
    despike: bool = True
    max_spike_len: int = 2
    regularize: bool = True


@dataclass
class CleaningReport:
    rows_in: int = 0
    rows_out: int = 0
    duplicate_timestamps_removed: int = 0
    rows_added_by_regularization: int = 0
    step_seconds: float | None = None
    invalid_values_nullified: dict[str, int] = field(default_factory=dict)
    missing_before_fill: int = 0
    missing_filled: int = 0
    missing_after_fill: dict[str, int] = field(default_factory=dict)
    outliers_flagged: dict[str, int] = field(default_factory=dict)
    spikes_corrected: dict[str, int] = field(default_factory=dict)


def to_typed_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Parse timestamps (UTC, tz-naive) and coerce value columns to float."""
    out = df.copy()
    ts = pd.to_datetime(out[TIMESTAMP_COLUMN], errors="coerce", utc=True).dt.tz_localize(None)
    out = out.drop(columns=[TIMESTAMP_COLUMN])
    for col in out.columns:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype(float)
    out.index = pd.DatetimeIndex(ts, name=TIMESTAMP_COLUMN)
    return out[out.index.notna()]


def hampel_zscores(df: pd.DataFrame, window: int) -> pd.DataFrame:
    """Robust z-score of each point against the local (centered) median/MAD.

    Cleaning is an offline step, so a centered window is fine here; it is what lets
    a one-sample spike be told apart from a genuine step change. Feature
    engineering stays strictly causal.
    """
    min_p = window // 2 + 1
    z = pd.DataFrame(0.0, index=df.index, columns=df.columns)
    for col in df.columns:
        x = df[col]
        if x.notna().sum() < window:
            continue
        med = x.rolling(window, center=True, min_periods=min_p).median()
        mad = (x - med).abs().rolling(window, center=True, min_periods=min_p).median()
        local = MAD_TO_SD * mad
        # small-window MAD can collapse by chance; floor it at half the typical local scale
        scale = np.maximum(local, max(0.5 * float(local.median()), 1e-6))
        z[col] = ((x - med).abs() / scale).fillna(0.0)
    return z


def _isolated_spikes(x: pd.Series, z: pd.Series, threshold: float, max_len: int) -> pd.Series:
    """Mark short, extreme runs whose neighbours agree with each other.

    A real spike returns to the same level on both sides; a step change (e.g. a
    shutdown) does not, so it is never auto-corrected.
    """
    values = x.to_numpy(dtype=float)
    flag = (z > threshold).to_numpy()
    out = np.zeros(len(x), dtype=bool)
    i = 0
    n = len(x)
    while i < n:
        if not flag[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and flag[j + 1]:
            j += 1
        if j - i + 1 <= max_len and i > 0 and j < n - 1:
            left, right = values[i - 1], values[j + 1]
            run = values[i:j + 1]
            if np.isfinite(left) and np.isfinite(right) and np.isfinite(run).all():
                baseline = (left + right) / 2.0
                deviation = float(np.max(np.abs(run - baseline)))
                if abs(left - right) <= 0.5 * deviation:
                    out[i:j + 1] = True
        i = j + 1
    return pd.Series(out, index=x.index)


def clean_metrics(
    raw: pd.DataFrame,
    config: CleaningConfig | None = None,
    specs: Sequence[VariableSpec] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, CleaningReport]:
    """Return (clean dataframe, outlier mask, report). Index is the timestamp."""
    cfg = config or CleaningConfig()
    report = CleaningReport(rows_in=len(raw))
    df = to_typed_frame(raw)

    before = len(df)
    df = df[~df.index.duplicated(keep="first")].sort_index()
    report.duplicate_timestamps_removed = before - len(df)

    step = df.index.to_series().diff().median()
    report.step_seconds = float(step.total_seconds()) if pd.notna(step) else None
    if cfg.regularize and pd.notna(step) and step > pd.Timedelta(0):
        full = pd.date_range(df.index[0], df.index[-1], freq=step)
        if len(full) < 5 * len(df):  # guard against absurd expansion
            df = df.reindex(full)
            df.index.name = TIMESTAMP_COLUMN
            report.rows_added_by_regularization = len(full) - (before - report.duplicate_timestamps_removed)

    spec_by_name = {s.name: s for s in specs or []}
    for col in df.columns:
        x = df[col]
        invalid = ~np.isfinite(x.to_numpy(dtype=float)) & x.notna().to_numpy()
        spec = spec_by_name.get(col)
        if spec is not None:
            invalid |= ((x < spec.plausible_min) | (x > spec.plausible_max)).fillna(False).to_numpy()
        if invalid.any():
            report.invalid_values_nullified[col] = int(invalid.sum())
            df.loc[invalid, col] = np.nan

    z = hampel_zscores(df, cfg.outlier_window)
    mask = z > cfg.outlier_threshold
    report.outliers_flagged = {c: int(mask[c].sum()) for c in df.columns if mask[c].any()}
    if cfg.despike:
        for col in df.columns:
            spikes = _isolated_spikes(df[col], z[col], cfg.despike_threshold, cfg.max_spike_len)
            if spikes.any():
                report.spikes_corrected[col] = int(spikes.sum())
                df.loc[spikes, col] = np.nan

    missing_before = int(df.isna().sum().sum())
    if cfg.fill_method == "interpolate":
        df = df.interpolate(method="time", limit=cfg.fill_limit, limit_area="inside")
    else:
        df = df.ffill(limit=cfg.fill_limit)
    report.missing_before_fill = missing_before
    report.missing_filled = missing_before - int(df.isna().sum().sum())
    report.missing_after_fill = {c: int(df[c].isna().sum()) for c in df.columns if df[c].isna().any()}
    report.rows_out = len(df)
    return df, mask, report


def clean_events(events: pd.DataFrame | None) -> pd.DataFrame:
    """Normalise the event table: parse time, lowercase severity, fill blanks, drop duplicates."""
    columns = ["event_id", "timestamp", "component", "event_type", "severity", "description"]
    if events is None or events.empty:
        return pd.DataFrame(columns=columns)
    df = events.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True).dt.tz_localize(None)
    df = df.dropna(subset=["timestamp", "event_type"])
    for col, default in [("component", "unknown"), ("severity", "low"), ("description", "")]:
        if col not in df.columns:
            df[col] = default
        df[col] = df[col].fillna(default).astype(str)
    df["event_type"] = df["event_type"].astype(str).str.strip().str.lower().str.replace(" ", "_")
    df["severity"] = df["severity"].str.lower().where(lambda s: s.isin(VALID_SEVERITIES), "low")
    df = df.drop_duplicates(subset=["timestamp", "component", "event_type"]).sort_values(
        "timestamp", kind="stable").reset_index(drop=True)
    if "event_id" not in df.columns:
        df["event_id"] = [f"evt_{i + 1:04d}" for i in range(len(df))]
    df["event_id"] = df["event_id"].fillna("").astype(str)
    return df[columns]
