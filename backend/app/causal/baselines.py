"""Naive comparison methods (not used for root-cause ranking): correlation threshold and pairwise Granger.

They exist to show *why* conditioning matters: both over-connect chains and shared drivers.
"""

import math

import numpy as np
import pandas as pd

from app.causal.config import CausalConfig
from app.causal.graph import CausalEdge


def _edge(src: str, tgt: str, lag: int, strength: float, p: float, method: str, direction: str = "directed") -> dict:
    return {"source": src, "target": tgt, "lag": lag, "strength": round(strength, 4), "p_value": p,
            "method": method, "direction": direction}


def correlation_baseline(frame: pd.DataFrame, baseline: np.ndarray, threshold: float = 0.6) -> list[dict]:
    """Undirected edge for every pair with |Pearson r| >= threshold (the classic 'correlation = link' view)."""
    sub = frame[baseline].dropna()
    corr = sub.corr().to_numpy()
    names = list(sub.columns)
    return [_edge(names[i], names[j], 0, abs(corr[i, j]), 0.0, "correlation", "undirected")
            for i in range(len(names)) for j in range(i + 1, len(names)) if abs(corr[i, j]) >= threshold]


def _chi2_sf(x: float, k: int) -> float:
    """Wilson-Hilferty approximation of the chi-square survival function (adequate for large samples)."""
    if x <= 0:
        return 1.0
    z = ((x / k) ** (1 / 3) - (1 - 2 / (9 * k))) / math.sqrt(2 / (9 * k))
    return 0.5 * math.erfc(z / math.sqrt(2))


def granger_baseline(frame: pd.DataFrame, baseline: np.ndarray, cfg: CausalConfig | None = None) -> list[dict]:
    """Pairwise Granger test: does adding lags of X reduce the error of predicting Y from its own lags?"""
    cfg = cfg or CausalConfig()
    L = cfg.max_lag
    names = list(frame.columns)
    data = frame.to_numpy(dtype=float)
    ok_row = baseline & ~np.isnan(data).any(axis=1)
    n = len(data)
    rows = np.arange(L, n)
    rows = rows[np.all([ok_row[rows - l] for l in range(L + 1)], axis=0)]
    exo = set(cfg.exogenous)
    edges = []
    for j, y_name in enumerate(names):
        if y_name in exo:
            continue
        y = data[rows, j]
        own = np.column_stack([data[rows - l, j] for l in range(1, L + 1)] + [np.ones(len(rows))])
        rss0 = float(np.sum((y - own @ np.linalg.lstsq(own, y, rcond=None)[0]) ** 2))
        for i, x_name in enumerate(names):
            if i == j:
                continue
            full = np.column_stack([own] + [data[rows - l, i] for l in range(1, L + 1)])
            beta = np.linalg.lstsq(full, y, rcond=None)[0]
            rss1 = float(np.sum((y - full @ beta) ** 2))
            chi = len(rows) * (rss0 - rss1) / max(rss1, 1e-12)
            p = _chi2_sf(chi, L)
            if p < cfg.alpha_mci:
                coefs = beta[-L:]
                lag = int(np.argmax(np.abs(coefs)) + 1)
                edges.append(_edge(x_name, y_name, lag, float(np.max(np.abs(coefs))), p, "granger"))
    return edges


def edges_to_dicts(edges: list[CausalEdge]) -> list[dict]:
    return [{"source": e.source, "target": e.target, "lag": e.lag, "strength": e.strength, "p_value": e.p_value,
             "method": e.method, "direction": e.direction} for e in edges]
