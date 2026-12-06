"""Observational causal discovery for lagged industrial time series: PCMCI-lite.

Plain-language idea: for every sensor, find which *earlier* values of other sensors still help predict it
after the other candidates are accounted for. Time order gives the direction, conditioning removes links that
are only caused by a shared driver, and a block bootstrap says how stable each link is.

Steps (numpy only):
1. Lag-expand the data: columns are (variable, lag) for lags 0..2L, using trailing values only.
2. PC1 screening: per target, start with all lagged candidates and drop those conditionally independent of the
   target given the strongest remaining candidates (Fisher-z test on partial correlation).
3. MCI: re-test each surviving link given the target's other parents AND the source's own parents (shifted back
   by the lag). This removes spurious links caused by autocorrelation and shared drivers.
4. Lag-0 links cannot be oriented from time, so they are reported as undirected and never 'supported'.
5. Block bootstrap (blocks of whole rows keep autocorrelation) gives edge confidence.
"""

import logging
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.causal.config import CausalConfig
from app.causal.graph import ASSUMPTIONS, CausalEdge, CausalGraph, CausalNode, LagEvidence
from app.data.variables import VARIABLE_BY_NAME

logger = logging.getLogger(__name__)
METHOD = "pcmci_lite"


class DiscoveryError(ValueError):
    """Raised for requests that cannot be satisfied (too little clean data, unknown variables, ...)."""


@dataclass(frozen=True)
class _Link:
    source: int
    target: int
    lag: int
    r: float
    p: float


def fisher_p(r: float, n: int, k: int) -> float:
    """Two-sided p-value of a partial correlation r given k conditioning variables."""
    dof = n - k - 3
    if dof < 1:
        return 1.0
    r = max(min(r, 0.999999), -0.999999)
    z = 0.5 * math.log((1 + r) / (1 - r)) * math.sqrt(dof)
    return math.erfc(abs(z) / math.sqrt(2))


class _Expanded:
    """Correlation matrix of the lag-expanded data. Column index = lag * p + variable."""

    def __init__(self, data: np.ndarray, valid_rows: np.ndarray, max_lag: int, ridge: float) -> None:
        self.p = data.shape[1]
        self.span = 2 * max_lag
        self.ridge = ridge
        cols = [data[self.span - lag: len(data) - lag] for lag in range(self.span + 1)]
        self.matrix = np.hstack(cols)  # row t' <-> time t = t' + span
        ok = np.all(np.stack([valid_rows[self.span - lag: len(data) - lag] for lag in range(self.span + 1)]), axis=0)
        self.matrix = self.matrix[ok]
        self.n = len(self.matrix)

    def idx(self, var: int, lag: int) -> int:
        return lag * self.p + var

    def corr(self, rows: np.ndarray | None = None) -> np.ndarray:
        m = self.matrix if rows is None else self.matrix[rows]
        c = np.corrcoef(m, rowvar=False)
        return np.nan_to_num(c)


def _pcorr(R: np.ndarray, a: int, b: int, cond: list[int], ridge: float) -> float:
    idx = [a, b] + cond
    sub = R[np.ix_(idx, idx)] + ridge * np.eye(len(idx))
    try:
        P = np.linalg.inv(sub)
    except np.linalg.LinAlgError:
        P = np.linalg.pinv(sub)
    d = P[0, 0] * P[1, 1]
    return float(-P[0, 1] / math.sqrt(d)) if d > 0 else 0.0


def _allowed_sources(j: int, names: list[str], cfg: CausalConfig, exo: set[int]) -> bool:
    return j not in exo  # plant inputs have no learned parents


def _run(R: np.ndarray, ex: _Expanded, names: list[str], exo: set[int], forbidden: set[tuple[int, int]],
         cfg: CausalConfig) -> tuple[list[_Link], dict[int, list[tuple[int, int]]]]:
    p, L, n = ex.p, cfg.max_lag, ex.n
    # ---- step 2: PC1 parent screening (self lags are always candidates: they absorb autocorrelation)
    parents: dict[int, list[tuple[int, int]]] = {}
    for j in range(p):
        target = ex.idx(j, 0)
        if j in exo:
            cands = [(j, lag) for lag in range(1, L + 1)]  # exogenous: own memory only, never reported
        else:
            cands = [(i, lag) for lag in range(1, L + 1) for i in range(p) if (i, j) not in forbidden or i == j]
        pa = list(cands)
        s = 0
        while s <= cfg.max_conditioning and len(pa) > s:
            strength = {c: abs(R[target, ex.idx(*c)]) for c in pa}
            for c in sorted(pa, key=lambda c: strength[c]):
                others = sorted((o for o in pa if o != c), key=lambda o: -strength[o])[:s]
                r = _pcorr(R, target, ex.idx(*c), [ex.idx(*o) for o in others], cfg.ridge)
                if fisher_p(r, n, s) > cfg.alpha_screen or abs(r) < cfg.screen_strength:
                    pa.remove(c)
            s += 1
        parents[j] = pa
    # ---- step 3: MCI test of every surviving link
    links: list[_Link] = []
    for j in range(p):
        if j in exo:
            continue
        target = ex.idx(j, 0)
        for (i, lag) in parents[j]:
            if i == j:
                continue  # autoregressive memory, not a graph edge
            cond = {ex.idx(*o) for o in parents[j] if o != (i, lag)}
            for (k, l2) in parents[i]:
                if l2 + lag <= ex.span:
                    cond.add(ex.idx(k, l2 + lag))
            cond.discard(ex.idx(i, lag))
            cond.discard(target)
            cl = sorted(cond)
            r = _pcorr(R, target, ex.idx(i, lag), cl, cfg.ridge)
            links.append(_Link(i, j, lag, r, fisher_p(r, n, len(cl))))
    # ---- lag 0: only candidates that survive after conditioning on both ends' lagged parents
    if cfg.include_contemporaneous:
        for j in range(p):
            if j in exo:
                continue
            for i in range(p):
                if i == j or (i, j) in forbidden:
                    continue
                cond = {ex.idx(*o) for o in parents[j]} | {ex.idx(*o) for o in parents[i]}
                cond.discard(ex.idx(i, 0))
                cond.discard(ex.idx(j, 0))
                cl = sorted(cond)
                r = _pcorr(R, ex.idx(j, 0), ex.idx(i, 0), cl, cfg.ridge)
                links.append(_Link(i, j, 0, r, fisher_p(r, n, len(cl))))
    keep = [lk for lk in links if lk.p < cfg.alpha_mci and abs(lk.r) >= cfg.min_strength]
    return keep, parents


def _pair_edges(links: list[_Link]) -> dict[tuple[int, int], list[_Link]]:
    """Group links per (source, target). Lag-0 links are folded to an unordered pair."""
    out: dict[tuple[int, int], list[_Link]] = {}
    for lk in links:
        key = (lk.source, lk.target) if lk.lag > 0 else tuple(sorted((lk.source, lk.target)))
        out.setdefault(key, []).append(lk)
    return out


def _block_rows(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    block = min(block, n)
    starts = rng.integers(0, n - block + 1, size=math.ceil(n / block))
    return np.concatenate([np.arange(s, s + block) for s in starts])[:n]


def discover(frame: pd.DataFrame, baseline: np.ndarray | pd.Series, cfg: CausalConfig | None = None) -> CausalGraph:
    """Discover a lagged causal graph on the baseline rows of `frame`. Labels and ground truth are not inputs."""
    cfg = cfg or CausalConfig()
    names = list(cfg.variables) if cfg.variables else list(frame.columns)
    missing = [v for v in names if v not in frame.columns]
    if missing:
        raise DiscoveryError(f"Unknown variables: {missing}. Available: {list(frame.columns)}.")
    unknown_exo = [v for v in cfg.exogenous if v not in names]
    exo = {names.index(v) for v in cfg.exogenous if v in names}
    for a, b in cfg.forbidden_edges:
        if a not in names or b not in names:
            raise DiscoveryError(f"forbidden_edges refers to unknown variables: ({a}, {b}).")
    forbidden = {(names.index(a), names.index(b)) for a, b in cfg.forbidden_edges}

    data = frame[names].to_numpy(dtype=float)
    mask = np.asarray(baseline, dtype=bool)
    if len(mask) != len(data):
        raise DiscoveryError("Baseline mask must have one entry per row.")
    if cfg.max_baseline_rows:
        keep_idx = np.flatnonzero(mask)[: cfg.max_baseline_rows]
        mask = np.zeros_like(mask)
        mask[keep_idx] = True
    valid = mask & ~np.isnan(data).any(axis=1)
    n_clean = int(valid.sum())
    if n_clean < cfg.min_baseline_rows:
        raise DiscoveryError(
            f"Only {n_clean} clean baseline rows are available (minimum {cfg.min_baseline_rows}). "
            "Use a longer dataset or relax baseline_pad_steps.")
    # standardise with baseline statistics only
    mu, sd = np.nanmean(data[valid], axis=0), np.nanstd(data[valid], axis=0)
    if np.any(sd < 1e-12):
        raise DiscoveryError(f"Constant (zero-variance) variables in the baseline: "
                             f"{[names[i] for i in np.flatnonzero(sd < 1e-12)]}.")
    z = np.where(np.isnan(data), 0.0, (data - mu) / sd)
    ex = _Expanded(z, valid, cfg.max_lag, cfg.ridge)
    if ex.n < cfg.min_baseline_rows:
        raise DiscoveryError(f"Only {ex.n} usable lag-expanded rows (minimum {cfg.min_baseline_rows}); "
                             "the clean baseline is too fragmented.")
    R = ex.corr()
    links, parents = _run(R, ex, names, exo, forbidden, cfg)
    pairs = _pair_edges(links)

    # ---- block bootstrap -> confidence
    presence: dict[tuple[int, int], int] = {k: 0 for k in pairs}
    lag_hits: dict[tuple[int, int], int] = {k: 0 for k in pairs}
    dominant = {k: max(v, key=lambda lk: abs(lk.r)).lag for k, v in pairs.items()}
    if cfg.n_bootstrap > 0:
        rng = np.random.default_rng(cfg.seed)
        for _ in range(cfg.n_bootstrap):
            rows = _block_rows(ex.n, cfg.block_length, rng)
            b_links, _ = _run(ex.corr(rows), _with_n(ex, len(rows)), names, exo, forbidden, cfg)
            b_pairs = _pair_edges(b_links)
            for k in pairs:
                if k in b_pairs:
                    presence[k] += 1
                    if max(b_pairs[k], key=lambda lk: abs(lk.r)).lag == dominant[k]:
                        lag_hits[k] += 1

    edges: list[CausalEdge] = []
    for key, lks in pairs.items():
        best = max(lks, key=lambda lk: abs(lk.r))
        contemporaneous = best.lag == 0
        conf = presence[key] / cfg.n_bootstrap if cfg.n_bootstrap else 0.0
        lag_conf = lag_hits[key] / presence[key] if presence[key] else 0.0
        if cfg.n_bootstrap and conf < cfg.tentative_confidence:
            continue  # unstable link: not reported as an edge at all
        src, tgt = (best.source, best.target)
        status = "supported" if (conf >= cfg.supported_confidence and not contemporaneous) else "tentative"
        if not cfg.n_bootstrap:
            status = "tentative"  # without resampling nothing can be called supported
        evidence = [
            f"Partial correlation {best.r:+.2f} at lag {best.lag} (p={best.p:.2g}) after conditioning on the "
            f"target's other parents and the source's own parents.",
            (f"Appeared in {presence[key]} of {cfg.n_bootstrap} block-bootstrap resamples."
             if cfg.n_bootstrap else "Bootstrap disabled: no stability evidence."),
        ]
        if contemporaneous:
            evidence.append("Same-time link: time order cannot orient it, so it is reported as undirected and tentative.")
        else:
            evidence.append(f"The source value {best.lag} step(s) earlier helps predict the target: temporal precedence.")
        if names[src] in cfg.exogenous:
            evidence.append("Domain knowledge: the source is a plant input, consistent with it being a cause.")
        edges.append(CausalEdge(
            id=f"{names[src]}->{names[tgt]}" if not contemporaneous else f"{names[min(src, tgt)]}--{names[max(src, tgt)]}",
            source=names[src], target=names[tgt], direction="undirected" if contemporaneous else "directed",
            lag=best.lag, contemporaneous=contemporaneous, sign="+" if best.r >= 0 else "-",
            strength=round(abs(best.r), 4), partial_correlation=round(best.r, 4), p_value=float(best.p),
            confidence=round(conf, 3), lag_confidence=round(lag_conf, 3), status=status, method=METHOD,
            other_lags=[LagEvidence(lag=lk.lag, partial_correlation=round(lk.r, 4), p_value=float(lk.p))
                        for lk in sorted(lks, key=lambda lk: -abs(lk.r)) if lk is not best],
            evidence=evidence))
    edges.sort(key=lambda e: (-e.confidence, -e.strength, e.id))

    ac = {v: float(np.corrcoef(z[valid][1:, i], z[valid][:-1, i])[0, 1]) for i, v in enumerate(names)}
    n_par, n_ch = {v: 0 for v in names}, {v: 0 for v in names}
    for e in edges:
        n_ch[e.source] += 1
        n_par[e.target] += 1
    nodes = []
    for v in names:
        spec = VARIABLE_BY_NAME.get(v)
        nodes.append(CausalNode(id=v, label=spec.description if spec else v, unit=spec.unit if spec else "",
                                role=spec.role if spec else "", component=spec.component if spec else "",
                                exogenous=v in cfg.exogenous, autocorrelation=round(ac[v], 3),
                                n_parents=n_par[v], n_children=n_ch[v]))
    warnings: list[str] = []
    if unknown_exo:
        warnings.append(f"Exogenous variables not in the analysed set were ignored: {unknown_exo}.")
    if ex.n < 1500:
        warnings.append(f"Only {ex.n} baseline rows: edges are less reliable and weak links may be missed.")
    if any(e.contemporaneous for e in edges):
        warnings.append("Some same-time (lag 0) links were found; they are undirected and need domain review.")
    return CausalGraph(method=METHOD, nodes=nodes, edges=edges, n_baseline_rows=ex.n,
                       parameters={k: v for k, v in cfg.model_dump().items()
                                   if k in {"max_lag", "alpha_screen", "alpha_mci", "min_strength", "max_conditioning",
                                            "n_bootstrap", "block_length", "include_contemporaneous", "seed",
                                            "supported_confidence", "tentative_confidence", "exogenous"}},
                       assumptions=ASSUMPTIONS, warnings=warnings)


def _with_n(ex: _Expanded, n: int) -> _Expanded:
    """Shallow copy of the expanded design carrying the resample size (same size as the original)."""
    clone = object.__new__(_Expanded)
    clone.__dict__.update(ex.__dict__)
    clone.n = n
    return clone
