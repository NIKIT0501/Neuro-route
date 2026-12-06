import inspect

import numpy as np
import pandas as pd
import pytest

from app.anomaly.detectors import sklearn_available
from app.anomaly.engine import AnomalyEngine, EngineError
from app.data.generators.industrial import LABEL_COLUMNS
from tests.anomaly.conftest import CORE, TRAIN, make_engine, make_frame, run_engine

ALL = CORE + (["iforest"] if sklearn_available() else [])


def test_engine_has_no_label_input():
    """The engine's public interface cannot receive ground-truth labels."""
    for fn in (AnomalyEngine.fit, AnomalyEngine.run, AnomalyEngine.detect, AnomalyEngine.__init__):
        names = set(inspect.signature(fn).parameters)
        assert not names & {"labels", "label", "y", "ground_truth", "is_abnormal"}, fn.__name__


def test_service_gives_the_engine_only_metrics_and_features(service, anomaly_service):
    """The service hands the engine only metric columns and Phase 2 features."""
    from app.schemas.dataset import GenerateRequest

    ds = service.generate(GenerateRequest(seed=5, n_steps=2500))
    frame, features, labels, _ = anomaly_service._load(ds.id)
    for table in (frame, features):
        assert not set(table.columns) & set(LABEL_COLUMNS)
        assert not any(c.startswith(("fault_", "scenario", "is_abnormal", "episode")) for c in table.columns)
    assert labels is not None  # loaded for evaluation only


@pytest.mark.parametrize("method", ALL)
def test_detection_is_causal_truncating_the_future_changes_nothing(method):
    """Scores/alarms at time t are identical whether or not later data exist."""
    frame = make_frame(1200, seed=3)
    frame.iloc[700:760, :] += 6
    engine = make_engine([method]).fit(frame)
    full = engine.run(frame)
    for t in (650, 730, 900):
        part = engine.run(frame.iloc[: t + 1])
        pd.testing.assert_frame_equal(part.outputs[method].alarms.iloc[: t + 1], full.outputs[method].alarms.iloc[: t + 1])
        pd.testing.assert_frame_equal(part.outputs[method].scores, full.outputs[method].scores.iloc[: t + 1])


def test_future_data_cannot_alter_past_alarms_even_when_extreme():
    frame = make_frame(1200, seed=4)
    engine = make_engine(CORE).fit(frame)
    base = engine.run(frame)
    tampered = frame.copy()
    tampered.iloc[1000:, :] = tampered.iloc[1000:, :] * 5 + 300
    other = engine.run(tampered)
    for m in CORE:
        pd.testing.assert_frame_equal(base.outputs[m].alarms.iloc[:1000], other.outputs[m].alarms.iloc[:1000])


@pytest.mark.parametrize("method", ALL)
def test_fitting_uses_only_the_training_window(method):
    """Changing data after the training window leaves every fitted parameter unchanged."""
    frame = make_frame(1200, seed=6)
    tampered = frame.copy()
    tampered.iloc[TRAIN:, :] = tampered.iloc[TRAIN:, :] * 3 - 50
    a, b = make_engine([method]).fit(frame), make_engine([method]).fit(tampered)
    assert a.context.median_ == b.context.median_ and a.context.scale_ == b.context.scale_
    assert a.context.phi_ == b.context.phi_
    if method == "mahalanobis":
        np.testing.assert_array_equal(a.maha.precision_, b.maha.precision_)
        assert a.maha.threshold_ == b.maha.threshold_
    if method == "iforest":
        assert a.iforest.threshold_ == b.iforest.threshold_


def test_on_the_real_dataset_fitting_ignores_everything_after_the_window(pipeline):
    clean = pipeline.clean
    mutated = clean.copy()
    mutated.iloc[600:, :] = mutated.iloc[600:, :] * 2
    cfg_engine = lambda: AnomalyEngine(make_engine(CORE).config.model_copy(update={"train_steps": 500}))  # noqa: E731
    a, b = cfg_engine().fit(clean), cfg_engine().fit(mutated)
    assert a.context.scale_ == b.context.scale_ and a.maha.threshold_ == b.maha.threshold_


def test_must_fit_before_running_and_rejects_bad_input():
    with pytest.raises(EngineError):
        make_engine().run(make_frame())
    with pytest.raises(EngineError):
        make_engine().fit(pd.DataFrame())
    with pytest.raises(EngineError):
        make_engine().fit(make_frame().reset_index(drop=True))  # no timestamp index
    with pytest.raises(EngineError):
        AnomalyEngine(make_engine().config.model_copy(update={"train_steps": 5000})).fit(make_frame())
    with pytest.raises(EngineError):
        make_engine().fit(make_frame().astype(str))  # nothing numeric
    engine = make_engine().fit(make_frame())
    with pytest.raises(EngineError):
        engine.run(make_frame().drop(columns="a"))


@pytest.mark.parametrize("methods", [CORE, ALL])
def test_results_are_reproducible(methods):
    frame = make_frame(1400, seed=8)
    frame.iloc[800:850, :2] += 7
    r1 = run_engine(frame.copy(), methods)[1].report.model_dump()
    r2 = run_engine(frame.copy(), methods)[1].report.model_dump()
    assert r1 == r2 and r1["anomalies"]


def test_reproducible_on_the_pipeline_output(pipeline):
    def once():
        e = AnomalyEngine(make_engine(CORE).config.model_copy(update={"train_steps": None})).fit(pipeline.clean)
        return e.detect(pipeline.clean, pipeline.features).model_dump()

    assert once() == once()


def test_missing_sklearn_gives_a_clear_error(monkeypatch):
    monkeypatch.setattr("app.anomaly.engine.sklearn_available", lambda: False)
    with pytest.raises(EngineError, match="scikit-learn"):
        make_engine(["iforest"]).fit(make_frame())
