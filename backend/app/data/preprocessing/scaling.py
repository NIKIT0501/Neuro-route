"""Robust scaling that keeps the original data intact and is invertible.

Parameters are stored with the dataset so later phases can scale for modelling
and convert results back to original units for explanations.
"""

from typing import Any

import numpy as np
import pandas as pd

MAD_TO_SD = 1.4826


class RobustScaler:
    """z = (x - median) / (1.4826 * MAD); falls back to std, then 1."""

    def __init__(self) -> None:
        self.center_: dict[str, float] = {}
        self.scale_: dict[str, float] = {}

    def fit(self, df: pd.DataFrame, columns: list[str] | None = None) -> "RobustScaler":
        for col in columns or list(df.columns):
            x = df[col].dropna()
            if x.empty:
                self.center_[col], self.scale_[col] = 0.0, 1.0
                continue
            med = float(x.median())
            scale = MAD_TO_SD * float((x - med).abs().median())
            if scale <= 1e-12:
                scale = float(x.std()) if len(x) > 1 else 0.0
            self.center_[col] = med
            self.scale_[col] = scale if scale > 1e-12 else 1.0
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        for col, center in self.center_.items():
            if col in out.columns:
                out[col] = (out[col] - center) / self.scale_[col]
        return out

    def inverse_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        for col, center in self.center_.items():
            if col in out.columns:
                out[col] = out[col] * self.scale_[col] + center
        return out

    def to_dict(self) -> dict[str, Any]:
        return {"method": "robust_median_mad", "center": self.center_, "scale": self.scale_}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RobustScaler":
        obj = cls()
        obj.center_ = {k: float(v) for k, v in data["center"].items()}
        obj.scale_ = {k: float(v) for k, v in data["scale"].items()}
        return obj


def finite_or_none(value: Any) -> float | None:
    """JSON-safe float (NaN/inf become None)."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if np.isfinite(f) else None
