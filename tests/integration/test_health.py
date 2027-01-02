from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from src.core.database import get_db_session
from src.main import create_application


class FakeDatabaseSession:
    def __init__(self, should_fail: bool = False):
        self.should_fail = should_fail

    async def execute(self, statement):
        if self.should_fail:
            raise SQLAlchemyError("Database connection failed")

        return None


def create_test_client(should_fail: bool = False):
    application = create_application()

    async def override_get_db_session():
        yield FakeDatabaseSession(should_fail)

    application.dependency_overrides[get_db_session] = override_get_db_session

    return application


def test_health_endpoint_returns_healthy_status():
    application = create_application()

    with TestClient(application) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_readiness_endpoint_returns_ready_when_database_connected():
    application = create_test_client()

    with TestClient(application) as client:
        response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["database"] == "connected"


def test_readiness_endpoint_returns_503_when_database_unavailable():
    application = create_test_client(should_fail=True)

    with TestClient(application) as client:
        response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database is unavailable."
