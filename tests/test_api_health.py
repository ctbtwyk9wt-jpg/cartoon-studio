import os

from fastapi.testclient import TestClient

os.environ["OPEN_BROWSER"] = "false"

from app.main import app  # noqa: E402

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200


def test_docs_available():
    response = client.get("/docs")
    assert response.status_code == 200


def test_list_characters_returns_ok():
    response = client.get("/api/characters")
    assert response.status_code == 200


def test_list_projects_returns_ok():
    response = client.get("/api/projects")
    assert response.status_code == 200
