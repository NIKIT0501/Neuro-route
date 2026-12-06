import pytest

DS = "/api/v1/datasets"
CR = "/api/v1/causal-runs"


@pytest.fixture()
def dataset_id(cclient):
    r = cclient.post(f"{DS}/generate", json={"seed": 11, "n_steps": 6000})
    assert r.status_code == 201
    return r.json()["id"]


@pytest.fixture()
def run(cclient, dataset_id):
    r = cclient.post(f"{DS}/{dataset_id}/causal-runs", json={})
    assert r.status_code == 201, r.text
    return r.json()


def test_run_returns_summary_and_registers_phase3_run(cclient, dataset_id, run):
    assert run["run_id"].startswith("crun_") and run["anomaly_run_id"].startswith("run_")
    assert run["n_edges"] >= 8 and run["n_incidents"] >= 3 and run["has_evaluation"]
    assert run["assumptions"] and run["n_baseline_rows"] > 1000 and run["parameters"]["max_lag"] == 3
    assert cclient.get(f"{DS}/{dataset_id}/anomaly-runs").json()["items"]  # Phase 3 endpoint still there
    assert cclient.post(f"{DS}/{dataset_id}/causal-runs").status_code == 201  # body optional


def test_reuses_given_anomaly_run_and_rejects_foreign_one(cclient, dataset_id):
    a = cclient.post(f"{DS}/{dataset_id}/anomaly-runs", json={"evaluate": False}).json()["run_id"]
    ok = cclient.post(f"{DS}/{dataset_id}/causal-runs", json={"anomaly_run_id": a})
    assert ok.status_code == 201 and ok.json()["anomaly_run_id"] == a
    other = cclient.post(f"{DS}/generate", json={"seed": 12, "n_steps": 4000}).json()["id"]
    bad = cclient.post(f"{DS}/{other}/causal-runs", json={"anomaly_run_id": a})
    assert bad.status_code == 400 and bad.json()["error"] == "bad_request"
    assert cclient.post(f"{DS}/{dataset_id}/causal-runs", json={"anomaly_run_id": "run_000000000000"}).status_code == 404


def test_get_and_list_runs(cclient, dataset_id, run):
    assert cclient.get(f"{CR}/{run['run_id']}").json()["dataset_id"] == dataset_id
    assert [i["run_id"] for i in cclient.get(f"{DS}/{dataset_id}/causal-runs").json()["items"]] == [run["run_id"]]


def test_edges_pagination_filters_and_sorting(cclient, run):
    rid = run["run_id"]
    everything = cclient.get(f"{CR}/{rid}/edges", params={"limit": 500}).json()
    assert everything["total"] == run["n_edges"] == len(everything["items"])
    page = cclient.get(f"{CR}/{rid}/edges", params={"limit": 3, "offset": 2}).json()
    assert [e["id"] for e in page["items"]] == [e["id"] for e in everything["items"][2:5]]
    sup = cclient.get(f"{CR}/{rid}/edges", params={"status": "supported", "limit": 500}).json()
    assert sup["total"] > 0 and all(e["status"] == "supported" for e in sup["items"])
    one = cclient.get(f"{CR}/{rid}/edges", params={"source": "load_setpoint_pct", "target": "motor_rpm"}).json()
    assert [e["lag"] for e in one["items"]] == [1] and one["items"][0]["direction"] == "directed"
    lagged = cclient.get(f"{CR}/{rid}/edges", params={"lag": 2, "limit": 500}).json()["items"]
    assert lagged and all(e["lag"] == 2 for e in lagged)
    by_strength = [e["strength"] for e in cclient.get(f"{CR}/{rid}/edges", params={"sort": "strength", "limit": 500}).json()["items"]]
    assert by_strength == sorted(by_strength, reverse=True)
    assert cclient.get(f"{CR}/{rid}/edges", params={"sort": "nope"}).status_code == 400
    assert cclient.get(f"{CR}/{rid}/edges", params={"limit": 0}).status_code == 422
    assert cclient.get(f"{CR}/{rid}/edges", params={"min_confidence": 2}).status_code == 422


def test_edge_evidence(cclient, run):
    r = cclient.get(f"{CR}/{run['run_id']}/edges/load_setpoint_pct/motor_rpm")
    body = r.json()
    assert r.status_code == 200 and body["edge"]["confidence"] > 0.7 and body["edge"]["evidence"]
    assert "hypothesis" in body["interpretation"].lower()
    assert cclient.get(f"{CR}/{run['run_id']}/edges/motor_rpm/load_setpoint_pct").status_code == 404  # no reverse edge


def test_graph_view_has_overlays_and_highlights(cclient, run):
    g = cclient.get(f"{CR}/{run['run_id']}/graph", params={"incident_id": "incident_1"}).json()
    nodes = {n["id"]: n for n in g["nodes"]}
    assert len(nodes) == 11 and g["legend"] and g["n_edges_total"] == run["n_edges"]
    assert nodes["coolant_flow_lpm"]["root_cause"]["rank"] == 1
    assert nodes["coolant_flow_lpm"]["anomaly"]["status"] == "anomalous" and nodes["coolant_flow_lpm"]["anomaly"]["max_severity"]
    assert any(n["downstream_impact"] for n in nodes.values())
    assert any(e["on_root_path"] for e in g["edges"])
    assert {e["style"] for e in g["edges"]} <= {"solid", "dashed", "dotted"}
    assert all({"id", "source", "target", "lag", "weight", "confidence", "status", "evidence"} <= set(e) for e in g["edges"])


def test_graph_filters(cclient, run):
    rid = run["run_id"]
    total = cclient.get(f"{CR}/{rid}/graph").json()["n_edges_shown"]
    high = cclient.get(f"{CR}/{rid}/graph", params={"min_confidence": 0.95}).json()
    assert high["n_edges_shown"] <= total and all(e["confidence"] >= 0.95 for e in high["edges"])
    sub = cclient.get(f"{CR}/{rid}/graph", params=[("variable", "load_setpoint_pct"), ("variable", "motor_rpm")]).json()
    assert {n["id"] for n in sub["nodes"]} == {"load_setpoint_pct", "motor_rpm"} and len(sub["edges"]) == 1
    anomalous = cclient.get(f"{CR}/{rid}/graph", params={"only_anomalous": True}).json()
    assert all(n["anomaly"]["count"] > 0 for n in anomalous["nodes"])
    assert cclient.get(f"{CR}/{rid}/graph", params={"status": "tentative"}).json()["filters"]["status"] == "tentative"
    assert cclient.get(f"{CR}/{rid}/graph", params={"status": "bad"}).status_code == 400
    assert cclient.get(f"{CR}/{rid}/graph", params={"variable": "zzz"}).status_code == 400
    assert cclient.get(f"{CR}/{rid}/graph", params={"incident_id": "incident_999"}).status_code == 404


def test_root_causes_listing(cclient, run):
    rid = run["run_id"]
    body = cclient.get(f"{CR}/{rid}/root-causes", params={"limit": 2}).json()
    assert body["total"] == run["n_incidents"] and len(body["items"]) == 2 and body["method_note"]
    inc = body["items"][0]
    assert inc["kind"] == "failure" and inc["hypotheses"][0]["root_variable"] == "coolant_flow_lpm"
    h = inc["hypotheses"][0]
    assert {"explanation", "alternatives", "uncertainty", "downstream", "temporal_evidence", "graph_evidence",
            "supporting_anomalies", "confidence", "components"} <= set(h)
    only = cclient.get(f"{CR}/{rid}/root-causes", params={"incident_id": inc["id"]}).json()
    assert only["total"] == 1
    conf = cclient.get(f"{CR}/{rid}/root-causes", params={"min_confidence": 0.99}).json()
    assert all(x["confidence"] >= 0.99 for i in conf["items"] for x in i["hypotheses"])
    assert cclient.get(f"{CR}/{rid}/root-causes", params={"incident_id": "nope"}).status_code == 404
    kinds = {i["kind"] for i in cclient.get(f"{CR}/{rid}/root-causes", params={"limit": 200}).json()["items"]}
    assert kinds <= {"failure", "operating_condition_change", "unexplained"}


def test_variable_relations(cclient, run):
    r = cclient.get(f"{CR}/{run['run_id']}/variables/motor_rpm").json()
    assert r["node"]["id"] == "motor_rpm" and any(e["source"] == "load_setpoint_pct" for e in r["parents"])
    assert {d["variable"] for d in r["descendants"]} >= {"power_kw", "hydraulic_pressure_bar"}
    assert [a["variable"] for a in r["ancestors"]] == ["load_setpoint_pct"]
    flow = cclient.get(f"{CR}/{run['run_id']}/variables/coolant_flow_lpm").json()
    assert flow["root_cause_hypotheses"] and flow["root_cause_hypotheses"][0]["rank"] == 1
    assert cclient.get(f"{CR}/{run['run_id']}/variables/not_a_variable").status_code == 404


def test_evaluation_endpoint(cclient, run):
    ev = cclient.get(f"{CR}/{run['run_id']}/evaluation").json()
    methods = [g["method"] for g in ev["graphs"]]
    assert methods[0] == "pcmci_lite" and "granger (pairwise baseline)" in methods
    assert ev["graphs"][0]["skeleton_f1"] > 0.7 and ev["root_cause"]["n_episodes"] >= 4 and ev["limitations"]
    skipped = cclient.post(f"{DS}/{run['dataset_id']}/causal-runs", json={"evaluate": False}).json()
    assert skipped["has_evaluation"] is False
    assert cclient.get(f"{CR}/{skipped['run_id']}/evaluation").status_code == 404


def test_invalid_requests_use_the_error_envelope(cclient, dataset_id):
    for body, code in [({"config": {"max_lag": 0}}, 422), ({"config": {"variables": ["a", "b"]}}, 422),
                       ({"config": {"tentative_confidence": 0.9, "supported_confidence": 0.5}}, 422),
                       ({"config": {"variables": ["x", "y", "z"]}}, 400),
                       ({"config": {"min_baseline_rows": 50}}, 422)]:
        r = cclient.post(f"{DS}/{dataset_id}/causal-runs", json=body)
        assert r.status_code == code, (body, r.text)
        assert set(r.json()) >= {"error", "message"}
    assert cclient.post(f"{DS}/ds_000000000000/causal-runs", json={}).status_code == 404
    assert cclient.get(f"{CR}/crun_000000000000").status_code == 404
    assert cclient.get(f"{CR}/not-an-id/graph").status_code == 404


def test_too_little_clean_data_is_a_400(cclient):
    ds = cclient.post(f"{DS}/generate", json={"seed": 3, "n_steps": 2500}).json()["id"]
    r = cclient.post(f"{DS}/{ds}/causal-runs", json={"config": {"min_baseline_rows": 5000}})
    assert r.status_code == 400 and "baseline rows" in r.json()["message"]


def test_same_request_gives_identical_graph(cclient, dataset_id):
    a = cclient.post(f"{DS}/{dataset_id}/causal-runs", json={}).json()["run_id"]
    b = cclient.post(f"{DS}/{dataset_id}/causal-runs", json={}).json()["run_id"]
    ga, gb = (cclient.get(f"{CR}/{x}/edges", params={"limit": 500}).json()["items"] for x in (a, b))
    assert ga == gb
    ra, rb = (cclient.get(f"{CR}/{x}/root-causes", params={"limit": 200}).json()["items"] for x in (a, b))
    assert ra == rb


def test_deleting_a_dataset_removes_causal_runs(cclient, dataset_id, run, causal_service):
    path = causal_service.storage.causal_path(run["run_id"])
    assert path.exists()
    causal_service.datasets.delete(dataset_id)  # the service method (no DELETE route exists in Phase 2)
    assert not path.exists() and cclient.get(f"{CR}/{run['run_id']}").status_code == 404


def test_phase2_and_phase3_endpoints_are_preserved(cclient, dataset_id, run):
    assert cclient.get("/api/v1/health").status_code == 200
    assert cclient.get(f"{DS}/{dataset_id}/statistics").status_code == 200
    assert cclient.get(f"{DS}/{dataset_id}/ground-truth").status_code == 200
    a = cclient.post(f"{DS}/{dataset_id}/anomaly-runs", json={}).json()["run_id"]
    assert cclient.get(f"/api/v1/anomaly-runs/{a}/anomalies").status_code == 200
