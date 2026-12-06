"""API: scenarios, what-if, comparison, optimization, history, explanations, validation and error envelope."""

import pytest

from tests.intervention.conftest import API, CR, DS, fast_config

COOL = {"name": "restore cooling", "incident_id": "incident_1", "interventions": [{"variable": "coolant_flow_lpm", "value": 40.0}]}


def cfg_json():
    return fast_config().model_dump(mode="json")


@pytest.fixture(scope="module")
def scenario(env):
    from fastapi.testclient import TestClient
    from app.main import app
    app.dependency_overrides.update(env.overrides)
    try:
        c = TestClient(app)
        r = c.post(f"{CR}/{env.run_id}/scenarios", json={**COOL, "config": cfg_json()})
        assert r.status_code == 201, r.text
        return r.json()
    finally:
        app.dependency_overrides.clear()


def test_create_get_and_list_scenario(ivclient, env, scenario):
    assert scenario["scenario_id"].startswith("scn_") and scenario["interventions"][0]["variable"] == "coolant_flow_lpm"
    assert ivclient.get(f"{API}/scenarios/{scenario['scenario_id']}").json()["name"] == "restore cooling"
    items = ivclient.get(f"{CR}/{env.run_id}/scenarios").json()["items"]
    assert scenario["scenario_id"] in [i["scenario_id"] for i in items]


def test_invalid_scenarios_return_400_with_machine_readable_issues(ivclient, env):
    bad = {**COOL, "interventions": [{"variable": "coolant_flow_lpm", "value": 95.0}], "config": cfg_json()}
    r = ivclient.post(f"{CR}/{env.run_id}/scenarios", json=bad)
    assert r.status_code == 400
    body = r.json()
    assert body["error"] == "bad_request" and body["message"] and body["issues"][0]["code"] == "outside_operating_range"
    r = ivclient.post(f"{CR}/{env.run_id}/scenarios", json={**COOL, "interventions": [{"variable": "ambient_temp_c", "value": 20.0}], "config": cfg_json()})
    assert r.status_code == 400 and r.json()["issues"][0]["code"] == "not_intervenable"
    r = ivclient.post(f"{CR}/{env.run_id}/scenarios", json={**COOL, "incident_id": "incident_99", "config": cfg_json()})
    assert r.status_code == 400 and "incident_99" in r.json()["message"]


def test_request_validation_returns_422(ivclient, env):
    assert ivclient.post(f"{CR}/{env.run_id}/scenarios", json={"name": "x", "interventions": []}).status_code == 422
    assert ivclient.post(f"{CR}/{env.run_id}/scenarios", json={"name": "", "interventions": COOL["interventions"]}).status_code == 422
    assert ivclient.post(f"{CR}/{env.run_id}/scenarios", json={**COOL, "interventions": [{"variable": "coolant_flow_lpm", "value": 1, "type": "teleport"}]}).status_code == 422
    assert ivclient.post(f"{CR}/{env.run_id}/scenarios", json={**COOL, "config": {"target": {"z_target": -1}}}).status_code == 422
    assert ivclient.post(f"{CR}/{env.run_id}/optimizations", json={"config": {"simulation": {"horizon_steps": 1}}}).status_code == 422


def test_unknown_and_malformed_ids_return_404(ivclient):
    assert ivclient.post(f"{CR}/crun_000000000000/scenarios", json=COOL).status_code == 404
    assert ivclient.post(f"{CR}/..%2Fx/optimizations").status_code in (404, 422)
    assert ivclient.get(f"{API}/scenarios/scn_000000000000").json()["error"] == "not_found"
    assert ivclient.get(f"{API}/scenarios/nope").status_code == 404
    assert ivclient.post(f"{API}/scenarios/scn_000000000000/simulations").status_code == 404
    assert ivclient.get(f"{API}/simulations/sim_000000000000").status_code == 404
    assert ivclient.get(f"{API}/simulations/scn_000000000000").status_code == 404
    assert ivclient.get(f"{API}/simulations/sim_000000000000/explanation").status_code == 404


def test_what_if_returns_baseline_outcome_and_explanation(ivclient, scenario):
    r = ivclient.post(f"{API}/scenarios/{scenario['scenario_id']}/simulations", json={})
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["simulation_id"].startswith("sim_") and b["baseline"]["kind"] == "baseline" and b["outcome"]["provenance"] == "simulated_counterfactual"
    assert b["outcome"]["target_met"] and not b["baseline"]["target_met"] and b["explanation"]["limitations"]
    assert ivclient.post(f"{API}/scenarios/{scenario['scenario_id']}/simulations", json={"horizon_steps": 40}).json()["outcome"]["series"]["motor_temp_c"]["steps"][-1] == 39
    assert ivclient.post(f"{API}/scenarios/{scenario['scenario_id']}/simulations", json={"ensemble": False}).json()["outcome"]["target_probability"] is None
    assert ivclient.post(f"{API}/scenarios/{scenario['scenario_id']}/simulations", json={"horizon_steps": 2}).status_code == 422


def test_comparison_covers_baseline_a_b_combined_and_optimized(ivclient, env):
    body = {"incident_id": "incident_1", "config": cfg_json(), "scenarios": [
        {"name": "A cooling", "interventions": [{"variable": "coolant_flow_lpm", "value": 40.0}]},
        {"name": "B derate", "interventions": [{"variable": "load_setpoint_pct", "type": "delta", "value": -10.0}]}]}
    r = ivclient.post(f"{CR}/{env.run_id}/comparisons", json=body)
    assert r.status_code == 201, r.text
    d = r.json()
    names = [x["name"] for x in d["rows"]]
    assert names == ["no_intervention", "A cooling", "B derate", "combined", "optimized"]
    rows = {x["name"]: x for x in d["rows"]}
    assert rows["no_intervention"]["target_met"] is False and rows["A cooling"]["target_met"] and rows["optimized"]["target_met"]
    assert rows["B derate"]["disruption"] > rows["A cooling"]["disruption"] and rows["combined"]["cost"] > rows["A cooling"]["cost"]
    assert d["best"] in ("A cooling", "optimized", "combined") and d["explanations"]["A cooling"]["summary"]
    for o in d["outcomes"]:
        assert {"series", "targets", "downstream", "cost", "disruption", "residual_risk", "confidence"} <= set(o)
    assert d["outcomes"][0]["provenance"] == "model_estimated"


def test_comparison_skips_invalid_options_and_rejects_bad_requests(ivclient, env, scenario):
    body = {"incident_id": "incident_1", "config": cfg_json(), "include_optimized": False, "scenarios": [
        {"name": "ok", "interventions": [{"variable": "coolant_flow_lpm", "value": 40.0}]},
        {"name": "bad", "interventions": [{"variable": "coolant_flow_lpm", "value": 95.0}]}]}
    d = ivclient.post(f"{CR}/{env.run_id}/comparisons", json=body).json()
    assert [x["name"] for x in d["rows"]] == ["no_intervention", "ok"] and d["skipped"][0]["name"] == "bad"
    assert ivclient.post(f"{CR}/{env.run_id}/comparisons", json={**body, "scenarios": [body["scenarios"][0], body["scenarios"][0]]}).status_code == 400
    assert ivclient.post(f"{CR}/{env.run_id}/comparisons", json={"include_optimized": False}).status_code == 400
    ok = ivclient.post(f"{CR}/{env.run_id}/comparisons", json={"incident_id": "incident_1", "config": cfg_json(), "include_optimized": False,
                                                              "saved_scenario_ids": [scenario["scenario_id"]]})
    assert ok.status_code == 201 and ok.json()["rows"][1]["name"] == "restore cooling"


def test_comparison_prevents_impossible_combination(ivclient, env):
    cur = ivclient.post(f"{CR}/{env.run_id}/optimizations", json={"incident_id": "incident_1", "config": cfg_json()}).json()
    sel = cur["result"]["baseline"]["interventions"]
    assert sel == []
    body = {"incident_id": "incident_1", "config": cfg_json(), "include_optimized": False, "scenarios": [
        {"name": "A", "interventions": [{"variable": "coolant_flow_lpm", "value": 40.0}]},
        {"name": "B", "interventions": [{"variable": "coolant_flow_lpm", "value": 35.0}]}]}
    d = ivclient.post(f"{CR}/{env.run_id}/comparisons", json=body).json()
    assert any(s["name"] == "combined" and s["issues"][0]["code"] == "conflicting_values" for s in d["skipped"])


def test_optimization_endpoint_and_explanation(ivclient, env):
    r = ivclient.post(f"{CR}/{env.run_id}/optimizations", json={"incident_id": "incident_1", "config": cfg_json()})
    assert r.status_code == 201, r.text
    d = r.json()
    res = d["result"]
    assert res["status"] == "optimal" and res["selected"]["interventions"][0]["variable"] == "coolant_flow_lpm"
    assert res["candidates"] and res["weights"] and res["constraints"]["illustrative"] and res["smallest_effective"]
    ex = ivclient.get(f"{API}/simulations/{d['simulation_id']}/explanation")
    assert ex.status_code == 200 and ex.json()["explanation"]["why_selected"] and ex.json()["kind"] == "optimization"
    assert ex.json()["explanation"]["disclaimer"]


def test_history_filter_pagination_and_detail(ivclient, env, scenario):
    ivclient.post(f"{API}/scenarios/{scenario['scenario_id']}/simulations", json={})
    allr = ivclient.get(f"{CR}/{env.run_id}/simulations", params={"limit": 100}).json()
    assert allr["total"] >= 3 and {i["kind"] for i in allr["items"]} >= {"whatif", "optimization"}
    assert [i["created_at"] for i in allr["items"]] == sorted((i["created_at"] for i in allr["items"]), reverse=True)
    only = ivclient.get(f"{CR}/{env.run_id}/simulations", params={"kind": "optimization"}).json()
    assert only["total"] > 0 and all(i["kind"] == "optimization" for i in only["items"])
    page = ivclient.get(f"{CR}/{env.run_id}/simulations", params={"limit": 1, "offset": 1}).json()
    assert len(page["items"]) == 1 and page["items"][0]["simulation_id"] == allr["items"][1]["simulation_id"]
    assert ivclient.get(f"{CR}/{env.run_id}/simulations", params={"kind": "nope"}).status_code == 400
    assert ivclient.get(f"{CR}/{env.run_id}/simulations", params={"limit": 0}).status_code == 422
    one = ivclient.get(f"{API}/simulations/{allr['items'][0]['simulation_id']}").json()
    assert one["result"] and one["summary"]
    wi = next(i for i in allr["items"] if i["kind"] == "whatif")
    assert ivclient.get(f"{API}/simulations/{wi['simulation_id']}/explanation").json()["explanation"]["summary"]


def test_existing_endpoints_are_preserved(ivclient, env):
    assert ivclient.get("/health").status_code == 200 or ivclient.get("/api/v1/health").status_code == 200
    assert ivclient.get(f"{CR}/{env.run_id}").status_code == 200 and ivclient.get(f"{CR}/{env.run_id}/graph").status_code == 200
    assert ivclient.get(f"{DS}/{env.dataset_id}").status_code == 200


def test_deleting_a_dataset_removes_scenarios_and_simulations(ivclient, env):
    from sqlalchemy import select
    from app.models.orm import InterventionScenario, SimulationRecord
    ds = ivclient.post(f"{DS}/generate", json={"seed": 12, "n_steps": 6000}).json()["id"]
    run = ivclient.post(f"{DS}/{ds}/causal-runs", json={"evaluate": False}).json()["run_id"]
    inc = ivclient.get(f"{CR}/{run}/root-causes").json()["items"][0]["id"]
    scn = ivclient.post(f"{CR}/{run}/scenarios", json={"name": "t", "incident_id": inc, "config": cfg_json(),
                                                       "interventions": [{"variable": "coolant_flow_lpm", "type": "delta", "value": 1.0}]})
    if scn.status_code != 201:  # the first incident of this seed may not be cooling-related; any valid move works
        scn = ivclient.post(f"{CR}/{run}/scenarios", json={"name": "t", "incident_id": inc, "config": cfg_json(),
                                                           "interventions": [{"variable": "load_setpoint_pct", "type": "delta", "value": -1.0}]})
    assert scn.status_code == 201, scn.text
    sid = scn.json()["scenario_id"]
    sim = ivclient.post(f"{API}/scenarios/{sid}/simulations", json={}).json()["simulation_id"]
    assert env.storage.intervention_path(sid).exists() and env.storage.intervention_path(sim).exists()
    env.ds.delete(ds)
    assert not env.storage.intervention_path(sid).exists() and not env.storage.intervention_path(sim).exists()
    with env.ds.session_factory() as session:
        assert session.scalars(select(InterventionScenario).where(InterventionScenario.dataset_id == ds)).all() == []
        assert session.scalars(select(SimulationRecord).where(SimulationRecord.dataset_id == ds)).all() == []
