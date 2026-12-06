from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "service": "NeuroRoute",
        "version": "0.1.0",
        "status": "running",
    }


def test_health() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "NeuroRoute",
        "version": "0.1.0",
    }


def test_unhandled_error_returns_clean_json() -> None:
    def boom() -> None:
        raise RuntimeError("kaboom")

    app.add_api_route("/_test/boom", boom)
    try:
        error_client = TestClient(app, raise_server_exceptions=False)
        response = error_client.get("/_test/boom")
    finally:
        app.router.routes.pop()

    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "internal_server_error"
    assert "Traceback" not in response.text
