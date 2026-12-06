import numpy as np
import pandas as pd
import pytest

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import discover
from app.causal.evaluation import evaluate_all, graph_metrics, root_cause_metrics, truth_edges
from app.causal.rootcause import Incident, RootCauseHypothesis, RootCauseReport, rank_root_causes
from app.data.generators.ground_truth import build_edges

T = [{"source": "a", "target": "b", "lag": 1}, {"source": "b", "target": "c", "lag": 2}]


def f(s, t, lag=1, direction="directed"):
    return {"source": s, "target": t, "lag": lag, "direction": direction}


def test_perfect_graph():
    m = graph_metrics([f("a", "b"), f("b", "c", 2)], T, "x")
    assert (m.skeleton_precision, m.skeleton_recall, m.skeleton_f1, m.directed_f1, m.shd) == (1, 1, 1, 1, 0)
    assert m.direction_accuracy == 1 and m.lag_accuracy == 1 and m.false_edges == [] and m.missed_edges == []


def test_extra_and_missing_edges():
    m = graph_metrics([f("a", "b"), f("a", "c")], T, "x")
    assert m.skeleton_precision == 0.5 and m.skeleton_recall == 0.5
    assert m.shd == 2 and m.false_edges == ["a--c"] and m.missed_edges == ["b->c"]


def test_reversed_edge_counts_in_shd_and_direction_accuracy():
    m = graph_metrics([f("b", "a"), f("b", "c", 2)], T, "x")
    assert m.skeleton_f1 == 1 and m.shd == 1 and m.wrong_direction == ["b->a"]
    assert m.direction_accuracy == 0.5 and m.directed_precision == 0.5


def test_lag_accuracy_and_tolerance():
    m = graph_metrics([f("a", "b", 3), f("b", "c", 3)], T, "x")
    assert m.lag_accuracy == 0.0 and m.lag_within_one == 0.5


def test_undirected_edge_counts_in_skeleton_but_not_direction():
    m = graph_metrics([f("a", "b", 0, "undirected"), f("b", "c", 2)], T, "x")
    assert m.skeleton_recall == 1 and m.directed_recall == 0.5 and m.shd == 1


def test_empty_graph_has_zero_scores_without_errors():
    m = graph_metrics([], T, "x")
    assert m.skeleton_f1 == 0 and m.shd == 2 and m.direction_accuracy is None


def test_truth_edges_keep_only_observed_physical_edges(generated):
    names = [n["name"] for n in generated.ground_truth["nodes"] if n["kind"] == "observed"]
    te = truth_edges(generated.ground_truth, names)
    assert te and all(e["type"] == "physical" and not e["source"].startswith("fault_") for e in te)
    assert len(te) == len([e for e in build_edges() if e["type"] == "physical" and not e["source"].startswith("fault_")])


def hyp(var, rank):
    return RootCauseHypothesis(rank=rank, root_variable=var, label=var, score=0.5, confidence=0.5, components={},
                               supporting_anomalies=[], downstream=[], temporal_evidence=[], graph_evidence=[],
                               explanation="", alternatives=[], uncertainty=[])


def incident(id, start, end, ranked, kind="failure"):
    return Incident(id=id, start=pd.Timestamp(start), end=pd.Timestamp(end), anomalous_variables=ranked, n_anomalies=1,
                    max_severity="HIGH", hypotheses=[hyp(v, i + 1) for i, v in enumerate(ranked)], kind=kind)


TRUTH = {"episodes": [
    {"episode_id": 1, "name": "cooling", "start": "2026-01-01T00:00", "maintenance_start": "2026-01-01T10:00",
     "faults": [{"direct_effects": ["coolant_flow_lpm"]}]},
    {"episode_id": 2, "name": "bearing", "start": "2026-01-02T00:00", "maintenance_start": "2026-01-02T10:00",
     "faults": [{"direct_effects": ["motor_temp_c", "motor_vibration_mm_s"]}]},
    {"episode_id": 3, "name": "maintenance_only", "start": "2026-01-03T00:00", "maintenance_start": "2026-01-03T05:00", "faults": []},
]}
OBS = ["coolant_flow_lpm", "coolant_temp_c", "motor_temp_c", "motor_vibration_mm_s"]


def test_root_cause_metrics_rank_and_reciprocal_rank():
    rep = RootCauseReport(weights={}, method_note="", incidents=[
        incident("i1", "2026-01-01T01:00", "2026-01-01T05:00", ["coolant_flow_lpm", "coolant_temp_c"]),
        incident("i2", "2026-01-02T01:00", "2026-01-02T05:00", ["coolant_temp_c", "motor_vibration_mm_s"])])
    naive = {"i1": {"by_peak": ["coolant_temp_c", "coolant_flow_lpm"], "by_onset": ["coolant_flow_lpm"]},
             "i2": {"by_peak": ["coolant_temp_c", "motor_vibration_mm_s"], "by_onset": ["motor_vibration_mm_s"]}}
    m = root_cause_metrics(rep, TRUTH, naive, OBS)
    assert m.n_episodes == 2  # the fault-free episode is not ranked
    assert m.top1_accuracy == 0.5 and m.top3_accuracy == 1.0 and m.mean_reciprocal_rank == 0.75
    assert m.baseline_most_anomalous_top1 == 0.0 and m.baseline_earliest_onset_top1 == 1.0
    assert m.hypothesis_precision == pytest.approx(0.5) and m.baseline_list_precision == pytest.approx(0.5)
    assert m.false_incidents == 0


def test_missed_episode_and_false_incident():
    rep = RootCauseReport(weights={}, method_note="", incidents=[
        incident("i1", "2026-01-01T01:00", "2026-01-01T02:00", ["coolant_flow_lpm"]),
        incident("fa", "2026-01-03T01:00", "2026-01-03T02:00", ["motor_temp_c"]),            # during the fault-free episode
        incident("ok", "2026-01-04T01:00", "2026-01-04T02:00", [], kind="operating_condition_change")])
    m = root_cause_metrics(rep, TRUTH, {}, OBS)
    assert m.episodes_with_incident == 1 and m.per_episode[1].incident_id is None and m.per_episode[1].reciprocal_rank == 0
    assert m.false_incidents == 1  # only 'failure' incidents count; the operating-condition one does not


@pytest.fixture(scope="module")
def real(generated, pipeline):
    clean = pipeline.clean
    engine = AnomalyEngine(AnomalyConfig()).fit(clean)
    run = engine.run(clean, None)
    cfg = CausalConfig(n_bootstrap=15)
    mask = baseline_mask(pd.DatetimeIndex(clean.index), run.report.anomalies, np.asarray(run.guard), cfg.baseline_pad_steps)
    graph = discover(clean, mask, cfg)
    roots = rank_root_causes(clean, graph, run.report.anomalies, mask, cfg)
    return evaluate_all(clean, mask, graph, roots, run.report.anomalies, generated.ground_truth, cfg), graph, roots


def test_engine_beats_naive_graph_baselines_on_synthetic_data(real):
    ev, graph, _ = real
    by = {g.method: g for g in ev.graphs}
    mine = by["pcmci_lite"]
    assert mine.skeleton_f1 >= 0.75 and mine.directed_f1 >= 0.75
    assert mine.skeleton_f1 > by["granger (pairwise baseline)"].skeleton_f1 + 0.2
    assert mine.skeleton_f1 > by["correlation >= 0.6 (baseline)"].skeleton_f1 + 0.2
    assert mine.shd < by["granger (pairwise baseline)"].shd / 3
    assert mine.direction_accuracy >= 0.9 and mine.lag_within_one >= 0.9


def test_root_cause_ranking_quality_on_synthetic_data(real):
    ev, _, roots = real
    r = ev.root_cause
    assert r.n_episodes == 5 and r.top3_accuracy >= 0.8 and r.mean_reciprocal_rank >= 0.8
    assert r.hypothesis_precision > r.baseline_list_precision + 0.2  # shorter, purer candidate lists than 'all anomalous sensors'
    assert all(i.kind != "failure" or i.hypotheses for i in roots.incidents)


def test_limitations_are_reported(real):
    ev, _, _ = real
    text = " ".join(ev.limitations).lower()
    for phrase in ("synthetic", "hidden common cause", "lag-ambiguous", "tuned"):
        assert phrase in text
