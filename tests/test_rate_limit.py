"""Rate limits for expensive render and agent routes."""

from __future__ import annotations

from app.rate_limit import _MAX_HITS, reset_rate_limits


def test_render_rate_limit_returns_429(client, monkeypatch):
    from app.config import reload_settings

    monkeypatch.setenv("APP_ENV", "development")
    reload_settings()
    reset_rate_limits()
    project = client.post("/api/projects", json={"title": "Limit me"}).json()
    try:
        last = None
        for _ in range(_MAX_HITS + 1):
            last = client.post(f"/api/projects/{project['id']}/render")
        assert last is not None
        assert last.status_code == 429
        assert "Too many requests" in last.json()["detail"]
    finally:
        client.delete(f"/api/projects/{project['id']}")
        monkeypatch.setenv("APP_ENV", "test")
        reload_settings()
        reset_rate_limits()
