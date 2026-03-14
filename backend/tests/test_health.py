from fastapi.testclient import TestClient


def test_health_ready_reports_platform_foundations(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["checks"]["database_configured"] is True
    assert payload["checks"]["storage_backend"] == "local"
    assert payload["checks"]["storage_configured"] is True
