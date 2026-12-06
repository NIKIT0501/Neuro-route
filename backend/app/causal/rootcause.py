"""Root-cause hypothesis ranking from the discovered graph and Phase 3 anomalies.

Plain-language idea: the root cause is not the sensor that moved most; it is the sensor whose *behaviour given
its causes* changed. A downstream effect moves a lot, but its value is still what its (anomalous) parents predict.

Score of a candidate variable v in one incident (all components in 0..1, weights configurable):
  mechanism_shift     how far v is from what its discovered parents predict (robust residual z, with an
                      extrapolation penalty, saturating at `shift_saturation`)
  onset_precedence    v started deviating no later than the anomalous variables it is said to drive, and no
                      anomalous ancestor started clearly earlier
  downstream_coverage share of the other anomalous variables reachable from v along discovered edges
Confidence = score x (0.6 + 0.4 x stability) x (0.7 + 0.3 x margin): stability is the mean bootstrap
confidence of the edges from v to the anomalies it explains; margin is the lead over the next candidate.
It is a ranking confidence, NOT a probability. The ground-truth graph and labels are never inputs.
"""

import logging
import math
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.anomaly.results import Anomaly, Severity
from app.causal.config import CausalConfig
from app.causal.graph import CausalEdge, CausalGraph
from app.data.variables import VARIABLE_BY_NAME

logger = logging.getLogger(__name__)


class SupportingAnomaly(BaseModel):
    id: int
    method: str
    variable: str
    anomaly_type: str
    severity: str
    onset_at: datetime
    end_at: datetime


class DownstreamEffect(BaseModel):
    variable: str
    path: list[str]
    total_lag_steps: int
    path_confidence: float
    onset_at: datetime | None = None
    onset_lag_steps: int | None = None
    temporally_consistent: bool | None = None


class Alternative(BaseModel):
    variable: str
    score: float
    note: str


class RootCauseHypothesis(BaseModel):
    rank: int
    root_variable: str
    label: str
    score: float
    confidence: float
    components: dict[str, float]
    mechanism_shift_z: float | None = None
    onset_at: datetime | None = None
    supporting_anomalies: list[SupportingAnomaly]
    downstream: list[DownstreamEffect]
    temporal_evidence: list[str]
    graph_evidence: list[str]
    explanation: str
    alternatives: list[Alternative]
    uncertainty: list[str]


class Incident(BaseModel):
    id: str
    start: datetime
    end: datetime
    anomalous_variables: list[str]
    n_anomalies: int
    max_severity: str
    multivariate_anomaly_ids: list[int] = []
    kind: str = "failure"  # 'failure' | 'operating_condition_change' | 'unexplained' | 'transient'
    explained_variables: list[str] = []
    hypotheses: list[RootCauseHypothesis]
    note: str | None = None


class RootCauseReport(BaseModel):
    incidents: list[Incident]
    weights: dict[str, float]
    method_note: str
    skipped_anomalies: int = 0


METHOD_NOTE = ("Hypotheses are ranked by a transparent score (mechanism shift, onset precedence, downstream "
               "coverage). They are consistent-with-the-evidence explanations under the graph's assumptions, "
               "not proven causes; Phase 5 (interventions) is where they could be verified.")


# ----------------------------------------------------------------------------------------- mechanism models
@dataclass
class _Mechanism:
    variable: str
    parents: list[tuple[str, int]]
    cols: list[tuple[str, int]] = field(default_factory=list)
    mean: np.ndarray | None = None
    scale: np.ndarray | None = None
    coef: np.ndarray | None = None
    intercept: float = 0.0
    sigma: float = 1.0
    precision: np.ndarray | None = None
    n_eff: float = 5.0

    def _design(self, frame: pd.DataFrame) -> np.ndarray:
        if not self.cols:
            return np.zeros((len(frame), 0))
        return np.column_stack([frame[name].shift(lag).to_numpy(dtype=float) for name, lag in self.cols])

    def fit(self, frame: pd.DataFrame, baseline: np.ndarray, ridge: float = 1.0) -> "_Mechanism":
        cols: list[tuple[str, int]] = []
        for name, lag in self.parents:
            for l in ({0} if lag == 0 else {max(1, lag - 1), lag, lag + 1}):
                if (name, l) not in cols:
                    cols.append((name, l))
        self.cols = cols
        X, y = self._design(frame), frame[self.variable].to_numpy(dtype=float)
        ok = baseline & ~np.isnan(y) & ~np.isnan(X).any(axis=1)
        if ok.sum() < 50:
            raise ValueError(f"Too few clean baseline rows to fit the mechanism of {self.variable}.")
        idx = np.flatnonzero(ok)
        if cols:
            self.mean, self.scale = X[idx].mean(0), X[idx].std(0) + 1e-9
            Z = (X[idx] - self.mean) / self.scale
            A = Z.T @ Z + ridge * len(idx) * 1e-3 * np.eye(Z.shape[1])
            self.intercept = float(y[idx].mean())
            self.coef = np.linalg.solve(A, Z.T @ (y[idx] - self.intercept))
            res = y[idx] - self.intercept - Z @ self.coef
            cov = np.cov(Z, rowvar=False).reshape(Z.shape[1], Z.shape[1]) + 1e-6 * np.eye(Z.shape[1])
            self.precision = np.linalg.inv(cov)
            lag1 = [abs(np.corrcoef(Z[1:, k], Z[:-1, k])[0, 1]) for k in range(Z.shape[1])]
            rho = float(np.clip(np.nan_to_num(max(lag1)), 0, 0.995))
        else:
            self.intercept = float(y[idx].mean())
            res = y[idx] - self.intercept
            rho = float(np.clip(np.nan_to_num(abs(np.corrcoef(y[idx][1:], y[idx][:-1])[0, 1])), 0, 0.995))
        self.n_eff = max(5.0, len(idx) * (1 - rho) / (1 + rho))
        sig = lambda r: 1.4826 * float(np.median(np.abs(r - np.median(r)))) + 1e-12
        cut = int(len(res) * 0.6)
        self.sigma = max(sig(res), sig(res[cut:]) if len(res) - cut >= 30 else 0.0)
        return self

    def residual_z(self, frame: pd.DataFrame) -> np.ndarray:
        y = frame[self.variable].to_numpy(dtype=float)
        X = self._design(frame)
        if self.cols:
            Z = (X - self.mean) / self.scale
            pred = self.intercept + Z @ self.coef
            d2 = np.einsum("ij,jk,ik->i", Z, self.precision, Z)
            infl = np.sqrt(1.0 + d2 / self.n_eff)
        else:
            pred, infl = np.full(len(y), self.intercept), np.ones(len(y))
        return (y - pred) / self.sigma / infl


# ---------------------------------------------------------------------------------------------- incidents
@dataclass
class _VarEpisode:
    variable: str
    onset: int
    end: int
    peak_ratio: float
    anomalies: list[Anomaly]


def _episodes(anoms: list[Anomaly], index: pd.DatetimeIndex, merge_gap: int = 5) -> list[_VarEpisode]:
    def row(ts: datetime) -> int:
        return int(min(max(index.searchsorted(pd.Timestamp(ts)), 0), len(index) - 1))

    by_var: dict[str, list[Anomaly]] = {}
    for a in anoms:
        by_var.setdefault(a.variable, []).append(a)
    out: list[_VarEpisode] = []
    for var, items in by_var.items():
        items = sorted(items, key=lambda a: a.onset_at)
        cur: _VarEpisode | None = None
        for a in items:
            o, e = row(a.onset_at), row(a.end_at)
            ratio = a.score / a.threshold if a.threshold else a.score
            if cur and o <= cur.end + merge_gap:
                cur.end, cur.peak_ratio = max(cur.end, e), max(cur.peak_ratio, ratio)
                cur.onset = min(cur.onset, o)
                cur.anomalies.append(a)
            else:
                if cur:
                    out.append(cur)
                cur = _VarEpisode(var, o, e, ratio, [a])
        if cur:
            out.append(cur)
    return out


def _cluster(eps: list[_VarEpisode], gap: int) -> list[list[_VarEpisode]]:
    clusters: list[list[_VarEpisode]] = []
    end = -10**9
    for ep in sorted(eps, key=lambda e: e.onset):
        if clusters and ep.onset <= end + gap:
            clusters[-1].append(ep)
            end = max(end, ep.end)
        else:
            clusters.append([ep])
            end = ep.end
    return clusters


# ------------------------------------------------------------------------------------------------ graph
def _adjacency(graph: CausalGraph, min_conf: float) -> dict[str, list[CausalEdge]]:
    adj: dict[str, list[CausalEdge]] = {}
    for e in graph.edges:
        if e.direction == "directed" and e.confidence >= min_conf:
            adj.setdefault(e.source, []).append(e)
    return adj


def _paths(adj: dict[str, list[CausalEdge]], start: str) -> dict[str, list[CausalEdge]]:
    """Shortest directed path (list of edges) from start to every reachable node."""
    found: dict[str, list[CausalEdge]] = {}
    q = deque([(start, [])])
    seen = {start}
    while q:
        node, path = q.popleft()
        for e in adj.get(node, []):
            if e.target not in seen:
                seen.add(e.target)
                found[e.target] = path + [e]
                q.append((e.target, path + [e]))
    return found


def _label(v: str) -> str:
    spec = VARIABLE_BY_NAME.get(v)
    return spec.description if spec else v


# ----------------------------------------------------------------------------------------------- ranking
def rank_root_causes(frame: pd.DataFrame, graph: CausalGraph, anomalies: list[Anomaly], baseline: np.ndarray,
                     cfg: CausalConfig | None = None) -> RootCauseReport:
    """Rank root-cause hypotheses per incident. No labels or ground truth are accepted."""
    cfg = cfg or CausalConfig()
    index = pd.DatetimeIndex(frame.index)
    min_rank = Severity(cfg.min_incident_severity).rank
    usable = [a for a in anomalies if a.variable in graph_nodes(graph) and a.severity.rank >= min_rank]
    multivariate = [a for a in anomalies if a.variable == "multivariate" and a.severity.rank >= min_rank]
    skipped = len(anomalies) - len(usable) - len(multivariate)
    w_s, w_p, w_g = cfg.weights.normalised()
    adj = _adjacency(graph, cfg.tentative_confidence)
    parents: dict[str, list[tuple[str, int]]] = {}
    for e in graph.edges:
        if e.direction == "directed" and e.confidence >= cfg.tentative_confidence:
            parents.setdefault(e.target, []).append((e.source, e.lag))
    models: dict[str, _Mechanism] = {}
    incidents: list[Incident] = []

    def model(v: str) -> _Mechanism:
        if v not in models:
            models[v] = _Mechanism(v, parents.get(v, [])).fit(frame, baseline)
        return models[v]

    for n, cluster in enumerate(_cluster(_episodes(usable, index), cfg.incident_gap_steps), start=1):
        start, end = min(e.onset for e in cluster), max(e.end for e in cluster)
        transient = (end - start + 1) < cfg.min_incident_steps
        variables = sorted({e.variable for e in cluster})
        onset = {v: min(e.onset for e in cluster if e.variable == v) for v in variables}
        ep_of = {v: [e for e in cluster if e.variable == v] for v in variables}
        mv_ids = [a.id for a in multivariate
                  if index.searchsorted(pd.Timestamp(a.onset_at)) <= end and index.searchsorted(pd.Timestamp(a.end_at)) >= start]
        scored: list[dict] = []
        for v in variables:
            try:
                z = model(v).residual_z(frame)
            except ValueError as exc:
                logger.warning("Skipping %s: %s", v, exc)
                continue
            seg = np.concatenate([z[e.onset: e.end + 1] for e in ep_of[v]])
            seg = seg[~np.isnan(seg)]
            shift = float(np.percentile(np.abs(seg), 75)) if len(seg) else 0.0
            signed = float(np.median(seg)) if len(seg) else 0.0
            S = min(1.0, shift / cfg.shift_saturation)
            paths = _paths(adj, v)
            desc = {d: p for d, p in paths.items() if d in variables}
            anc = [a for a in variables if a != v and v in _paths(adj, a)]
            early_anc = [a for a in anc if onset[a] < onset[v] - cfg.onset_tolerance_steps]
            consistent = [d for d in desc if onset[d] >= onset[v] - cfg.onset_tolerance_steps]
            P = (len(consistent) / len(desc)) if desc else 0.5
            if early_anc:
                P = min(P, 0.2)
            G = (len(desc) / (len(variables) - 1)) if len(variables) > 1 else 0.5
            stab = float(np.mean([np.prod([e.confidence for e in p]) for p in desc.values()])) if desc else 1.0
            score = w_s * S + w_p * P + w_g * G
            scored.append(dict(v=v, S=S, P=P, G=G, shift=shift, signed=signed, score=score, stab=stab, desc=desc,
                               early_anc=early_anc, consistent=consistent))
        exo = set(cfg.exogenous)
        if transient:
            scored = []  # isolated spikes are measurement glitches, not failures
        eligible = [s for s in scored if s["shift"] >= cfg.min_shift_z and not (s["v"] in exo and not s["desc"])]
        explained = sorted(s["v"] for s in scored if s not in eligible)
        scored = sorted(eligible, key=lambda d: (-d["score"], -d["shift"], d["v"]))
        scored = [s for s in scored if s["score"] >= cfg.min_candidate_score]
        hyps: list[RootCauseHypothesis] = []
        for rank, s in enumerate(scored[: cfg.top_k], start=1):
            nxt = scored[rank]["score"] if rank < len(scored) else 0.0
            margin = min(1.0, max(0.0, (s["score"] - nxt) / 0.2))
            conf = float(np.clip(s["score"] * (0.6 + 0.4 * s["stab"]) * (0.7 + 0.3 * margin), 0, 1))
            hyps.append(_hypothesis(rank, s, scored, ep_of, onset, index, cfg, conf, graph, adj, variables))
        incidents.append(Incident(
            id=f"incident_{n}", start=index[start].to_pydatetime(), end=index[end].to_pydatetime(),
            anomalous_variables=variables, n_anomalies=sum(len(e.anomalies) for e in cluster),
            max_severity=max((a.severity for e in cluster for a in e.anomalies), key=lambda s: s.rank).value,
            multivariate_anomaly_ids=mv_ids, hypotheses=hyps, explained_variables=explained,
            kind="failure" if hyps else ("transient" if transient else "operating_condition_change" if all(v in exo for v in variables) else "unexplained"),
            note=None if hyps else ("Spike lasting fewer than min_incident_steps rows: treated as a transient glitch, not a failure." if transient else "Only plant inputs deviated and nothing downstream responded: treated as an operating-condition "
                                    "change (e.g. planned shutdown), not a failure." if all(v in exo for v in variables) else
                                    "No variable deviates from what its discovered causes predict by more than min_shift_z; "
                                    "the anomalies look fully explained by upstream variables or by graph gaps. No hypothesis is offered.")))
    return RootCauseReport(incidents=incidents, weights={"mechanism_shift": w_s, "onset_precedence": w_p,
                                                         "downstream_coverage": w_g},
                           method_note=METHOD_NOTE, skipped_anomalies=skipped)


def graph_nodes(graph: CausalGraph) -> set[str]:
    return {n.id for n in graph.nodes}


def _hypothesis(rank: int, s: dict, scored: list[dict], ep_of: dict, onset: dict, index: pd.DatetimeIndex,
                cfg: CausalConfig, conf: float, graph: CausalGraph, adj: dict, variables: list[str]) -> RootCauseHypothesis:
    v = s["v"]
    ts = lambda r: index[r].to_pydatetime()
    supporting = [SupportingAnomaly(id=a.id, method=a.method, variable=a.variable, anomaly_type=a.anomaly_type.value,
                                    severity=a.severity.value, onset_at=a.onset_at, end_at=a.end_at)
                  for e in ep_of[v] for a in e.anomalies]
    downstream = []
    for d, path in sorted(s["desc"].items(), key=lambda kv: onset[kv[0]]):
        lag = sum(e.lag for e in path)
        delta = onset[d] - onset[v]
        downstream.append(DownstreamEffect(
            variable=d, path=[v] + [e.target for e in path], total_lag_steps=lag,
            path_confidence=round(float(np.prod([e.confidence for e in path])), 3), onset_at=ts(onset[d]),
            onset_lag_steps=int(delta), temporally_consistent=bool(delta >= -cfg.onset_tolerance_steps)))
    temporal = [f"{v} began deviating at {ts(onset[v]).isoformat()}."]
    for d in downstream:
        temporal.append(f"{d.variable} began {d.onset_lag_steps:+d} steps relative to {v} "
                        f"(graph path implies about +{d.total_lag_steps} steps): "
                        f"{'consistent' if d.temporally_consistent else 'INCONSISTENT'} with {v} acting first.")
    for a in s["early_anc"]:
        temporal.append(f"Upstream variable {a} started {onset[v] - onset[a]} steps earlier, so {v} may be an effect of it.")
    graph_ev = [f"{e.source} -> {e.target} (lag {e.lag}, confidence {e.confidence:.2f}, {e.status})"
                for d in s["desc"].values() for e in d]
    if not graph_ev:
        graph_ev = ["No discovered outgoing edge reaches another anomalous variable in this incident."]
    shift_txt = (f"{abs(s['signed']):.1f} robust SD {'above' if s['signed'] > 0 else 'below'} what its discovered causes predict"
                 if s["shift"] >= 3 else "close to what its discovered causes predict")
    expl = (f"{_label(v)} is hypothesised as a root cause (score {s['score']:.2f}, confidence {conf:.2f}). "
            f"During the incident it was {shift_txt}; "
            + (f"{len(s['desc'])} of the other {len(variables) - 1} anomalous variables are downstream of it in the discovered graph. "
               if len(variables) > 1 else "it was the only anomalous variable. ")
            + "This is consistent with, not proof of, a causal role.")
    alts = []
    for o in scored:
        if o["v"] == v or o["score"] < s["score"] - 0.15:
            continue
        note = ("also shows an unexplained mechanism shift" if o["S"] >= 0.5 else "scores similarly")
        if o["v"] not in s["desc"] and v not in o["desc"]:
            note += "; no discovered path links it to this candidate, so both may share an unobserved cause"
        alts.append(Alternative(variable=o["v"], score=round(o["score"], 3), note=note))
    unc: list[str] = []
    if not s["desc"] and len(variables) > 1:
        unc.append("It explains no other anomaly through the graph; it could be a leaf effect or a sensor/measurement issue.")
    if not s["desc"] and len(variables) == 1:
        unc.append("Only one variable deviated and no physical knock-on effects were seen: a sensor fault is as likely as a process fault.")
    if s["S"] < 0.4:
        unc.append("Its own mechanism shift is small; it ranks high mainly through its position in the graph.")
    if any(a["note"].find("share an unobserved cause") >= 0 for a in [x.model_dump() for x in alts]):
        unc.append("Several candidates deviate independently; a hidden common cause cannot be excluded.")
    if s["stab"] < 0.7:
        unc.append("Some graph edges supporting this hypothesis were unstable under resampling.")
    return RootCauseHypothesis(
        rank=rank, root_variable=v, label=_label(v), score=round(s["score"], 3), confidence=round(conf, 3),
        components={"mechanism_shift": round(s["S"], 3), "onset_precedence": round(s["P"], 3),
                    "downstream_coverage": round(s["G"], 3)},
        mechanism_shift_z=round(s["signed"], 2), onset_at=ts(onset[v]), supporting_anomalies=supporting,
        downstream=downstream, temporal_evidence=temporal, graph_evidence=graph_ev, explanation=expl,
        alternatives=alts, uncertainty=unc)
