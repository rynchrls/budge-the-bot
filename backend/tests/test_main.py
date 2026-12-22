from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def test_hello():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello from Budge the Bot"}


def test_health_reports_a_missing_database(monkeypatch):
    monkeypatch.setattr(main, "database_is_ready", lambda: False)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
