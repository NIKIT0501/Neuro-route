import io

import numpy as np
import pandas as pd
import pytest

from app.core.config import get_settings

BASE = "/api/v1/datasets"


def _csv(n: int = 60) -> bytes:
    ts = pd.date_range("2026-01-01", periods=n, freq="60s")
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"timestamp": ts, "temp": 50 + rng.normal(size=n), "flow": 10 + rng.normal(size=n)})
    return df.to_csv(index=False).encode()


@pytest.fixture()
def dataset(client):
    r = client.post(f"{BASE}/generate", json={"seed": 7, "n_steps": 3000, "name": "api-test"})
    assert r.status_code == 201, r.text
    return r.json()


def test_generate_returns_detail(dataset):
    assert dataset["id"].startswith("ds_") and dataset["name"] == "api-test"
    assert dataset["n_rows"] == 3000 and dataset["has_ground_truth"] and dataset["source"] == "synthetic"
    assert {v["name"] for v in dataset["variables"]} >= {"motor_temp_c", "coolant_flow_lpm"}


def test_generate_defaults_meet_size_requirement(client):
    r = client.post(f"{BASE}/generate", json={})
    assert r.status_code == 201 and r.json()["n_rows"] >= 10_000


def test_generate_validation_errors_are_422(client):
    for body in ({"scenarios": ["nope"]}, {"n_steps": 10}, {"seed": "x"}):
        r = client.post(f"{BASE}/generate", json=body)
        assert r.status_code == 422, body
        assert r.json()["error"] == "validation_error" and r.json()["issues"]


def test_list_and_get(client, dataset):
    items = client.get(BASE).json()["items"]
    assert [d["id"] for d in items] == [dataset["id"]]
    got = client.get(f"{BASE}/{dataset['id']}")
    assert got.status_code == 200 and got.json()["id"] == dataset["id"]


def test_get_unknown_and_malformed_ids(client):
    r = client.get(f"{BASE}/ds_000000000000")
    assert r.status_code == 404 and r.json()["error"] == "not_found"
    assert client.get(f"{BASE}/not-an-id").status_code == 404
    assert client.get(f"{BASE}/..%2F..%2Fetc%2Fpasswd").status_code == 404


def test_preview_sources_and_pagination(client, dataset):
    base = f"{BASE}/{dataset['id']}/preview"
    r = client.get(base, params={"source": "raw", "rows": 5})
    body = r.json()
    assert r.status_code == 200 and len(body["rows"]) == 5 and body["total_rows"] >= 3000
    assert "timestamp" in body["columns"]
    page2 = client.get(base, params={"source": "raw", "rows": 5, "offset": 5}).json()
    assert page2["rows"] != body["rows"]
    for src in ("processed", "events", "labels"):
        assert client.get(base, params={"source": src, "rows": 3}).status_code == 200
    assert any(c.endswith("__roll_mean_10") for c in client.get(base, params={"source": "processed"}).json()["columns"])


def test_preview_bad_parameters(client, dataset):
    base = f"{BASE}/{dataset['id']}/preview"
    assert client.get(base, params={"source": "bogus"}).status_code in (400, 422)
    assert client.get(base, params={"rows": 0}).status_code == 422
    assert client.get(base, params={"rows": 501}).status_code == 422
    assert client.get(base, params={"offset": -1}).status_code == 422


def test_preview_is_valid_json_with_missing_values(client, dataset):
    """NaN/inf must serialise as null rather than break the response."""
    r = client.get(f"{BASE}/{dataset['id']}/preview", params={"source": "processed", "rows": 100})
    assert r.status_code == 200
    assert any(v is None for row in r.json()["rows"] for v in (row.values() if isinstance(row, dict) else row))


def test_statistics(client, dataset):
    r = client.get(f"{BASE}/{dataset['id']}/statistics")
    assert r.status_code == 200
    assert r.json()["quality"]["leakage_checks"]["passed"]
    stats = r.json()["variables"]["motor_temp_c"]
    assert 50 < stats["mean"] < 100 and stats["min"] <= stats["median"] <= stats["max"]
    assert stats["count"] > 2900


def test_ground_truth_endpoint(client, dataset):
    r = client.get(f"{BASE}/{dataset['id']}/ground-truth")
    assert r.status_code == 200
    gt = r.json()
    assert gt["edges"] and gt["episodes"]
    assert client.get(f"{BASE}/ds_ffffffffffff/ground-truth").status_code == 404


def test_upload_csv(client):
    files = {"metrics_file": ("m.csv", _csv(), "text/csv")}
    r = client.post(f"{BASE}/upload", files=files, data={"name": "uploaded"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["source"] == "upload" and not body["has_ground_truth"] and body["n_rows"] == 60
    assert client.get(f"{BASE}/{body['id']}/ground-truth").status_code == 404
    assert client.get(f"{BASE}/{body['id']}/statistics").status_code == 200


def test_upload_with_events(client):
    ev = pd.DataFrame({"timestamp": ["2026-01-01 00:10:00"], "component": ["pump"],
                       "event_type": ["alarm"], "severity": ["high"], "description": ["x"]})
    files = {"metrics_file": ("m.csv", _csv(), "text/csv"),
             "events_file": ("e.csv", ev.to_csv(index=False).encode(), "text/csv")}
    r = client.post(f"{BASE}/upload", files=files)
    assert r.status_code == 201 and r.json()["n_events"] == 1


def test_upload_errors(client):
    # empty file -> 400
    r = client.post(f"{BASE}/upload", files={"metrics_file": ("m.csv", b"", "text/csv")})
    assert r.status_code == 400 and r.json()["error"]
    # binary garbage -> 400
    r = client.post(f"{BASE}/upload", files={"metrics_file": ("m.csv", b"\xff\xfe\x00\x81", "text/csv")})
    assert r.status_code == 400
    # missing timestamp column -> 422 with issues
    bad = pd.read_csv(io.BytesIO(_csv()), usecols=["temp", "flow"]).to_csv(index=False).encode()
    r = client.post(f"{BASE}/upload", files={"metrics_file": ("m.csv", bad, "text/csv")})
    assert r.status_code == 422
    assert r.json()["issues"][0]["code"] == "missing_required_column"
    # missing form field -> 422
    assert client.post(f"{BASE}/upload").status_code == 422
    # nothing should have been registered
    assert client.get(BASE).json()["items"] == []


def test_upload_too_large_is_413(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    r = client.post(f"{BASE}/upload", files={"metrics_file": ("m.csv", _csv(), "text/csv")})
    assert r.status_code == 413 and r.json()["error"]


def test_error_envelope_shape(client):
    body = client.get(f"{BASE}/ds_000000000000").json()
    assert {"error", "message"} <= set(body)
