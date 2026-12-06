"""Detectors. Each consumes standardised residuals and returns alarms per row.

All detectors are causal (state or windows only look backwards) and are fitted on
the training window only. Univariate detectors return one column per sensor; the
multivariate detectors return a single 'multivariate' column.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig


@dataclass
class DetectorOutput:
    method: str
    alarms: pd.DataFrame      # bool, same index, one column per sensor (or 'multivariate')
    scores: pd.DataFrame      # float score used for severity/peak
    threshold: float
    direction: pd.DataFrame | None = None  # +1 / -1 / 0 per alarm, univariate only


def run_length(mask: np.ndarray) -> np.ndarray:
    """Number of consecutive True values ending at each position (causal)."""
    out = np.zeros(len(mask), dtype=int)
    count = 0
    for i, m in enumerate(mask):
        count = count + 1 if m else 0
        out[i] = count
    return out


# ------------------------------------------------------------------- robust z
def robust_z_detector(z: pd.DataFrame, guard: pd.Series, cfg: AnomalyConfig,
                      point_only: frozenset[str] = frozenset()) -> DetectorOutput:
    """Point rule (single extreme reading) + sustained rule (moderate deviation that persists).

    Detects spikes/drops, level shifts and persistent abnormal conditions, relative to the
    context-aware expected value (so it also finds *contextual* anomalies). Columns in `point_only`
    (plant inputs such as the commanded load) only use the point rule: a setpoint change is a normal
    operating event, a single wild reading is not."""
    alarms, scores, direction = {}, {}, {}
    g = guard.to_numpy()
    for c in z.columns:
        v = z[c].to_numpy(dtype=float)
        a = np.abs(v)
        valid = np.isfinite(a)
        a0 = np.where(valid, a, 0.0)
        sustained = np.zeros(len(a0), dtype=bool)
        if c not in point_only:
            run, on, clear = 0, False, cfg.sustained_z * cfg.clear_ratio
            for i in range(len(a0)):
                if not valid[i] or g[i]:           # no evidence / baseline invalid: alarm ends
                    run, on = 0, False
                    continue
                run = run + 1 if a0[i] >= cfg.sustained_z else 0
                on = a0[i] >= clear if on else run >= cfg.sustained_steps
                sustained[i] = on
        point = (a0 >= cfg.point_z) & valid & ~g
        alarms[c] = sustained | point
        scores[c] = np.where(valid, a, np.nan)
        direction[c] = np.sign(np.nan_to_num(v))
    idx = z.index
    return DetectorOutput("robust_z", pd.DataFrame(alarms, index=idx), pd.DataFrame(scores, index=idx),
                          cfg.sustained_z, pd.DataFrame(direction, index=idx))


# ---------------------------------------------------------------------- CUSUM
def cusum_detector(z: pd.DataFrame, guard: pd.Series, cfg: AnomalyConfig) -> DetectorOutput:
    # `z` must already be whitened (ContextModel.whiten)
    """Two-sided tabular CUSUM on clipped residuals: accumulates small persistent deviations,
    so it detects gradual drifts and small shifts that never reach the point threshold."""
    cap = cfg.cusum_cap_factor * cfg.cusum_h
    alarms, scores, direction = {}, {}, {}
    g = guard.to_numpy()
    for c in z.columns:
        v = np.clip(z[c].to_numpy(dtype=float), -cfg.cusum_clip, cfg.cusum_clip)
        n = len(v)
        hi = lo = 0.0
        s_hi = np.zeros(n)
        s_lo = np.zeros(n)
        for i in range(n):
            if g[i]:
                hi = lo = 0.0                      # baseline not valid: restart evidence
            elif np.isfinite(v[i]):                # missing reading: state is carried, not updated
                hi = min(max(0.0, hi + v[i] - cfg.cusum_k), cap)
                lo = min(max(0.0, lo - v[i] - cfg.cusum_k), cap)
            s_hi[i], s_lo[i] = hi, lo
        score = np.maximum(s_hi, s_lo)
        alarms[c] = score >= cfg.cusum_h
        scores[c] = score
        direction[c] = np.where(s_hi >= s_lo, 1.0, -1.0)
    idx = z.index
    return DetectorOutput("cusum", pd.DataFrame(alarms, index=idx), pd.DataFrame(scores, index=idx),
                          cfg.cusum_h, pd.DataFrame(direction, index=idx))


# ------------------------------------------------------------ multivariate base
def multivariate_features(z: pd.DataFrame, cfg: AnomalyConfig, clip: float = 20.0) -> pd.DataFrame:
    """Trailing-mean of clipped residuals across all sensors (causal)."""
    return z.clip(-clip, clip).rolling(cfg.multivariate_window, min_periods=1).mean()


@dataclass
class MahalanobisModel:
    mean_: np.ndarray
    precision_: np.ndarray
    threshold_: float

    @classmethod
    def fit(cls, u_train: pd.DataFrame, cfg: AnomalyConfig) -> "MahalanobisModel":
        x = u_train.dropna().to_numpy(dtype=float)
        mean = x.mean(axis=0)
        cov = np.cov(x, rowvar=False) + 1e-3 * np.eye(x.shape[1])  # ridge: stable inverse
        model = cls(mean, np.linalg.inv(cov), 0.0)
        d = model.distance(u_train)
        model.threshold_ = float(cfg.multivariate_factor * np.nanquantile(d, 0.999))
        return model

    def distance(self, u: pd.DataFrame) -> np.ndarray:
        x = u.to_numpy(dtype=float) - self.mean_
        d2 = np.einsum("ij,jk,ik->i", x, self.precision_, x)
        d = np.sqrt(np.maximum(d2, 0.0))
        d[~np.isfinite(x).all(axis=1)] = np.nan
        return d


def _multivariate_output(method: str, score: np.ndarray, threshold: float, index: pd.Index,
                         guard: pd.Series, cfg: AnomalyConfig) -> DetectorOutput:
    valid = np.isfinite(score) & ~guard.to_numpy()
    above = (np.nan_to_num(score) >= threshold) & valid
    alarm = run_length(above) >= cfg.multivariate_steps
    return DetectorOutput(method, pd.DataFrame({"multivariate": alarm}, index=index),
                          pd.DataFrame({"multivariate": score}, index=index), threshold)


def mahalanobis_detector(model: MahalanobisModel, u: pd.DataFrame, guard: pd.Series,
                         cfg: AnomalyConfig) -> DetectorOutput:
    """Joint abnormality: flags when sensors together leave their normal correlation structure."""
    return _multivariate_output("mahalanobis", model.distance(u), model.threshold_, u.index, guard, cfg)


def sklearn_available() -> bool:
    try:
        import sklearn  # noqa: F401
        return True
    except Exception:  # ImportError or a blocked native module
        return False


@dataclass
class IForestModel:
    forest: object
    threshold_: float

    @classmethod
    def fit(cls, u_train: pd.DataFrame, cfg: AnomalyConfig) -> "IForestModel":
        from sklearn.ensemble import IsolationForest  # optional dependency

        x = u_train.dropna().to_numpy(dtype=float)
        forest = IsolationForest(n_estimators=cfg.iforest_trees, random_state=cfg.seed, n_jobs=1).fit(x)
        scores = -forest.score_samples(x)
        return cls(forest, float(cfg.iforest_factor * np.quantile(scores, 0.999)))

    def score(self, u: pd.DataFrame) -> np.ndarray:
        x = u.to_numpy(dtype=float)
        ok = np.isfinite(x).all(axis=1)
        out = np.full(len(x), np.nan)
        if ok.any():
            out[ok] = -self.forest.score_samples(x[ok])  # type: ignore[attr-defined]
        return out


def iforest_detector(model: IForestModel, u: pd.DataFrame, guard: pd.Series, cfg: AnomalyConfig) -> DetectorOutput:
    """Isolation Forest on the multivariate residual vector (non-linear joint abnormality)."""
    return _multivariate_output("iforest", model.score(u), model.threshold_, u.index, guard, cfg)
