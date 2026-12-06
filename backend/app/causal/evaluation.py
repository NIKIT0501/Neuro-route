"""Evaluation of the discovered graph and root-cause ranking against the Phase 2 ground truth.

This module is the only place the ground truth is read. It runs after inference, takes plain dicts, and nothing
in `discovery.py` / `rootcause.py` imports it, so the truth cannot leak into inference.
"""

from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.causal import baselines
from app.causal.config import CausalConfig
from app.causal.graph import CausalGraph
from app.causal.rootcause import RootCauseReport

LIMITATIONS = [
    "The data is synthetic, linear and Gaussian, which is close to the assumptions of the discovery method; "
    "real plants will score lower.",
    "Truth edges with small effects relative to noise (e.g. motor_rpm -> sensors that are mostly driven by the same "
    "slow load) cannot be separated from the load -> rpm chain in normal operation; some are missed.",
    "Edges via a slowly varying input are lag-ambiguous: several lags carry nearly the same information, so lag "
    "accuracy is lower than skeleton accuracy.",
    "Only 5 fault episodes per dataset: root-cause metrics are noisy; use several seeds.",
    "Defaults (min_strength, screening) were tuned on seeds 42, 7 and 2024; use held-out seeds for unbiased numbers.",
    "Observational data cannot rule out hidden common causes. A latent fault that shifts two sensors looks like "
    "two independent root causes.",
    "Ground-truth root causes are latent fault nodes; they are scored through the observed sensors they act on "
    "(their direct effects), because latent nodes are never observed.",
]


class GraphMetrics(BaseModel):
    method: str
    n_edges: int
    n_true_edges: int
    skeleton_precision: float
    skeleton_recall: float
    skeleton_f1: float
    directed_precision: float
    directed_recall: float
    directed_f1: float
    shd: int
    direction_accuracy: float | None = None
    lag_accuracy: float | None = None
    lag_within_one: float | None = None
    false_edges: list[str]
    missed_edges: list[str]
    wrong_direction: list[str]


class RankedEpisode(BaseModel):
    episode_id: int | str
    name: str
    true_roots: list[str]
    incident_id: str | None
    ranked: list[str]
    reciprocal_rank: float
    top1_hit: bool
    top3_hit: bool
    fault_recall_at_3: float
    baseline_most_anomalous_rank: int | None
    baseline_earliest_onset_rank: int | None


class RootCauseMetrics(BaseModel):
    n_episodes: int
    episodes_with_incident: int
    top1_accuracy: float
    top3_accuracy: float
    mean_reciprocal_rank: float
    mean_fault_recall_at_3: float
    baseline_most_anomalous_top1: float
    baseline_earliest_onset_top1: float
    baseline_most_anomalous_mrr: float
    baseline_earliest_onset_mrr: float
    hypothesis_precision: float
    baseline_list_precision: float
    false_incidents: int
    per_episode: list[RankedEpisode]


class CausalEvaluation(BaseModel):
    graphs: list[GraphMetrics]
    root_cause: RootCauseMetrics | None
    limitations: list[str] = LIMITATIONS


def truth_edges(ground_truth: dict[str, Any], variables: list[str]) -> list[dict[str, Any]]:
    """Observed-to-observed physical edges only (fault and measurement edges involve latent nodes)."""
    vs = set(variables)
    return [e for e in ground_truth["edges"]
            if e["type"] == "physical" and e["source"] in vs and e["target"] in vs]


def graph_metrics(found: list[dict], truth: list[dict], method: str) -> GraphMetrics:
    t_dir = {(e["source"], e["target"]): e["lag"] for e in truth}
    t_skel = {frozenset(k) for k in t_dir}
    f_skel: dict[frozenset, list[dict]] = {}
    for e in found:
        f_skel.setdefault(frozenset((e["source"], e["target"])), []).append(e)
    tp_skel = [k for k in f_skel if k in t_skel]
    directed_hits, wrong_dir, lag_pairs = [], [], []
    for k in tp_skel:
        for e in f_skel[k]:
            if e["direction"] == "undirected":
                continue
            if (e["source"], e["target"]) in t_dir:
                directed_hits.append(e)
                lag_pairs.append((e["lag"], t_dir[(e["source"], e["target"])]))
            else:
                wrong_dir.append(f"{e['source']}->{e['target']}")
    n_f, n_t = len(f_skel), len(t_skel)
    sp = len(tp_skel) / n_f if n_f else 0.0
    sr = len(tp_skel) / n_t if n_t else 0.0
    dh = {(e["source"], e["target"]) for e in directed_hits}
    n_f_dir = sum(1 for e in found if e["direction"] != "undirected")
    dp = len(dh) / n_f_dir if n_f_dir else 0.0
    dr = len(dh) / len(t_dir) if t_dir else 0.0
    f1 = lambda p, r: 2 * p * r / (p + r) if p + r else 0.0
    extra = n_f - len(tp_skel)
    missing = n_t - len(tp_skel)
    # undirected matched skeleton edges count as half-wrong in SHD (orientation unresolved)
    und = sum(1 for k in tp_skel if all(e["direction"] == "undirected" for e in f_skel[k]))
    shd = extra + missing + len({frozenset((a.split("->")[0], a.split("->")[1])) for a in wrong_dir}) + und
    pairs = len(directed_hits) + len(wrong_dir)
    return GraphMetrics(
        method=method, n_edges=len(found), n_true_edges=len(t_dir), skeleton_precision=round(sp, 3),
        skeleton_recall=round(sr, 3), skeleton_f1=round(f1(sp, sr), 3), directed_precision=round(dp, 3),
        directed_recall=round(dr, 3), directed_f1=round(f1(dp, dr), 3), shd=int(shd),
        direction_accuracy=round(len(directed_hits) / pairs, 3) if pairs else None,
        lag_accuracy=round(float(np.mean([a == b for a, b in lag_pairs])), 3) if lag_pairs else None,
        lag_within_one=round(float(np.mean([abs(a - b) <= 1 for a, b in lag_pairs])), 3) if lag_pairs else None,
        false_edges=sorted("--".join(sorted(k)) for k in f_skel if k not in t_skel),
        missed_edges=sorted(f"{a}->{b}" for (a, b) in t_dir if frozenset((a, b)) not in f_skel),
        wrong_direction=sorted(wrong_dir))


def root_cause_metrics(report: RootCauseReport, ground_truth: dict[str, Any], anomalies_by_incident: dict[str, dict],
                       observed: list[str]) -> RootCauseMetrics:
    """Match incidents to ground-truth episodes by time overlap, then score the ranking."""
    obs = set(observed)
    per: list[RankedEpisode] = []
    used: set[str] = set()
    for ep in ground_truth["episodes"]:
        if not ep["faults"]:
            continue  # fault-free episodes (maintenance only) are checked through `false_incidents`
        e_start, e_end = pd.Timestamp(ep["start"]), pd.Timestamp(ep["maintenance_start"])
        faults = [{x for x in f["direct_effects"] if x in obs} for f in ep["faults"]]
        roots = sorted(set().union(*faults)) if faults else []
        best, best_ov = None, pd.Timedelta(0)
        for inc in report.incidents:
            ov = min(pd.Timestamp(inc.end), e_end) - max(pd.Timestamp(inc.start), e_start)
            if ov > best_ov:
                best, best_ov = inc, ov
        if best is None:
            per.append(RankedEpisode(episode_id=ep["episode_id"], name=ep["name"], true_roots=roots, incident_id=None,
                                     ranked=[], reciprocal_rank=0.0, top1_hit=False, top3_hit=False,
                                     fault_recall_at_3=0.0, baseline_most_anomalous_rank=None,
                                     baseline_earliest_onset_rank=None))
            continue
        used.add(best.id)
        ranked = [h.root_variable for h in best.hypotheses]
        rr = next((1.0 / (i + 1) for i, v in enumerate(ranked) if v in roots), 0.0)
        top3 = set(ranked[:3])
        rec3 = float(np.mean([bool(f & top3) for f in faults])) if faults else 0.0
        info = anomalies_by_incident.get(best.id, {})
        per.append(RankedEpisode(
            episode_id=ep["episode_id"], name=ep["name"], true_roots=roots, incident_id=best.id, ranked=ranked,
            reciprocal_rank=round(rr, 3), top1_hit=bool(ranked and ranked[0] in roots),
            top3_hit=bool(top3 & set(roots)), fault_recall_at_3=round(rec3, 3),
            baseline_most_anomalous_rank=_rank(info.get("by_peak", []), roots),
            baseline_earliest_onset_rank=_rank(info.get("by_onset", []), roots)))
    hit = [p for p in per if p.incident_id]
    n = len(per) or 1

    def mrr(key: str) -> float:
        return float(np.mean([1.0 / getattr(p, key) if getattr(p, key) else 0.0 for p in per])) if per else 0.0

    return RootCauseMetrics(
        n_episodes=len(per), episodes_with_incident=len(hit),
        top1_accuracy=round(sum(p.top1_hit for p in per) / n, 3), top3_accuracy=round(sum(p.top3_hit for p in per) / n, 3),
        mean_reciprocal_rank=round(float(np.mean([p.reciprocal_rank for p in per])) if per else 0.0, 3),
        mean_fault_recall_at_3=round(float(np.mean([p.fault_recall_at_3 for p in per])) if per else 0.0, 3),
        baseline_most_anomalous_top1=round(sum(p.baseline_most_anomalous_rank == 1 for p in per) / n, 3),
        baseline_earliest_onset_top1=round(sum(p.baseline_earliest_onset_rank == 1 for p in per) / n, 3),
        baseline_most_anomalous_mrr=round(mrr("baseline_most_anomalous_rank"), 3),
        baseline_earliest_onset_mrr=round(mrr("baseline_earliest_onset_rank"), 3),
        hypothesis_precision=round(_precision(per, report, "hyp"), 3),
        baseline_list_precision=round(_precision(per, report, "base"), 3),
        false_incidents=len([i for i in report.incidents if i.id not in used and i.kind == "failure"]), per_episode=per)


def _precision(per: list[RankedEpisode], report: RootCauseReport, which: str) -> float:
    """Share of listed candidates that are true roots: our hypotheses vs 'every anomalous sensor is a candidate'."""
    by_id = {i.id: i for i in report.incidents}
    vals = []
    for p in per:
        inc = by_id.get(p.incident_id or "")
        if not inc:
            continue
        listed = [h.root_variable for h in inc.hypotheses] if which == "hyp" else list(inc.anomalous_variables)
        if listed:
            vals.append(sum(v in p.true_roots for v in listed) / len(listed))
    return float(np.mean(vals)) if vals else 0.0


def _rank(ordered: list[str], roots: list[str]) -> int | None:
    for i, v in enumerate(ordered):
        if v in roots:
            return i + 1
    return None


def naive_rankings(anomalies, index: pd.DatetimeIndex, report: RootCauseReport) -> dict[str, dict]:
    """Baseline rankings computed from the same anomalies: 'most anomalous sensor' and 'earliest onset'."""
    out: dict[str, dict] = {}
    for inc in report.incidents:
        lo, hi = pd.Timestamp(inc.start), pd.Timestamp(inc.end)
        mine = [a for a in anomalies if a.variable in inc.anomalous_variables
                and pd.Timestamp(a.end_at) >= lo and pd.Timestamp(a.onset_at) <= hi]
        peak: dict[str, float] = {}
        first: dict[str, pd.Timestamp] = {}
        for a in mine:
            peak[a.variable] = max(peak.get(a.variable, 0.0), a.score / a.threshold if a.threshold else a.score)
            t = pd.Timestamp(a.onset_at)
            first[a.variable] = min(first.get(a.variable, t), t)
        out[inc.id] = {"by_peak": sorted(peak, key=lambda v: -peak[v]), "by_onset": sorted(first, key=lambda v: first[v])}
    return out


def evaluate_all(frame: pd.DataFrame, mask: np.ndarray, graph: CausalGraph, roots: RootCauseReport, anomalies: list,
                 truth: dict[str, Any], cfg: CausalConfig) -> CausalEvaluation:
    """Score the graph (vs two naive baselines) and the root-cause ranking against the ground truth."""
    names = [n.id for n in graph.nodes]
    te = truth_edges(truth, names)
    supported = [e for e in graph.edges if e.status == "supported"]
    graphs = [graph_metrics(baselines.edges_to_dicts(graph.edges), te, "pcmci_lite"),
              graph_metrics(baselines.edges_to_dicts(supported), te, "pcmci_lite (supported only)"),
              graph_metrics(baselines.granger_baseline(frame, mask, cfg), te, "granger (pairwise baseline)"),
              graph_metrics(baselines.correlation_baseline(frame, mask), te, "correlation >= 0.6 (baseline)")]
    naive = naive_rankings(anomalies, pd.DatetimeIndex(frame.index), roots)
    return CausalEvaluation(graphs=graphs, root_cause=root_cause_metrics(roots, truth, naive, names))


def to_markdown(ev: CausalEvaluation) -> str:
    lines = ["| Method | Edges | Skel P | Skel R | Skel F1 | Dir F1 | SHD | Dir acc | Lag acc | Lag ±1 |", "|---|---|---|---|---|---|---|---|---|---|"]
    fmt = lambda x: "-" if x is None else f"{x:.2f}"
    for g in ev.graphs:
        lines.append(f"| {g.method} | {g.n_edges} | {g.skeleton_precision:.2f} | {g.skeleton_recall:.2f} | {g.skeleton_f1:.2f} | "
                     f"{g.directed_f1:.2f} | {g.shd} | {fmt(g.direction_accuracy)} | {fmt(g.lag_accuracy)} | {fmt(g.lag_within_one)} |")
    if ev.root_cause:
        r = ev.root_cause
        lines += ["", "| Root-cause ranking | Top-1 | Top-3 | MRR | Candidate-list precision |", "|---|---|---|---|---|",
                  f"| This engine | {r.top1_accuracy:.2f} | {r.top3_accuracy:.2f} | {r.mean_reciprocal_rank:.2f} | {r.hypothesis_precision:.2f} |",
                  f"| Most anomalous sensor | {r.baseline_most_anomalous_top1:.2f} | - | {r.baseline_most_anomalous_mrr:.2f} | {r.baseline_list_precision:.2f} |",
                  f"| Earliest onset | {r.baseline_earliest_onset_top1:.2f} | - | {r.baseline_earliest_onset_mrr:.2f} | {r.baseline_list_precision:.2f} |",
                  "", f"Episodes with a matching incident: {r.episodes_with_incident}/{r.n_episodes}; false incidents: {r.false_incidents}.", "",
                  "| Episode | True roots | Ranked | RR |", "|---|---|---|---|"]
        for p in r.per_episode:
            lines.append(f"| {p.name} | {', '.join(p.true_roots)} | {', '.join(p.ranked[:4]) or '-'} | {p.reciprocal_rank:.2f} |")
    return "\n".join(lines)
