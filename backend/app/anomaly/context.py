"""Operating-context baseline.

Normal behaviour is not constant: motor speed, temperatures and power follow the
commanded load and the ambient temperature. A global z-score would flag every
load change. Instead each sensor gets an *expected value given the operating
context*, from a ridge regression on trailing means of the context variables
(roles 'controllable' and 'exogenous') fitted on the training window only.

This is not causal discovery: only the declared inputs of the plant (what the
operator sets and what the weather does) are used as context, never the other
sensors, so a fault in one sensor cannot be "explained away" by another.
Context variables themselves are compared with their training median.

Everything here is causal: the value at t uses observations at times <= t.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MAD_TO_SIGMA = 1.4826


def robust_scale(values: np.ndarray) -> tuple[float, float]:
    """Median and MAD-based sigma, ignoring NaN."""
    clean = values[np.isfinite(values)]
    if clean.size == 0:
        return 0.0, 1.0
    med = float(np.median(clean))
    mad = float(np.median(np.abs(clean - med))) * MAD_TO_SIGMA
    if mad <= 1e-12:  # constant column: fall back to std, then to a tiny scale
        mad = float(np.std(clean)) or 1e-6
    return med, max(mad, 1e-9)


@dataclass
class ContextModel:
    context_cols: list[str]
    windows: list[int]
    alpha: float = 1.0
    margin: float = 0.5
    margin_std: float = 3.0
    settle_steps: int = 15
    baseline_window: int = 60
    calibration_fraction: float = 0.4
    columns_: list[str] = field(default_factory=list)
    median_: dict[str, float] = field(default_factory=dict)
    scale_: dict[str, float] = field(default_factory=dict)       # residual sigma
    raw_scale_: dict[str, float] = field(default_factory=dict)   # sigma of raw values
    range_: dict[str, tuple[float, float]] = field(default_factory=dict)
    coef_: dict[str, np.ndarray] = field(default_factory=dict)
    design_mean_: np.ndarray | None = None
    design_std_: np.ndarray | None = None
    ctx_bounds_: dict[str, tuple[float, float]] = field(default_factory=dict)
    phi_: dict[str, float] = field(default_factory=dict)  # lag-1 autocorrelation of training residuals
    precision_: np.ndarray | None = None   # inverse covariance of the standardised context design (training)
    n_eff_: float = 1e9                    # effective number of independent training samples of the context

    # ------------------------------------------------------------------ helpers
    def _design(self, frame: pd.DataFrame) -> np.ndarray:
        cols = []
        for c in self.context_cols:
            for w in self.windows:
                cols.append(frame[c].rolling(w, min_periods=1).mean().to_numpy(dtype=float))
        return np.column_stack(cols) if cols else np.empty((len(frame), 0))

    # --------------------------------------------------------------------- fit
    def fit(self, frame: pd.DataFrame, train_steps: int) -> "ContextModel":
        """Fit on frame.iloc[:train_steps] only (the rest of `frame` is never inspected)."""
        train = frame.iloc[:train_steps]
        self.columns_ = list(train.columns)
        self.context_cols = [c for c in self.context_cols if c in train.columns]
        x = self._design(train)
        self.design_mean_ = np.nanmean(x, axis=0) if x.size else np.empty(0)
        std = np.nanstd(x, axis=0) if x.size else np.empty(0)
        self.design_std_ = np.where(std > 1e-12, std, 1.0)
        xs = (x - self.design_mean_) / self.design_std_ if x.size else x

        for c in self.columns_:
            y = train[c].to_numpy(dtype=float)
            med, _ = robust_scale(y)
            self.median_[c] = med
            self.raw_scale_[c] = robust_scale(y)[1]
            finite = y[np.isfinite(y)]
            self.range_[c] = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 0.0)
            if c in self.context_cols:  # inputs: judged against their own recent history
                self.coef_[c] = np.empty(0)
                prev = train[c].shift(1).rolling(self.baseline_window, min_periods=self.baseline_window).mean()
                self.scale_[c] = robust_scale((train[c] - prev).to_numpy(dtype=float))[1]
                continue
            if xs.shape[1] == 0:
                self.coef_[c] = np.empty(0)
                self.scale_[c] = self.raw_scale_[c]
                continue
            ok = np.isfinite(y) & np.isfinite(xs).all(axis=1)
            a_all = np.column_stack([np.ones(len(y)), xs])
            cut = int(len(y) * (1.0 - self.calibration_fraction))

            def solve(mask: np.ndarray) -> np.ndarray:
                a = a_all[mask]
                penalty = self.alpha * np.eye(a.shape[1])
                penalty[0, 0] = 0.0  # intercept is not penalised
                return np.linalg.solve(a.T @ a + penalty, a.T @ y[mask])

            beta = solve(ok)
            in_sample = robust_scale((y - a_all @ beta)[ok])[1]
            scale = in_sample
            fit_part = ok.copy()
            fit_part[cut:] = False
            calib = ok.copy()
            calib[:cut] = False
            if self.calibration_fraction > 0 and fit_part.sum() > 30 and calib.sum() > 30:
                held_out = robust_scale((y - a_all @ solve(fit_part))[calib])[1]  # honest, out-of-sample spread
                scale = max(in_sample, held_out)
            self.coef_[c] = beta
            self.scale_[c] = scale

        for c in self.context_cols:
            lo, hi = self.range_[c]
            pad = self.margin * (hi - lo) + self.margin_std * float(np.nanstd(train[c].to_numpy(dtype=float)))
            self.ctx_bounds_[c] = (lo - pad, hi + pad)

        if xs.shape[1]:
            cov = np.nan_to_num(xs.T @ xs / max(len(xs), 1)) + 0.1 * np.eye(xs.shape[1])
            self.precision_ = np.linalg.inv(cov)
            rho = 0.0
            for c in self.context_cols:
                v = train[c].to_numpy(dtype=float)
                ok = np.isfinite(v[1:]) & np.isfinite(v[:-1])
                if ok.sum() > 10:
                    rho = max(rho, float(np.nan_to_num(np.corrcoef(v[1:][ok], v[:-1][ok])[0, 1])))
            rho = float(np.clip(rho, 0.0, 0.995))
            self.n_eff_ = max(5.0, len(train) * (1.0 - rho) / (1.0 + rho))  # slow inputs = few independent samples

        _, z_train = self.residual_z(train)
        for c in z_train.columns:
            v = z_train[c].to_numpy(dtype=float)
            ok = np.isfinite(v[1:]) & np.isfinite(v[:-1])
            phi = float(np.corrcoef(v[1:][ok], v[:-1][ok])[0, 1]) if ok.sum() > 10 else 0.0
            self.phi_[c] = float(np.clip(np.nan_to_num(phi), 0.0, 0.98))
        return self

    def whiten(self, z: pd.DataFrame) -> pd.DataFrame:
        """AR(1) innovations of the residuals, rescaled to unit variance (causal: uses z[t-1]).

        Plant noise is serially correlated, which makes cumulative-sum statistics wander; CUSUM is run
        on these innovations instead. A level shift d in z becomes a persistent shift d*sqrt((1-phi)/(1+phi))."""
        out = {}
        for c in z.columns:
            phi = self.phi_.get(c, 0.0)
            out[c] = (z[c] - phi * z[c].shift(1)) / np.sqrt(1.0 - phi ** 2)
        return pd.DataFrame(out, index=z.index)

    # ----------------------------------------------------------------- predict
    def expected(self, frame: pd.DataFrame) -> pd.DataFrame:
        x = self._design(frame)
        xs = (x - self.design_mean_) / self.design_std_ if x.size else x
        out = {}
        for c in self.columns_:
            if c not in frame.columns:
                continue
            beta = self.coef_[c]
            if c in self.context_cols:
                out[c] = frame[c].shift(1).rolling(self.baseline_window, min_periods=self.baseline_window).mean()
            elif beta.size == 0:
                out[c] = np.full(len(frame), self.median_[c])
            else:
                out[c] = beta[0] + xs @ beta[1:]
        return pd.DataFrame(out, index=frame.index)

    def uncertainty_inflation(self, frame: pd.DataFrame) -> np.ndarray:
        """sqrt(1 + d^2 / n_eff): prediction-interval widening for contexts far from the training data.

        The context regression is fitted on slowly varying inputs, so it has few effectively independent
        samples; its error grows with the distance d (Mahalanobis, in standardised units) from the
        training conditions. Using it, a deviation must be larger to count when the context is unfamiliar."""
        if self.precision_ is None or not self.context_cols:
            return np.ones(len(frame))
        x = self._design(frame)
        xs = np.nan_to_num((x - self.design_mean_) / self.design_std_)
        d2 = np.einsum("ij,jk,ik->i", xs, self.precision_, xs) / xs.shape[1]
        return np.sqrt(1.0 + np.maximum(d2, 0.0) / self.n_eff_)

    def residual_z(self, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        exp = self.expected(frame)
        z = (frame[exp.columns] - exp) / pd.Series(self.scale_)[exp.columns]
        infl = self.uncertainty_inflation(frame)
        for c in exp.columns:
            if c not in self.context_cols:  # context inputs use their own rolling baseline
                z[c] = z[c] / infl
        return exp, z

    def out_of_context(self, frame: pd.DataFrame) -> pd.Series:
        """True where the operating context is outside what the baseline has seen
        (e.g. a planned shutdown) plus a settling period afterwards. Alarms are
        suppressed there because the baseline cannot be trusted."""
        out = np.zeros(len(frame), dtype=bool)
        for c, (lo, hi) in self.ctx_bounds_.items():
            v = frame[c].to_numpy(dtype=float)
            out |= (v < lo) | (v > hi)
        flag = pd.Series(out.astype(float), index=frame.index)
        if self.settle_steps > 0:
            flag = flag.rolling(self.settle_steps + 1, min_periods=1).max()
        return flag.astype(bool)
