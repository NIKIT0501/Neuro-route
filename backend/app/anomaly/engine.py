"""Anomaly detection engine: fit on a baseline window, then detect causally.

Flow:  frame (cleaned metrics, Phase 2) --fit(train window)--> baselines
       frame --run()--> residual z-scores --> detectors --> alarms --> anomaly episodes
Labels are never an input: the engine has no parameter that could receive them.
"""

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.anomaly.config import AnomalyConfig
from app.anomaly.context import ContextModel
from app.anomaly.detectors import (
    DetectorOutput,
    IForestModel,
    MahalanobisModel,
    cusum_detector,
    iforest_detector,
    mahalanobis_detector,
    multivariate_features,
    robust_z_detector,
    sklearn_available,
)
from app.anomaly.explain import explain_multivariate, explain_univariate
from app.anomaly.results import Anomaly, AnomalyReport, AnomalyType
from app.anomaly.severity import severity_from_ratio
from app.data.variables import VARIABLE_BY_NAME

logger = logging.getLogger(__name__)

ENSEMBLE = "ensemble"
MULTIVARIATE = "multivariate"
FEATURE_SUFFIXES = ("roll_mean_10", "roc_1")


class EngineError(ValueError):
    """Invalid input or unavailable method (mapped to HTTP 400 by the service layer)."""


@dataclass
class DetectionRun:
    report: AnomalyReport
    outputs: dict[str, DetectorOutput]
    guard: pd.Series
    z: pd.DataFrame
    train_end: int
    row_alarms: dict[str, pd.Series] = field(default_factory=dict)  # per method + 'ensemble'


class AnomalyEngine:
    def __init__(self, config: AnomalyConfig | None = None) -> None:
        self.config = config or AnomalyConfig()
        self.context: ContextModel | None = None
        self.maha: MahalanobisModel | None = None
        self.iforest: IForestModel | None = None
        self.train_steps: int = 0
        self.columns: list[str] = []
        self._fitted = False

    # ------------------------------------------------------------------------ fit
    def fit(self, frame: pd.DataFrame) -> "AnomalyEngine":
        frame = self._validate(frame)
        cfg = self.config
        n = len(frame)
        self.train_steps = cfg.train_steps or max(100, round(0.05 * n))
        if self.train_steps >= n:
            raise EngineError(f"Training window ({self.train_steps} rows) must be shorter than the data ({n} rows).")
        train = frame.iloc[: self.train_steps]
        if train.notna().all(axis=1).sum() < 50:
            raise EngineError("The training window has fewer than 50 complete rows.")
        self.columns = list(frame.columns)
        ctx_cols = [c for c in cfg.context_variables if c in frame.columns]
        self.context = ContextModel(ctx_cols, list(cfg.context_windows), cfg.ridge_alpha, cfg.context_margin,
                                    cfg.context_margin_std, cfg.context_settle_steps, cfg.baseline_window,
                                    cfg.calibration_fraction).fit(frame, self.train_steps)
        _, z = self.context.residual_z(frame)
        u = multivariate_features(z, cfg)
        u_train = u.iloc[self.train_steps - 300 if self.train_steps > 300 else 0: self.train_steps]
        if "mahalanobis" in cfg.methods:
            self.maha = MahalanobisModel.fit(u_train, cfg)
        if "iforest" in cfg.methods:
            if not sklearn_available():
                raise EngineError("Method 'iforest' needs scikit-learn, which is not available in this environment.")
            self.iforest = IForestModel.fit(u_train, cfg)
        self._fitted = True
        return self

    # ------------------------------------------------------------------------ run
    def detect(self, frame: pd.DataFrame, features: pd.DataFrame | None = None) -> AnomalyReport:
        return self.run(frame, features).report

    def run(self, frame: pd.DataFrame, features: pd.DataFrame | None = None) -> DetectionRun:
        if not self._fitted or self.context is None:
            raise EngineError("The engine must be fitted before detection.")
        frame = self._validate(frame)
        missing = set(self.columns) - set(frame.columns)
        if missing:
            raise EngineError(f"Missing columns: {sorted(missing)}")
        frame = frame[self.columns]
        cfg = self.config
        expected, z = self.context.residual_z(frame)
        guard = self.context.out_of_context(frame)
        u = multivariate_features(z, cfg)

        outputs: dict[str, DetectorOutput] = {}
        for method in cfg.methods:
            if method == "robust_z":
                outputs[method] = robust_z_detector(z, guard, cfg, frozenset(self.context.context_cols))
            elif method == "cusum":
                outputs[method] = cusum_detector(self.context.whiten(z), guard, cfg)
            elif method == "mahalanobis" and self.maha is not None:
                outputs[method] = mahalanobis_detector(self.maha, u, guard, cfg)
            elif method == "iforest" and self.iforest is not None:
                outputs[method] = iforest_detector(self.iforest, u, guard, cfg)

        monitor = np.arange(len(frame)) >= self.train_steps  # alarms only after the baseline window
        for out in outputs.values():
            out.alarms = out.alarms.where(pd.Series(monitor, index=out.alarms.index), False)

        anomalies = self._build_anomalies(frame, expected, z, u, outputs, features)
        row_alarms = {m: o.alarms.any(axis=1) for m, o in outputs.items()}
        if len(row_alarms) >= 2:  # ensemble = at least two methods agree on the same row
            row_alarms[ENSEMBLE] = pd.concat(list(row_alarms.values()), axis=1).sum(axis=1) >= 2

        ts = frame.index
        suppressed = int((guard.to_numpy() & monitor).sum())
        notes = [
            "Severity measures how unusual the behaviour is relative to the baseline; it is not a failure probability.",
            "Anomalies describe deviations only. They are not root causes (causal analysis is a later phase).",
            f"Baselines were fitted on the first {self.train_steps} rows; the monitored period starts afterwards.",
            "Rows where the operating context left the range the baseline was fitted on (e.g. planned shutdown) raise no alarms.",
        ]
        if self.train_steps < 300:
            notes.append(f"WARNING: the training window is short ({self.train_steps} rows); the multivariate detectors "
                         "estimate an 11-dimensional covariance and are unreliable below ~300 rows.")
        if monitor.sum() and suppressed / monitor.sum() > 0.25:
            notes.append(f"WARNING: alarms were suppressed on {suppressed / monitor.sum():.0%} of monitored rows because the "
                         "operating context left the training range. Use a longer, more representative training window.")
        report = AnomalyReport(
            methods=list(outputs), n_rows=len(frame), n_variables=frame.shape[1],
            train_steps=self.train_steps, train_start=ts[0].to_pydatetime(),
            train_end=ts[self.train_steps - 1].to_pydatetime(),
            monitored_rows=int(monitor.sum()),
            skipped_missing_rows=int((frame.isna().any(axis=1).to_numpy() & monitor).sum()),
            out_of_context_rows=suppressed,
            thresholds={m: round(float(o.threshold), 4) for m, o in outputs.items()},
            anomalies=anomalies,
            notes=notes,
        )
        return DetectionRun(report, outputs, guard, z, self.train_steps, row_alarms)

    # ------------------------------------------------------------------- helpers
    @staticmethod
    def _validate(frame: pd.DataFrame) -> pd.DataFrame:
        if frame.empty:
            raise EngineError("No data to analyse.")
        if not isinstance(frame.index, pd.DatetimeIndex):
            raise EngineError("The data must be indexed by timestamp.")
        numeric = frame.select_dtypes(include=[np.number])
        if numeric.shape[1] == 0:
            raise EngineError("No numeric columns to analyse.")
        return numeric.astype(float)

    @staticmethod
    def _episodes(alarm: np.ndarray, gap: int) -> list[tuple[int, int]]:
        idx = np.flatnonzero(alarm)
        if idx.size == 0:
            return []
        out, start, prev = [], idx[0], idx[0]
        for i in idx[1:]:
            if i - prev > gap + 1:
                out.append((int(start), int(prev)))
                start = i
            prev = i
        out.append((int(start), int(prev)))
        return out

    def _onset(self, method: str, col: str, start: int, z: pd.DataFrame, out: DetectorOutput) -> int:
        cfg, i = self.config, start
        floor = max(0, start - cfg.max_onset_lookback)
        if method == "cusum":
            s = out.scores[col].to_numpy()
            while i > floor and np.isfinite(s[i - 1]) and s[i - 1] > 0:
                i -= 1
        elif method == "robust_z":
            v = np.abs(z[col].to_numpy())
            while i > floor and np.isfinite(v[i - 1]) and v[i - 1] >= cfg.onset_z:
                i -= 1
        else:
            s = out.scores[col].to_numpy()
            while i > floor and np.isfinite(s[i - 1]) and s[i - 1] >= 0.5 * out.threshold:
                i -= 1
        return i

    def _classify(self, zseg: np.ndarray, duration: int, sign: float) -> AnomalyType:
        cfg = self.config
        if duration <= cfg.max_point_steps:
            return AnomalyType.SPIKE if sign > 0 else AnomalyType.DROP
        seg = np.abs(np.nan_to_num(zseg))
        if seg.size >= 20:
            smooth = pd.Series(seg).rolling(5, min_periods=1).mean().to_numpy()
            reach = int(np.argmax(smooth >= 0.8 * smooth.max()))  # steps until ~the plateau is reached
            if reach >= 0.25 * seg.size:
                return AnomalyType.DRIFT
        return AnomalyType.PERSISTENT if duration >= cfg.severity.persistence_steps else AnomalyType.LEVEL_SHIFT

    def _build_anomalies(self, frame: pd.DataFrame, expected: pd.DataFrame, z: pd.DataFrame, u: pd.DataFrame,
                         outputs: dict[str, DetectorOutput], features: pd.DataFrame | None) -> list[Anomaly]:
        cfg, ctx = self.config, self.context
        assert ctx is not None
        ts = frame.index
        step = float(np.median(np.diff(ts.to_numpy())) / np.timedelta64(1, "s")) if len(ts) > 1 else None
        records: list[dict] = []
        for method, out in outputs.items():
            for col in out.alarms.columns:
                alarm = out.alarms[col].to_numpy()
                for s, e in self._episodes(alarm, cfg.merge_gap):
                    records.append(self._episode(method, col, s, e, frame, expected, z, u, out, features, step))
        # co-occurring variables (same method, overlapping time) - descriptive only
        for rec in records:
            if rec["variable"] == MULTIVARIATE:
                continue
            rec["related_variables"] = sorted({
                o["variable"] for o in records
                if o["method"] == rec["method"] and o["variable"] not in (rec["variable"], MULTIVARIATE)
                and o["_onset"] <= rec["_end"] and rec["_onset"] <= o["_end"]})
        records.sort(key=lambda r: (r["_start"], r["method"], r["variable"]))
        anomalies = []
        for i, rec in enumerate(records, 1):
            explanation = self._explain(rec, ctx, step)
            payload = {k: v for k, v in rec.items() if not k.startswith("_")}
            payload.pop("z_peak", None), payload.pop("z_first", None), payload.pop("top", None)
            payload.pop("train_range", None), payload.pop("rolling_baseline", None)
            anomalies.append(Anomaly(id=i, explanation=explanation, **payload))
        return anomalies

    def _episode(self, method: str, col: str, s: int, e: int, frame: pd.DataFrame, expected: pd.DataFrame,
                 z: pd.DataFrame, u: pd.DataFrame, out: DetectorOutput, features: pd.DataFrame | None,
                 step: float | None) -> dict:
        cfg, ctx = self.config, self.context
        assert ctx is not None
        ts = frame.index
        scores = out.scores[col].to_numpy()
        seg = np.nan_to_num(scores[s:e + 1], nan=-np.inf)
        peak = s + int(np.argmax(seg))
        onset = self._onset(method, col, s, z, out)
        duration = e - onset + 1
        rec: dict = {"method": method, "variable": col, "detected_at": ts[s].to_pydatetime(),
                     "onset_at": ts[onset].to_pydatetime(), "end_at": ts[e].to_pydatetime(),
                     "peak_at": ts[peak].to_pydatetime(), "duration_steps": int(duration),
                     "score": round(float(scores[peak]), 4), "threshold": round(float(out.threshold), 4),
                     "_start": s, "_onset": onset, "_end": e, "related_features": {}}
        feats = self._related_features(features, col, peak, onset)
        if col == MULTIVARIATE:
            zrow = z.iloc[peak].dropna()
            top = zrow.reindex(zrow.abs().sort_values(ascending=False).index)[:3]
            ratio = float(scores[peak] / out.threshold)
            sev, basis = severity_from_ratio(ratio, duration, cfg.severity)
            rec.update(anomaly_type=AnomalyType.COLLECTIVE, direction="mixed", contextual=False, severity=sev,
                       severity_basis=f"{basis} ({method} distance vs threshold)", unit="",
                       observed_value=None, expected_value=None, related_variables=list(top.index),
                       related_features={f"z:{k}": round(float(v), 3) for k, v in top.items()},
                       top=[(k, float(v)) for k, v in top.items()])
            return rec
        spec = VARIABLE_BY_NAME.get(col)
        zseg = z[col].to_numpy()[onset:e + 1]
        zpeak = float(z[col].iloc[peak])
        ratio = abs(zpeak) / cfg.sustained_z
        sev, basis = severity_from_ratio(ratio, duration, cfg.severity)
        observed, exp_v = float(frame[col].iloc[peak]), float(expected[col].iloc[peak])
        global_z = (observed - ctx.median_[col]) / ctx.raw_scale_[col]
        contextual = col not in ctx.context_cols and abs(global_z) < cfg.sustained_z
        rec.update(
            anomaly_type=self._classify(zseg, duration, zpeak), direction="above" if zpeak > 0 else "below",
            contextual=bool(contextual), severity=sev,
            severity_basis=f"{basis} (|residual z| {abs(zpeak):.1f} vs {cfg.sustained_z:g})",
            observed_value=round(observed, 4), expected_value=round(exp_v, 4), unit=spec.unit if spec else "",
            related_features=feats[0], rolling_baseline=feats[1], z_peak=zpeak,
            z_first=float(np.nan_to_num(zseg[0])) if zseg.size else 0.0, train_range=ctx.range_.get(col))
        return rec

    @staticmethod
    def _related_features(features: pd.DataFrame | None, col: str, peak: int, onset: int
                          ) -> tuple[dict[str, float | None], float | None]:
        """Phase 2 engineered features at the peak (rolling mean / rate of change, health indicators)."""
        if features is None or len(features) == 0:
            return {}, None

        def get(name: str, i: int) -> float | None:
            if name not in features.columns or not 0 <= i < len(features):
                return None
            v = features[name].iloc[i]
            return None if not np.isfinite(v) else round(float(v), 4)

        out: dict[str, float | None] = {}
        if col != MULTIVARIATE:
            for suffix in FEATURE_SUFFIXES:
                out[f"{col}__{suffix}"] = get(f"{col}__{suffix}", peak)
        for h in (c for c in features.columns if c.startswith("health__")):
            out[h] = get(h, peak)
        baseline = get(f"{col}__ma_60", onset - 1) if col != MULTIVARIATE else None
        return out, baseline

    def _explain(self, rec: dict, ctx: ContextModel, step: float | None) -> str:
        if rec["variable"] == MULTIVARIATE:
            return explain_multivariate(method=rec["method"], score=rec["score"], threshold=rec["threshold"],
                                        steps=rec["duration_steps"], top=rec["top"])
        return explain_univariate(
            variable=rec["variable"], kind=rec["anomaly_type"], direction=rec["direction"], z_peak=rec["z_peak"],
            observed=rec["observed_value"], expected=rec["expected_value"], unit=rec["unit"],
            steps=rec["duration_steps"], step_seconds=step, contextual=rec["contextual"],
            train_range=rec["train_range"], z_start=rec["z_first"], rolling_baseline=rec["rolling_baseline"],
            related=rec["related_variables"])
