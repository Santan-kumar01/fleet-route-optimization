
from fastapi.testclient import TestClient

from src.main import create_application


def test_health_endpoint_returns_healthy_status():
    application = create_application()

    with TestClient(application) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["app_name"]
    assert data["version"]
    assert data["timestamp"]
