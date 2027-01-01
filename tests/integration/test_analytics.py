from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import get_current_user
from src.core.database import get_db_session
from src.main import create_application
from src.models.user import User, UserRole


def create_test_user(role=UserRole.ADMIN):
    return User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        hashed_password="test-hash",
        role=role,
        is_active=True,
    )


@pytest.fixture
def app():
    application = create_application()
    yield application
    application.dependency_overrides.clear()


def override_database(app):
    session = AsyncMock()

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db
    return session


def test_admin_can_access_overall_analytics(app, monkeypatch):
    from src.api.v1 import analytics

    user = create_test_user(UserRole.ADMIN)
    app.dependency_overrides[get_current_user] = lambda: user
    override_database(app)

    expected_data = {
        "total_routes": 10,
        "completed_routes": 6,
        "in_progress_routes": 2,
        "cancelled_routes": 1,
        "total_distance_km": 500.0,
        "average_route_distance_km": 50.0,
        "total_shipments": 20,
        "delivered_shipments": 15,
        "in_transit_shipments": 3,
        "pending_shipments": 2,
        "delivery_success_rate": 75.0,
        "average_delivery_time_minutes": 120.0,
    }

    async def mock_overall_analytics(session):
        return expected_data

    monkeypatch.setattr(
        analytics,
        "get_overall_analytics",
        mock_overall_analytics,
    )

    with TestClient(app) as client:
        response = client.get("/api/v1/analytics/overview")

    assert response.status_code == 200
    assert response.json() == expected_data


def test_dispatcher_can_access_driver_performance(app, monkeypatch):
    from src.api.v1 import analytics

    user = create_test_user(UserRole.DISPATCHER)
    app.dependency_overrides[get_current_user] = lambda: user
    override_database(app)

    expected_data = [
        {
            "driver_id": 2,
            "driver_name": "Test Driver",
            "total_routes": 5,
            "completed_routes": 4,
            "total_distance_km": 250.0,
            "total_shipments": 10,
            "delivered_shipments": 8,
            "delivery_success_rate": 80.0,
        }
    ]

    async def mock_driver_performance(session):
        return expected_data

    monkeypatch.setattr(
        analytics,
        "get_driver_performance",
        mock_driver_performance,
    )

    with TestClient(app) as client:
        response = client.get("/api/v1/analytics/drivers")

    assert response.status_code == 200
    assert response.json() == expected_data


def test_driver_cannot_access_analytics(app):
    user = create_test_user(UserRole.DRIVER)
    app.dependency_overrides[get_current_user] = lambda: user

    with TestClient(app) as client:
        response = client.get("/api/v1/analytics/overview")

    assert response.status_code == 403
