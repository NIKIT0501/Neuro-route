"""Dashboard summary endpoint on the real seed-11 run."""

from tests.intervention.conftest import CR


def test_dashboard_has_all_sections_and_pipeline_order(client, env):
    r = client.get(f"{CR}/{env.run_id}/dashboard", params={"incident_id": "incident_1"})
    assert r.status_code == 200
    d = r.json()
    assert {"pipeline", "overview", "causal_graph", "anomaly_monitoring", "what_if", "optimization", "explanation"} <= set(d)
    assert [s["stage"] for s in d["pipeline"]] == ["data_input", "data_quality", "anomaly_detection", "causal_discovery", "root_cause",
                                                    "confidence", "what_if", "optimization", "recommendation"]
    assert d["overview"]["selected_incident_id"] == "incident_1" and d["overview"]["incidents"]
    assert d["causal_graph"]["edges"] and d["anomaly_monitoring"]["statistics"]["total"] > 0
    assert d["what_if"]["available"] and d["what_if"]["controllable"]
    assert d["optimization"]["computed"] is False  # not requested
    assert "not proven" in d["explanation"]["causal_statement"]


def test_dashboard_matches_the_underlying_endpoints(client, env):
    d = client.get(f"{CR}/{env.run_id}/dashboard", params={"incident_id": "incident_1"}).json()
    rel = client.get(f"{CR}/{env.run_id}/reliability", params={"incident_id": "incident_1"}).json()
    assert d["explanation"]["reliability"] == rel
    assert d["overview"]["reliability_overall"] == rel["overall"]
    graph = client.get(f"{CR}/{env.run_id}/graph", params={"incident_id": "incident_1", "min_confidence": 0.0}).json()
    assert len(d["causal_graph"]["edges"]) == len(graph["edges"])


def test_dashboard_with_optimization_is_deterministic_and_consistent(client, env):
    p = {"incident_id": "incident_1", "include_optimization": "true"}
    a = client.get(f"{CR}/{env.run_id}/dashboard", params=p).json()
    b = client.get(f"{CR}/{env.run_id}/dashboard", params=p).json()
    assert a == b
    o = a["optimization"]
    assert o["computed"] and o["status"] in ("optimal", "partial", "infeasible", "no_intervention_needed")
    assert o["recommendation_reliability"]["overall"] in ("high", "medium", "low", "insufficient")
    assert a["explanation"]["optimization_explanation"]["disclaimer"]


def test_dashboard_errors(client, env):
    assert client.get(f"{CR}/crun_000000000000/dashboard").status_code == 404
    assert client.get(f"{CR}/{env.run_id}/dashboard", params={"incident_id": "nope"}).status_code == 400
    assert client.get(f"{CR}/{env.run_id}/dashboard", params={"top_anomalies": 0}).status_code == 422
