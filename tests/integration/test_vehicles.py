from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import get_current_user
from src.core.database import get_db_session
from src.main import create_application
from src.models.user import User, UserRole
from src.models.vehicle import Vehicle, VehicleStatus


def create_test_user(role=UserRole.ADMIN):
    return User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        hashed_password="test-hash",
        role=role,
        is_active=True,
    )


def create_test_vehicle():
    return Vehicle(
        id=1,
        registration_number="WB12AB1234",
        make="Tata",
        model="Ace",
        capacity_kg=Decimal("1000.00"),
        status=VehicleStatus.AVAILABLE,
        assigned_driver_id=None,
        created_at=datetime.now(timezone.utc),
    )


def create_mock_session():
    session = AsyncMock()
    session.add = MagicMock()
    return session


@pytest.fixture
def app():
    application = create_application()
    yield application
    application.dependency_overrides.clear()


def override_dependencies(app, session, role=UserRole.ADMIN):
    user = create_test_user(role)

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_current_user] = lambda: user


def test_admin_can_create_vehicle(app):
    session = create_mock_session()

    async def refresh_vehicle(vehicle):
        vehicle.id = 1
        vehicle.created_at = datetime.now(timezone.utc)

    session.refresh.side_effect = refresh_vehicle
    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/vehicles",
            json={
                "registration_number": "WB12AB1234",
                "make": "Tata",
                "model": "Ace",
                "capacity_kg": "1000.00",
            },
        )

    assert response.status_code == 201
    assert response.json()["registration_number"] == "WB12AB1234"
    assert response.json()["make"] == "Tata"
    session.add.assert_called_once()
    session.commit.assert_awaited_once()


def test_admin_can_list_vehicles(app):
    session = create_mock_session()
    vehicle = create_test_vehicle()

    result = MagicMock()
    result.scalars.return_value.all.return_value = [vehicle]
    session.execute.return_value = result

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.get("/api/v1/vehicles")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["registration_number"] == "WB12AB1234"


def test_admin_can_get_vehicle_by_id(app):
    session = create_mock_session()
    session.get.return_value = create_test_vehicle()

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.get("/api/v1/vehicles/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["make"] == "Tata"


def test_admin_can_update_vehicle(app):
    session = create_mock_session()
    vehicle = create_test_vehicle()
    session.get.return_value = vehicle

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/vehicles/1",
            json={"make": "Mahindra"},
        )

    assert response.status_code == 200
    assert response.json()["make"] == "Mahindra"
    session.commit.assert_awaited_once()


def test_admin_can_delete_vehicle(app):
    session = create_mock_session()
    session.get.return_value = create_test_vehicle()

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.delete("/api/v1/vehicles/1")

    assert response.status_code == 204
    session.delete.assert_awaited_once()
    session.commit.assert_awaited_once()


def test_driver_cannot_manage_vehicles(app):
    session = create_mock_session()
    override_dependencies(app, session, role=UserRole.DRIVER)

    with TestClient(app) as client:
        response = client.get("/api/v1/vehicles")

    assert response.status_code == 403
