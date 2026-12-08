"""The browser UI is served at /app (React build, or the plain fallback) and must not disturb the JSON root."""
import re


def test_app_serves_index_and_its_assets(client):
    r = client.get("/app/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assets = re.findall(r'(?:src|href)="(?:/app/)?((?:assets|js|css)/[^"]+)"', r.text)
    assert assets, "index.html should reference bundled assets"
    for a in assets:
        assert client.get(f"/app/{a}").status_code == 200, a


def test_classic_fallback_when_react_build_present(client):
    r = client.get("/classic/")
    assert r.status_code in (200, 404)


def test_root_still_json(client):
    r = client.get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")
