"""Reliability endpoints on the real seed-11 run (incident_1 cooling, incident_2 pressure, incident_3 multi-fault)."""

import pathlib
import re

import pytest

from tests.intervention.conftest import CR, fast_config

FAST = fast_config().model_dump(mode="json")


def test_sensor_diagnostics_endpoint(client, env):
    r = client.get(f"{CR}/{env.run_id}/sensor-diagnostics")
    assert r.status_code == 200
    d = r.json()
    assert {v["variable"] for v in d["variables"]} >= {"motor_temp_c", "coolant_flow_lpm"}
    assert d["limitations"]
    leafs = [p for p in d["propagation"] if p["verdict"] == "ambiguous_leaf"]
    assert leafs and all("independent measurement" in p["explanation"] for p in leafs)


def test_run_reliability_has_separate_components_and_causal_disclaimer(client, env):
    r = client.get(f"{CR}/{env.run_id}/reliability", params={"incident_id": "incident_1"})
    assert r.status_code == 200
    d = r.json()
    assert set(d["components"]) == {"data_quality", "anomaly_detection", "causal_structure", "root_cause"}
    assert "not proven" in d["causal_statement"]
    assert d["overall"] in ("high", "medium", "low", "insufficient") and d["limiting_component"] in d["components"]
    for c in d["components"].values():
        assert all(0.0 <= s["score"] <= 1.0 for s in c["signals"]) and c["covers"]


def test_multi_fault_incident_reports_ambiguous_root_cause(client, env):
    d = client.get(f"{CR}/{env.run_id}/reliability", params={"incident_id": "incident_3"}).json()
    rc = d["components"]["root_cause"]
    assert rc["level"] in ("low", "medium") and rc["level"] != "high"
    assert any("almost as likely" in w for w in d["warnings"]) or rc["caps"]


def test_overall_is_the_weakest_component(client, env):
    for inc in ("incident_1", "incident_2", "incident_3"):
        d = client.get(f"{CR}/{env.run_id}/reliability", params={"incident_id": inc}).json()
        order = {"insufficient": 0, "low": 1, "medium": 2, "high": 3}
        assert order[d["overall"]] == min(order[c["level"]] for c in d["components"].values())


def test_default_incident_and_determinism(client, env):
    a = client.get(f"{CR}/{env.run_id}/reliability").json()
    b = client.get(f"{CR}/{env.run_id}/reliability").json()
    assert a == b and a["incident_id"] is not None


def test_unknown_incident_is_400_and_unknown_run_is_404(client, env):
    assert client.get(f"{CR}/{env.run_id}/reliability", params={"incident_id": "nope"}).status_code == 400
    assert client.get(f"{CR}/crun_000000000000/reliability").status_code == 404
    assert client.get(f"{CR}/crun_000000000000/sensor-diagnostics").status_code == 404
    assert client.get(f"{CR}/not-an-id/reliability").status_code in (400, 404)


def test_recommendation_reliability_for_optimizer_choice(client, env):
    r = client.post(f"{CR}/{env.run_id}/reliability/recommendation", json={"incident_id": "incident_1", "config": FAST})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["intervention_prediction"]["signals"] and d["optimization"]["signals"]
    assert d["backtest"]["n_anchors"] >= 1 and "In-sample" in d["backtest"]["note"]
    assert d["run"]["incident_id"] == "incident_1"
    assert "not proven" in d["causal_statement"]


def test_partial_recommendation_is_never_high_and_carries_a_warning(client, env):
    d = client.post(f"{CR}/{env.run_id}/reliability/recommendation", json={"incident_id": "incident_3", "config": FAST}).json()
    assert d["optimization"]["level"] in ("low", "insufficient")
    assert d["overall"] in ("low", "insufficient")
    assert any("partial" in w.lower() or "reach" in w.lower() for w in d["warnings"])


def test_user_scenario_can_be_assessed(client, env):
    body = {"incident_id": "incident_1", "config": FAST,
            "scenario": [{"variable": "coolant_flow_lpm", "type": "set", "value": 40}]}
    r = client.post(f"{CR}/{env.run_id}/reliability/recommendation", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["optimization"] is None and r.json()["intervention_prediction"]["level"] != "insufficient"


def test_invalid_scenario_is_400(client, env):
    body = {"incident_id": "incident_1", "config": FAST, "scenario": [{"variable": "coolant_flow_lpm", "type": "set", "value": 500}]}
    assert client.post(f"{CR}/{env.run_id}/reliability/recommendation", json=body).status_code == 400


def test_stability_signal_is_added_on_request(client, env):
    d = client.post(f"{CR}/{env.run_id}/reliability/recommendation",
                    json={"incident_id": "incident_1", "config": FAST, "stability_seeds": 1}).json()
    s = next(x for x in d["optimization"]["signals"] if x["name"] == "selection_stability")
    assert s["value"] in (0.0, 1.0)


def test_reliability_modules_never_read_labels_or_true_equations():
    banned = re.compile(r"ground_truth|is_abnormal|true_states|scenario_labels|\.labels|EQUATIONS")
    for p in pathlib.Path("app/reliability").glob("*.py"):
        text = p.read_text()
        assert not banned.search(text), p.name


def test_existing_endpoints_still_respond(client, env):
    assert client.get(f"{CR}/{env.run_id}/graph").status_code == 200
    assert client.get(f"{CR}/{env.run_id}/scenarios").status_code == 200
