import pytest

from app.anomaly.detectors import sklearn_available

DS = "/api/v1/datasets"
RUNS = "/api/v1/anomaly-runs"


@pytest.fixture()
def dataset_id(aclient):
    r = aclient.post(f"{DS}/generate", json={"seed": 11, "n_steps": 4000})
    assert r.status_code == 201
    return r.json()["id"]


@pytest.fixture()
def run_id(aclient, dataset_id):
    r = aclient.post(f"{DS}/{dataset_id}/anomaly-runs", json={})
    assert r.status_code == 201, r.text
    return r.json()["run_id"]


def test_run_detection_returns_summary(aclient, dataset_id):
    r = aclient.post(f"{DS}/{dataset_id}/anomaly-runs", json={})
    body = r.json()
    assert r.status_code == 201 and body["run_id"].startswith("run_")
    assert body["methods"] == ["robust_z", "cusum", "mahalanobis"]
    assert body["train_steps"] == 200  # default: 5% of 4000 rows
    assert body["n_anomalies"] > 0 and body["has_evaluation"] and body["notes"]
    assert set(body["thresholds"]) == {"robust_z", "cusum", "mahalanobis"}
    assert aclient.post(f"{DS}/{dataset_id}/anomaly-runs").status_code == 201  # body is optional


def test_get_run_and_list_runs(aclient, dataset_id, run_id):
    assert aclient.get(f"{RUNS}/{run_id}").json()["dataset_id"] == dataset_id
    items = aclient.get(f"{DS}/{dataset_id}/anomaly-runs").json()["items"]
    assert [i["run_id"] for i in items] == [run_id]


def test_anomaly_listing_pagination_and_sorting(aclient, run_id):
    first = aclient.get(f"{RUNS}/{run_id}/anomalies", params={"limit": 3}).json()
    assert first["total"] >= 3 and len(first["items"]) == 3 and first["limit"] == 3
    second = aclient.get(f"{RUNS}/{run_id}/anomalies", params={"limit": 3, "offset": 3}).json()
    assert {a["id"] for a in first["items"]}.isdisjoint(a["id"] for a in second["items"])
    times = [a["detected_at"] for a in first["items"]]
    assert times == sorted(times)
    by_sev = aclient.get(f"{RUNS}/{run_id}/anomalies", params={"sort": "severity", "limit": 5}).json()["items"]
    ranks = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    assert [ranks.index(a["severity"]) for a in by_sev] == sorted((ranks.index(a["severity"]) for a in by_sev), reverse=True)
    assert aclient.get(f"{RUNS}/{run_id}/anomalies", params={"offset": 10_000}).json()["items"] == []


def test_filters(aclient, run_id):
    url = f"{RUNS}/{run_id}/anomalies"
    allp = aclient.get(url, params={"limit": 500}).json()
    crit = aclient.get(url, params={"severity": "CRITICAL", "limit": 500}).json()
    assert 0 < crit["total"] <= allp["total"] and all(a["severity"] == "CRITICAL" for a in crit["items"])
    multi = aclient.get(url, params={"severity": ["HIGH", "CRITICAL"], "limit": 500}).json()
    assert {a["severity"] for a in multi["items"]} <= {"HIGH", "CRITICAL"}
    atleast = aclient.get(url, params={"min_severity": "HIGH", "limit": 500}).json()
    assert atleast["total"] == multi["total"]
    sensor = aclient.get(url, params={"variable": "motor_temp_c", "limit": 500}).json()
    assert sensor["items"] and all(a["variable"] == "motor_temp_c" for a in sensor["items"])
    method = aclient.get(url, params={"method": "cusum", "limit": 500}).json()
    assert method["items"] and all(a["method"] == "cusum" for a in method["items"])
    kind = aclient.get(url, params={"anomaly_type": "collective", "limit": 500}).json()
    assert all(a["anomaly_type"] == "collective" for a in kind["items"])
    t0 = allp["items"][0]["detected_at"]
    window = aclient.get(url, params={"start": t0, "end": t0, "limit": 500}).json()
    assert 0 < window["total"] < allp["total"]
    assert all(a["onset_at"] <= t0 <= a["end_at"] for a in window["items"])
    assert aclient.get(url, params={"variable": "nope"}).json()["total"] == 0


def test_statistics(aclient, run_id):
    stats = aclient.get(f"{RUNS}/{run_id}/statistics").json()
    assert stats["total"] == sum(stats["by_severity"].values()) == sum(m["n_anomalies"] for m in stats["by_method"])
    assert set(stats["by_severity"]) == {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    assert stats["by_variable"] and stats["first_detected_at"] <= stats["last_detected_at"]
    assert {m["method"] for m in stats["by_method"]} == {"robust_z", "cusum", "mahalanobis"}


def test_evaluation_and_method_comparison(aclient, run_id):
    ev = aclient.get(f"{RUNS}/{run_id}/evaluation").json()
    assert set(ev["methods"]) >= {"robust_z", "cusum", "mahalanobis", "ensemble"}
    m = ev["methods"]["cusum"]
    # short (4000-row) dataset: the training window is small, so the engine is deliberately cautious
    assert m["recall"] > 0.5 and m["false_positive_rate"] < 0.1 and ev["limitations"] and m["per_scenario"]


def test_evaluation_missing_for_uploaded_data_and_when_disabled(aclient, dataset_id):
    import io
    import numpy as np
    import pandas as pd

    off = aclient.post(f"{DS}/{dataset_id}/anomaly-runs", json={"evaluate": False}).json()
    assert off["has_evaluation"] is False
    assert aclient.get(f"{RUNS}/{off['run_id']}/evaluation").status_code == 404

    n = 1500
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"timestamp": pd.date_range("2026-01-01", periods=n, freq="60s"),
                       "temp": 50 + rng.normal(size=n), "flow": 10 + rng.normal(size=n)})
    df.loc[1000:1100, "temp"] += 10
    up = aclient.post(f"{DS}/upload", files={"metrics_file": ("m.csv", df.to_csv(index=False).encode(), "text/csv")})
    assert up.status_code == 201
    run = aclient.post(f"{DS}/{up.json()['id']}/anomaly-runs", json={"config": {"methods": ["robust_z", "cusum"]}})
    assert run.status_code == 201 and run.json()["n_anomalies"] >= 1 and not run.json()["has_evaluation"]
    page = aclient.get(f"{RUNS}/{run.json()['run_id']}/anomalies").json()
    assert any(a["variable"] == "temp" for a in page["items"])


def test_custom_configuration_is_applied(aclient, dataset_id):
    r = aclient.post(f"{DS}/{dataset_id}/anomaly-runs",
                     json={"config": {"methods": ["robust_z"], "train_steps": 400, "sustained_z": 6.0, "point_z": 12.0,
                                      "severity": {"medium": 3.0, "high": 6.0, "critical": 12.0}}})
    body = r.json()
    assert r.status_code == 201 and body["methods"] == ["robust_z"] and body["train_steps"] == 400
    assert body["thresholds"]["robust_z"] == 6.0 and body["config"]["severity"]["critical"] == 12.0


@pytest.mark.skipif(not sklearn_available(), reason="scikit-learn not installed")
def test_isolation_forest_via_api(aclient, dataset_id):
    r = aclient.post(f"{DS}/{dataset_id}/anomaly-runs", json={"config": {"methods": ["iforest"]}})
    assert r.status_code == 201 and r.json()["methods"] == ["iforest"]


@pytest.mark.parametrize("body", [
    {"config": {"methods": ["nope"]}},
    {"config": {"methods": []}},
    {"config": {"train_steps": 5}},
    {"config": {"severity": {"medium": 5, "high": 2, "critical": 9}}},
    {"config": {"sustained_z": 20, "point_z": 8}},
    {"evaluate": "maybe"},
])
def test_invalid_requests_return_422_with_issues(aclient, dataset_id, body):
    r = aclient.post(f"{DS}/{dataset_id}/anomaly-runs", json=body)
    assert r.status_code == 422 and r.json()["error"] == "validation_error" and r.json()["issues"]


def test_domain_errors_have_the_standard_envelope(aclient, dataset_id, run_id):
    too_long = aclient.post(f"{DS}/{dataset_id}/anomaly-runs", json={"config": {"train_steps": 999_999}})
    assert too_long.status_code == 400 and too_long.json()["error"] == "bad_request"
    assert aclient.post(f"{DS}/ds_000000000000/anomaly-runs", json={}).status_code == 404
    assert aclient.post(f"{DS}/bad-id/anomaly-runs", json={}).status_code == 404
    for path in ("", "/statistics", "/evaluation", "/anomalies"):
        r = aclient.get(f"{RUNS}/run_000000000000{path}")
        assert r.status_code == 404 and r.json()["error"] == "not_found"
    assert aclient.get(f"{RUNS}/..%2Fsecret").status_code == 404
    bad = [("sort", "nope"), ("limit", 0), ("limit", 501), ("offset", -1), ("severity", "URGENT"),
           ("start", "yesterday")]
    for key, value in bad:
        r = aclient.get(f"{RUNS}/{run_id}/anomalies", params={key: value})
        assert r.status_code in (400, 422) and "error" in r.json(), (key, value)
    r = aclient.get(f"{RUNS}/{run_id}/anomalies", params={"start": "2026-02-01T00:00:00", "end": "2026-01-01T00:00:00"})
    assert r.status_code == 400


def test_existing_phase2_endpoints_still_work(aclient, dataset_id):
    assert aclient.get(f"{DS}/{dataset_id}").status_code == 200
    assert aclient.get(f"{DS}/{dataset_id}/statistics").status_code == 200
    assert aclient.get("/api/v1/health").status_code == 200


def test_deleting_a_dataset_removes_its_runs(aclient, service, anomaly_service, dataset_id, run_id):
    service.delete(dataset_id)
    assert aclient.get(f"{RUNS}/{run_id}").status_code == 404
    assert not service.storage.run_path(run_id).exists()
