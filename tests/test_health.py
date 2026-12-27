"""Health, readiness, docs, and request-id coverage."""

from __future__ import annotations


def test_liveness_does_not_require_dependencies(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers.get("X-Request-ID")


def test_readiness_checks_database(client):
    response = client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["database"] is True


def test_readiness_returns_503_when_database_is_down(client, monkeypatch):
    monkeypatch.setattr("app.routes_health.db.ping_database", lambda: False)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_api_health_payload(client, monkeypatch):
    monkeypatch.setattr(
        "app.routes_health.check_ollama_status",
        lambda: {"running": False, "model_ready": False, "model": "qwen2.5:7b", "installed_models": []},
    )
    monkeypatch.setattr("app.routes_health.is_whisper_available", lambda: False)
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert "ffmpeg" in body
    assert body["ollama_running"] is False
    assert body["whisper_available"] is False
    assert body["database"] is True


def test_docs_available(client):
    response = client.get("/docs")
    assert response.status_code == 200


def test_request_id_is_echoed(client):
    response = client.get("/health", headers={"X-Request-ID": "req-test-123"})
    assert response.headers["X-Request-ID"] == "req-test-123"
