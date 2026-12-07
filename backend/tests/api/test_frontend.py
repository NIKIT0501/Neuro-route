"""The static frontend is served at /app and must not disturb the JSON root."""
FRONTEND_FILES = ["/app/", "/app/js/main.js", "/app/css/tokens.css"]


def test_app_serves_index_and_assets(client):
    r = client.get("/app/")
    assert r.status_code == 200 and "NeuroRoute" in r.text
    for path in FRONTEND_FILES[1:]:
        assert client.get(path).status_code == 200


def test_root_still_json(client):
    r = client.get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")
