import numpy as np
import pandas as pd
import pytest

from app.anomaly.results import Severity
from app.causal.config import CausalConfig, RootCauseWeights
from app.causal.discovery import discover
from app.causal.rootcause import rank_root_causes

from .conftest import cfg, fake_anomaly, make_scm

LO, HI = 3000, 3300


@pytest.fixture(scope="module")
def setup(scm_fault):
    mask = np.ones(len(scm_fault), dtype=bool)
    mask[LO - 150: HI + 400] = False  # the fault window is not part of the baseline
    c = cfg()
    graph = discover(scm_fault, mask, c)
    return scm_fault, mask, graph, c


def anomalies(df, x_lo=LO, y_lo=LO + 4, **kw):
    idx = df.index
    return [fake_anomaly(idx, "y", y_lo, HI + 10, score=90.0, id=1),  # downstream effect is the MOST anomalous
            fake_anomaly(idx, "x", x_lo, HI, score=30.0, id=2)]


def test_root_cause_is_not_simply_the_most_anomalous_sensor(setup):
    df, mask, graph, c = setup
    anoms = anomalies(df)
    most_anomalous = max(anoms, key=lambda a: a.score / a.threshold).variable
    assert most_anomalous == "y"
    report = rank_root_causes(df, graph, anoms, mask, c)
    inc = report.incidents[0]
    assert inc.kind == "failure" and inc.hypotheses[0].root_variable == "x"
    assert "y" in inc.explained_variables  # y moves a lot but is what its cause predicts


def test_hypothesis_carries_all_required_evidence(setup):
    df, mask, graph, c = setup
    h = rank_root_causes(df, graph, anomalies(df), mask, c).incidents[0].hypotheses[0]
    assert h.root_variable == "x" and 0 < h.confidence <= 1 and 0 < h.score <= 1
    assert [d.variable for d in h.downstream] == ["y"] and h.downstream[0].temporally_consistent is True
    assert h.downstream[0].path == ["x", "y"] and h.downstream[0].total_lag_steps == 2
    assert h.supporting_anomalies and h.supporting_anomalies[0].variable == "x"
    assert h.temporal_evidence and h.graph_evidence and h.alternatives is not None and h.uncertainty is not None
    assert set(h.components) == {"mechanism_shift", "onset_precedence", "downstream_coverage"}
    assert "consistent with, not proof" in h.explanation and "proves" not in h.explanation.lower()


def test_onset_after_downstream_effect_lowers_the_score(setup):
    df, mask, graph, c = setup
    normal = rank_root_causes(df, graph, anomalies(df), mask, c).incidents[0].hypotheses[0]
    late = rank_root_causes(df, graph, anomalies(df, x_lo=LO + 60, y_lo=LO), mask, c).incidents[0].hypotheses[0]
    assert normal.components["onset_precedence"] == 1.0
    assert late.components["onset_precedence"] == 0.0
    assert late.score < normal.score
    assert any("INCONSISTENT" in t for t in late.temporal_evidence)


def test_weights_are_configurable_and_normalised(setup):
    df, mask, graph, c = setup
    base = rank_root_causes(df, graph, anomalies(df), mask, c)
    only_shift = rank_root_causes(df, graph, anomalies(df), mask,
                                  c.model_copy(update={"weights": RootCauseWeights(mechanism_shift=1, onset_precedence=0, downstream_coverage=0)}))
    assert sum(base.weights.values()) == pytest.approx(1.0)
    assert only_shift.weights == {"mechanism_shift": 1.0, "onset_precedence": 0.0, "downstream_coverage": 0.0}
    h = only_shift.incidents[0].hypotheses[0]
    assert h.score == pytest.approx(h.components["mechanism_shift"], abs=1e-3)
    with pytest.raises(ValueError):
        RootCauseWeights(mechanism_shift=0, onset_precedence=0, downstream_coverage=0)


def test_single_anomalous_sensor_is_flagged_as_possible_sensor_fault(setup):
    df, mask, graph, c = setup
    inc = rank_root_causes(df, graph, [fake_anomaly(df.index, "x", LO, HI)], mask, c).incidents[0]
    h = inc.hypotheses[0]
    assert h.root_variable == "x" and any("sensor fault" in u for u in h.uncertainty)


def test_plant_input_change_without_downstream_response_is_not_a_failure(setup):
    df, mask, graph, c = setup
    inc = rank_root_causes(df, graph, [fake_anomaly(df.index, "w", 500, 530)], mask, c).incidents[0]
    assert inc.kind == "operating_condition_change" and inc.hypotheses == [] and "not a failure" in inc.note


def test_no_anomalies_gives_no_incidents(setup):
    df, mask, graph, c = setup
    assert rank_root_causes(df, graph, [], mask, c).incidents == []


def test_low_severity_anomalies_are_ignored(setup):
    df, mask, graph, c = setup
    low = [fake_anomaly(df.index, "x", LO, HI, severity=Severity.LOW)]
    assert rank_root_causes(df, graph, low, mask, c).incidents == []
    assert rank_root_causes(df, graph, low, mask, cfg(min_incident_severity="LOW")).incidents


def test_separate_episodes_become_separate_incidents(setup):
    df, mask, graph, c = setup
    anoms = anomalies(df) + [fake_anomaly(df.index, "x", 1000, 1100, id=3)]
    report = rank_root_causes(df, graph, anoms, mask, c)
    assert len(report.incidents) == 2 and report.incidents[0].start < report.incidents[1].start


def test_ranking_is_reproducible(setup):
    df, mask, graph, c = setup
    a = rank_root_causes(df, graph, anomalies(df), mask, c).model_dump()
    b = rank_root_causes(df, graph, anomalies(df), mask, c).model_dump()
    assert a == b


def test_shared_hidden_cause_is_flagged_as_uncertainty():
    """Two unrelated sensors that both shift: neither can be tied to the other, so a hidden cause is flagged."""
    df = make_scm(x_shift=(3000, 3300, 8.0))
    df["a"] = df["a"] + np.r_[np.zeros(3000), 6 * np.ones(300), np.zeros(len(df) - 3300)]
    mask = np.ones(len(df), dtype=bool)
    mask[2850:3700] = False
    c = cfg()
    graph = discover(df, mask, c)
    anoms = [fake_anomaly(df.index, "x", 3000, 3300, id=1), fake_anomaly(df.index, "a", 3000, 3300, id=2)]
    inc = rank_root_causes(df, graph, anoms, mask, c).incidents[0]
    assert {h.root_variable for h in inc.hypotheses} == {"x", "a"}
    for h in inc.hypotheses:
        assert any("hidden common cause cannot be excluded" in u for u in h.uncertainty)
        assert any("share an unobserved cause" in alt.note for alt in h.alternatives)


def test_missing_values_do_not_break_ranking(setup):
    df, mask, graph, c = setup
    noisy = df.copy()
    noisy.loc[noisy.sample(frac=0.02, random_state=1).index, "x"] = np.nan
    inc = rank_root_causes(noisy, graph, anomalies(df), mask, c).incidents[0]
    assert inc.hypotheses[0].root_variable == "x"


def test_configuration_errors_are_clear():
    with pytest.raises(ValueError):
        CausalConfig(min_incident_severity="x")
    with pytest.raises(ValueError):
        CausalConfig(top_k=0)


def test_isolated_spike_is_a_transient_not_a_failure(setup):
    df, mask, graph, c = setup
    inc = rank_root_causes(df, graph, [fake_anomaly(df.index, "x", 1500, 1501)], mask, c).incidents[0]
    assert inc.kind == "transient" and inc.hypotheses == [] and "glitch" in inc.note
    longer = rank_root_causes(df, graph, [fake_anomaly(df.index, "x", 1500, 1501)], mask, cfg(min_incident_steps=1)).incidents[0]
    assert longer.kind in ("failure", "unexplained", "operating_condition_change")
