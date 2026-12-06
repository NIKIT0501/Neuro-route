"""Structural causal model (SCM) estimated from the Phase 4 graph, and do-operator simulation.

Equations (one per non-input variable v, estimated from DATA on the discovered parents; nothing is copied from the
ground truth):

    v[t] = c_v + a_v * v[t-1] + sum_p b_{v,p} * p[t - lag_{p->v}] + delta_v        (noise-free expectation)

* parents and lags come only from supported/tentative DIRECTED Phase 4 edges (lag >= 1);
* delta_v is a hidden mechanism shift (e.g. a developing fault) estimated from the last observed residuals; it is
  non-zero only when significant, and persists in forecasts unless v itself is intervened on;
* plant inputs (exogenous) are held constant in the forecast.

do(v = value): the equation of v is REPLACED by the imposed value (incoming edges and delta_v are cut), and the change
propagates only through the outgoing edges of v. Values are never edited downstream by hand.
A bootstrap ensemble of the coefficients gives parameter uncertainty. Everything produced here is a model estimate.
"""

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.causal.graph import CausalGraph
from app.intervention.config import SimulationConfig

logger = logging.getLogger(__name__)


class ModelError(ValueError):
    """The structural model cannot be fitted or simulated for this input."""


@dataclass
class Equation:
    variable: str
    parents: list[tuple[str, int]]
    beta: np.ndarray  # [intercept, ar, b_1..b_n]
    ensemble: np.ndarray  # (K, 2 + n)
    sigma: float
    n_rows: int
    mean: np.ndarray
    precision: np.ndarray
    d99: float

    def design_distance(self, rows: np.ndarray) -> np.ndarray:
        diff = rows - self.mean
        return np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", diff, self.precision, diff), 0.0))


@dataclass
class AnchorState:
    """What is known 'now' (observed only): recent history, hidden offsets, exogenous levels."""

    index: pd.DatetimeIndex  # timestamps of the history rows (last is 'now')
    history: np.ndarray  # (L, p) observed values, oldest first
    offsets: dict[str, float]
    offset_tstats: dict[str, float]
    exogenous: dict[str, float]
    step_seconds: float
    offset_se: dict[str, float] = field(default_factory=dict)       # standard error of each hidden offset (adaptive mode)
    offset_window_used: dict[str, int] = field(default_factory=dict)


@dataclass
class Imposed:
    """A resolved do() on one variable: value(step) = current -> target over `ramp` steps starting at `start`."""

    variable: str
    current: float
    target: float
    start: int = 0
    ramp: int = 0

    def value(self, step: int) -> float:
        if step < self.start:
            return self.current
        if self.ramp <= 0:
            return self.target
        frac = min(1.0, (step - self.start + 1) / self.ramp)
        return self.current + (self.target - self.current) * frac


@dataclass
class Trajectory:
    values: np.ndarray  # (K, H, p)
    names: list[str]
    extrapolation: dict[str, float] = field(default_factory=dict)  # per variable max design distance ratio

    def column(self, name: str) -> np.ndarray:
        return self.values[:, :, self.names.index(name)]


class StructuralModel:
    def __init__(self, names: list[str], exogenous: list[str], equations: dict[str, Equation], max_lag: int,
                 baseline_mean: dict[str, float], used_edges: list[dict], held: list[str] | None = None) -> None:
        self.names = names
        self.exogenous = exogenous          # external plant inputs: never intervenable
        self.held = held or []              # operator-set inputs: held constant, intervenable
        self.equations = equations
        self.max_lag = max_lag
        self.baseline_mean = baseline_mean
        self.used_edges = used_edges
        self.seed = 42

    # ------------------------------------------------------------------------------------------- fit
    @classmethod
    def fit(cls, frame: pd.DataFrame, graph: CausalGraph, fit_masks: dict[str, np.ndarray], exogenous: list[str],
            cfg: SimulationConfig, tentative_confidence: float = 0.4) -> "StructuralModel":
        held = [h for h in cfg.held_inputs if h in [n.id for n in graph.nodes] and h not in exogenous]
        names = [n.id for n in graph.nodes]
        missing = [n for n in names if n not in frame.columns]
        if missing:
            raise ModelError(f"Variables of the causal graph are missing from the data: {missing}.")
        data = {n: frame[n].to_numpy(dtype=float) for n in names}
        parents: dict[str, list[tuple[str, int]]] = {n: [] for n in names}
        used: list[dict] = []
        for e in graph.edges:
            if e.direction == "directed" and e.lag >= 1 and e.confidence >= tentative_confidence and e.target not in exogenous and e.target not in held:
                parents[e.target].append((e.source, e.lag))
                used.append({"source": e.source, "target": e.target, "lag": e.lag, "confidence": e.confidence,
                             "status": e.status})
        max_lag = max([1] + [lag for ps in parents.values() for _, lag in ps])
        rng = np.random.default_rng(cfg.seed)
        equations: dict[str, Equation] = {}
        for v in names:
            if v in exogenous or v in held:
                continue
            equations[v] = _fit_equation(v, parents[v], data, fit_masks.get(v), max_lag, cfg, rng)
        baseline_mean = {n: float(np.nanmean(data[n][fit_masks[n]] if n in fit_masks and fit_masks[n].any() else data[n]))
                         for n in names}
        model = cls(names, list(exogenous), equations, max_lag, baseline_mean, used, held)
        model.seed = cfg.seed
        return model

    # ----------------------------------------------------------------------------------------- anchor
    def anchor(self, frame: pd.DataFrame, anchor_row: int, cfg: SimulationConfig) -> AnchorState:
        """Observed-only state at row `anchor_row`: nothing after it is read."""
        L = self.max_lag
        if anchor_row < max(L, cfg.offset_window + L):
            raise ModelError("Not enough history before the anchor time to start the simulation.")
        past = frame.iloc[: anchor_row + 1]
        hist = past[self.names].iloc[-L:].ffill().to_numpy(dtype=float)
        if np.isnan(hist).any():
            raise ModelError("Missing values in the most recent observations; cannot initialise the simulation.")
        offsets: dict[str, float] = {}
        tstats: dict[str, float] = {}
        ses: dict[str, float] = {}
        used: dict[str, int] = {}
        adaptive = cfg.offset_mode == "adaptive"
        windows = sorted(set(w for w in cfg.offset_windows if w >= 3)) if adaptive else [cfg.offset_window]
        thr = cfg.offset_tstat_adaptive if adaptive else cfg.offset_tstat
        for v, eq in self.equations.items():
            offsets[v], tstats[v], ses[v], used[v] = 0.0, 0.0, 0.0, windows[0]
            best_t = -1.0
            for n in windows:
                if anchor_row < n + L + max(lag for _, lag in eq.parents + [("", 1)]):
                    continue
                res = _recent_residuals(v, eq, past, n, self.names)
                if res is None:
                    continue
                delta = float(np.mean(res))
                t = abs(delta) * np.sqrt(len(res)) / max(eq.sigma, 1e-9)
                best_t = max(best_t, t)
                if t >= thr:  # shortest significant window: the most recent estimate of the shift
                    rho = float(np.clip(np.corrcoef(res[:-1], res[1:])[0, 1], 0.0, 0.9)) if len(res) > 5 else 0.0
                    n_eff = max(len(res) * (1 - rho) / (1 + rho), 1.0)
                    offsets[v], tstats[v], used[v] = delta, float(t), n
                    ses[v] = float(np.std(res) / np.sqrt(n_eff)) if adaptive else 0.0
                    break
            else:
                tstats[v] = float(max(best_t, 0.0))
        inputs = self.exogenous + self.held
        if cfg.exogenous == "hold_last":
            tail = past[inputs].iloc[-cfg.exogenous_window:]
            exo = {e: float(tail[e].mean()) for e in inputs}
        else:
            exo = {e: self.baseline_mean[e] for e in inputs}
        idx = pd.DatetimeIndex(past.index[-L:])
        step = float(np.median(np.diff(pd.DatetimeIndex(past.index[-200:]).to_numpy())) / np.timedelta64(1, "s"))
        return AnchorState(idx, hist, offsets, tstats, exo, step, ses, used)

    def _offset_z(self, v: str, K: int) -> np.ndarray:
        """Fixed (seeded) standard-normal draws per variable: the offset's sampling uncertainty enters every ensemble member."""
        rng = np.random.default_rng([self.seed, sum(map(ord, v))])
        return rng.standard_normal(K)

    # --------------------------------------------------------------------------------------- simulate
    def simulate(self, state: AnchorState, imposed: list[Imposed], horizon: int, ensemble: bool = True) -> Trajectory:
        names, p, L = self.names, len(self.names), len(state.history)
        K = next(iter(self.equations.values())).ensemble.shape[0] if ensemble else 1
        X = np.zeros((K, L + horizon, p))
        X[:, :L, :] = state.history[None]
        col = {n: i for i, n in enumerate(names)}
        do = {i.variable: i for i in imposed}
        for e, val in state.exogenous.items():
            X[:, L:, col[e]] = val
        off_k = {v: state.offsets.get(v, 0.0) + (state.offset_se.get(v, 0.0) * self._offset_z(v, K) if ensemble else 0.0)
                 for v in self.equations}
        for step in range(horizon):
            t = L + step
            for v, imp in do.items():
                if v not in self.equations and step >= imp.start:  # held input (e.g. load setpoint)
                    X[:, t, col[v]] = imp.value(step)
            for v, eq in self.equations.items():
                j = col[v]
                if v in do and step >= do[v].start:  # before `start` the node still follows its own equation
                    X[:, t, j] = do[v].value(step)
                    continue
                beta = eq.ensemble if ensemble else eq.beta[None]
                val = beta[:, 0] + beta[:, 1] * X[:, t - 1, j] + off_k[v]
                for i, (pn, lag) in enumerate(eq.parents):
                    val = val + beta[:, 2 + i] * X[:, t - lag, col[pn]]
                X[:, t, j] = val
        # extrapolation: distance of every simulated design row from the training data, vectorised over (members, steps)
        dist_max: dict[str, np.ndarray] = {}
        for v, eq in self.equations.items():
            j = col[v]
            rows = np.stack([X[:, L - 1: L + horizon - 1, j]] + [X[:, L - lag: L + horizon - lag, col[pn]] for pn, lag in eq.parents], axis=-1)
            d = eq.design_distance(rows.reshape(-1, rows.shape[-1])).reshape(K, horizon)
            if v in do:  # steps where the node is imposed have no equation row
                d[:, do[v].start:] = 0.0
            dist_max[v] = d.max(axis=1)
        ratios = {v: float(np.max(d) / max(self.equations[v].d99, 1e-9)) for v, d in dist_max.items()}
        return Trajectory(X[:, L:, :], names, ratios)


# ------------------------------------------------------------------------------------------- internals
def _design(v: str, parents: list[tuple[str, int]], data: dict[str, np.ndarray], max_lag: int) -> tuple[np.ndarray, np.ndarray]:
    n = len(data[v])
    cols = [np.ones(n - max_lag), data[v][max_lag - 1: n - 1]]
    for pn, lag in parents:
        cols.append(data[pn][max_lag - lag: n - lag])
    return np.column_stack(cols), data[v][max_lag:]


def _fit_equation(v: str, parents: list[tuple[str, int]], data: dict[str, np.ndarray], mask: np.ndarray | None,
                  max_lag: int, cfg: SimulationConfig, rng: np.random.Generator) -> Equation:
    X, y = _design(v, parents, data, max_lag)
    ok = ~np.isnan(X).any(axis=1) & ~np.isnan(y)
    if mask is not None:
        ok &= mask[max_lag:]
    if ok.sum() < 200:
        raise ModelError(f"Too few usable rows ({int(ok.sum())}) to fit the structural equation of {v}.")
    Xo, yo = X[ok], y[ok]

    def solve(Xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
        scale = Xs.std(axis=0) + 1e-9
        scale[0] = 1.0
        Z = Xs / scale
        A = Z.T @ Z + cfg.ridge * len(Z) * np.diag([0.0] + [1.0] * (Z.shape[1] - 1))
        return np.linalg.solve(A, Z.T @ ys) / scale

    beta = solve(Xo, yo)
    if beta[1] >= 0.995:
        logger.warning("Autoregressive coefficient of %s clipped (%.3f).", v, beta[1])
        beta[1] = 0.995
    res = yo - Xo @ beta
    sigma = float(1.4826 * np.median(np.abs(res - np.median(res))) + 1e-9)
    # block bootstrap over the usable rows -> parameter uncertainty
    n, block = len(Xo), min(cfg.block_length, len(Xo))
    members = []
    for _ in range(cfg.ensemble_size):
        starts = rng.integers(0, n - block + 1, size=int(np.ceil(n / block)))
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        try:
            b = solve(Xo[idx], yo[idx])
        except np.linalg.LinAlgError:
            b = beta
        b[1] = min(b[1], 0.995)
        members.append(b)
    feats = Xo[:, 1:]
    mean = feats.mean(axis=0)
    cov = np.cov(feats, rowvar=False).reshape(feats.shape[1], feats.shape[1]) + 1e-9 * np.eye(feats.shape[1])
    prec = np.linalg.inv(cov)
    diff = feats - mean
    d = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", diff, prec, diff), 0.0))
    return Equation(v, parents, beta, np.array(members), sigma, int(ok.sum()), mean, prec, float(np.percentile(d, 99)))


def _recent_residuals(v: str, eq: Equation, past: pd.DataFrame, n: int, names: list[str]) -> np.ndarray | None:
    maxlag = max([1] + [lag for _, lag in eq.parents])
    tail = past.iloc[-(n + maxlag):]
    y = tail[v].to_numpy(dtype=float)[maxlag:]
    cols = [np.ones(len(y)), tail[v].to_numpy(dtype=float)[maxlag - 1: len(tail) - 1]]
    for pn, lag in eq.parents:
        cols.append(tail[pn].to_numpy(dtype=float)[maxlag - lag: len(tail) - lag])
    X = np.column_stack(cols)
    ok = ~np.isnan(X).any(axis=1) & ~np.isnan(y)
    if ok.sum() < max(3, n // 2):
        return None
    return y[ok] - X[ok] @ eq.beta
