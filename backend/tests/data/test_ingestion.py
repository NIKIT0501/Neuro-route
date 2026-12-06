import io

import numpy as np
import pandas as pd
import pytest

from app.core.errors import BadRequestError, NotFoundError, ValidationFailedError
from app.data.ingestion.pipeline import read_csv_bytes, run_pipeline
from app.data.ingestion.quality import check_leakage
from app.data.generators.industrial import LABEL_COLUMNS
from app.data.storage.files import DatasetStorage
from app.schemas.dataset import GenerateRequest


def _csv(n: int = 60, **overrides) -> bytes:
    ts = pd.date_range("2026-01-01", periods=n, freq="60s")
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"timestamp": ts, "temp": 50 + rng.normal(size=n), "flow": 10 + rng.normal(size=n)})
    for k, v in overrides.items():
        df[k] = v
    return df.to_csv(index=False).encode()


# --------------------------------------------------------------- quality report
def test_quality_report_contents(generated, pipeline):
    q = pipeline.quality
    assert q.total_observations >= 10_000 and q.n_variables == 11 and q.n_events == len(generated.events)
    assert q.raw_rows == q.total_observations + 5
    assert q.duplicate_records == 5 and q.duplicate_timestamps == 5
    assert q.missing_values_total_raw == sum(q.missing_values_raw.values()) > 0
    assert q.timestamp_coverage.coverage == 1.0 and q.timestamp_coverage.regular
    assert q.timestamp_coverage.step_seconds == 60.0
    assert q.has_labels
    parts = (q.normal_observations + q.abnormal_observations
             + q.maintenance_observations + q.transition_observations)
    assert parts == q.total_observations
    assert q.abnormal_observations == int(generated.labels["is_abnormal"].sum())
    assert set(q.scenario_distribution) >= {"normal", "maintenance", "multi_fault", "sensor_malfunction"}
    assert sum(q.scenario_distribution.values()) == q.total_observations
    assert q.event_distribution == {k: int(v) for k, v in generated.events["event_type"].value_counts().items()}
    assert q.leakage_checks.passed


def test_leakage_check_detects_problems():
    assert check_leakage(["a"], ["a__lag_1"], list(LABEL_COLUMNS)).passed
    bad = check_leakage(["a", "is_abnormal"], ["scenario__lag_1"], list(LABEL_COLUMNS))
    assert not bad.passed
    assert bad.label_columns_in_metrics == ["is_abnormal"]
    assert bad.label_columns_in_features == ["scenario__lag_1"]


def test_upload_pipeline_without_labels():
    result = run_pipeline(read_csv_bytes(_csv(), "metrics"))
    q = result.quality
    assert not q.has_labels and q.normal_observations is None
    assert q.total_observations == 60 and list(result.clean.columns) == ["temp", "flow"]
    assert not any(c.startswith("health__") for c in result.features.columns)


# ----------------------------------------------------------- malformed input
def test_empty_and_garbage_inputs_are_rejected_safely():
    with pytest.raises(BadRequestError):
        read_csv_bytes(b"", "metrics")
    with pytest.raises(BadRequestError):
        read_csv_bytes(b"   \n  ", "metrics")
    with pytest.raises(BadRequestError):
        read_csv_bytes(b"\xff\xfe\x00\x81\x80binary\xff", "metrics")
    with pytest.raises(BadRequestError):
        read_csv_bytes(b'a,b\n1,2,3,4\n"unterminated', "metrics")


def test_missing_timestamp_and_bad_values_fail_validation():
    with pytest.raises(ValidationFailedError) as exc:
        run_pipeline(pd.read_csv(io.BytesIO(_csv()), usecols=["temp", "flow"]))
    assert exc.value.issues[0]["code"] == "missing_required_column"
    bad = pd.read_csv(io.BytesIO(_csv(temp="oops")))
    with pytest.raises(ValidationFailedError):
        run_pipeline(bad)
    with pytest.raises(ValidationFailedError):
        run_pipeline(pd.DataFrame({"timestamp": ["x"] * 30, "a": range(30)}))


def test_messy_but_repairable_input_is_cleaned():
    df = pd.read_csv(io.BytesIO(_csv(80)))
    df = pd.concat([df, df.iloc[[3]]])  # duplicate
    df.loc[10, "temp"] = np.nan
    df.loc[11, "flow"] = np.inf
    result = run_pipeline(df.sample(frac=1.0, random_state=0))
    assert result.clean.isna().sum().sum() == 0
    assert result.cleaning.duplicate_timestamps_removed == 1
    assert result.quality.validation_warnings


def test_bad_events_file_is_rejected():
    metrics = read_csv_bytes(_csv(), "metrics")
    with pytest.raises(ValidationFailedError):
        run_pipeline(metrics, pd.DataFrame({"foo": [1]}))


# --------------------------------------------------------------------- storage
def test_storage_rejects_path_traversal(tmp_path):
    storage = DatasetStorage(tmp_path)
    for bad in ["../etc/passwd", "ds_../x", "ds_XYZ", "", "ds_123"]:
        with pytest.raises(NotFoundError):
            storage.path("metrics", bad)
    good = storage.new_id()
    assert storage.path("metrics", good).parent == tmp_path / "raw"


# --------------------------------------------------------------------- service
def test_generate_registers_and_persists(service, tmp_path):
    ds = service.generate(GenerateRequest(seed=3, n_steps=3000, name="demo"))
    assert ds.n_rows == 3000 and ds.has_ground_truth and ds.source == "synthetic" and ds.name == "demo"
    assert {v.name for v in ds.variables} >= {"motor_temp_c", "production_output_upm"}
    assert next(v for v in ds.variables if v.name == "production_output_upm").role == "kpi"
    for kind in ("metrics", "events", "labels", "processed", "metadata"):
        assert service.storage.exists(kind, ds.id)
    assert [d.id for d in service.list_datasets().items] == [ds.id]
    assert service.get(ds.id).scenarios


def test_service_generation_is_reproducible(service):
    a = service.generate(GenerateRequest(seed=11, n_steps=3000))
    b = service.generate(GenerateRequest(seed=11, n_steps=3000))
    assert a.id != b.id
    ra = service.storage.read_csv("metrics", a.id)
    rb = service.storage.read_csv("metrics", b.id)
    pd.testing.assert_frame_equal(ra, rb)
    pa = service.storage.read_csv("processed", a.id)
    pb = service.storage.read_csv("processed", b.id)
    pd.testing.assert_frame_equal(pa, pb)


def test_upload_registers_dataset(service):
    ds = service.ingest_upload("my data", _csv(), None)
    assert ds.source == "upload" and not ds.has_ground_truth and ds.n_variables == 2
    with pytest.raises(NotFoundError):
        service.ground_truth(ds.id)
    stats = service.statistics(ds.id)
    assert stats.variables["temp"].count == 60
    assert service.preview(ds.id, "processed", 5, 0).total_rows == 60


def test_delete_removes_everything(service):
    ds = service.generate(GenerateRequest(seed=2, n_steps=2500))
    service.delete(ds.id)
    assert service.list_datasets().items == []
    assert not service.storage.exists("processed", ds.id)
    with pytest.raises(NotFoundError):
        service.get(ds.id)


def test_generate_rejects_invalid_config_as_bad_request(service):
    bad = GenerateRequest.model_construct(name=None, seed=1, n_steps=2000, step_seconds=60,
                                          scenarios=["unknown"], inject_quality_issues=True)
    with pytest.raises(BadRequestError):
        service.generate(bad)
