from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import get_current_user
from src.core.database import get_db_session
from src.main import create_application
from src.models.shipment import Shipment, ShipmentStatus
from src.models.user import User, UserRole
from src.models.vehicle import Vehicle, VehicleStatus


def create_test_user(role=UserRole.ADMIN, user_id=1):
    return User(
        id=user_id,
        full_name="Test User",
        email=f"user{user_id}@example.com",
        hashed_password="test-hash",
        role=role,
        is_active=True,
    )


def create_test_shipment():
    return Shipment(
        id=1,
        pickup_location="Kolkata",
        delivery_location="Delhi",
        weight_kg=Decimal("250.00"),
        assigned_vehicle_id=None,
        assigned_driver_id=1,
        status=ShipmentStatus.PENDING,
        created_at=datetime.now(timezone.utc),
    )


def create_test_vehicle():
    return Vehicle(
        id=1,
        registration_number="WB12AB1234",
        make="Tata",
        model="Ace",
        capacity_kg=Decimal("1000.00"),
        status=VehicleStatus.AVAILABLE,
        assigned_driver_id=1,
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


def override_dependencies(app, session, role=UserRole.ADMIN, user_id=1):
    user = create_test_user(role, user_id)

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_current_user] = lambda: user


def test_admin_can_create_shipment(app):
    session = create_mock_session()

    async def refresh_shipment(shipment):
        shipment.id = 1
        shipment.created_at = datetime.now(timezone.utc)

    session.refresh.side_effect = refresh_shipment
    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/shipments",
            json={
                "pickup_location": "Kolkata",
                "delivery_location": "Delhi",
                "weight_kg": "250.00",
            },
        )

    assert response.status_code == 201
    assert response.json()["pickup_location"] == "Kolkata"
    assert response.json()["status"] == "pending"
    session.add.assert_called_once()
    session.commit.assert_awaited_once()


def test_admin_can_list_shipments(app):
    session = create_mock_session()
    shipment = create_test_shipment()

    result = MagicMock()
    result.scalars.return_value.all.return_value = [shipment]
    session.execute.return_value = result

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.get("/api/v1/shipments")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["delivery_location"] == "Delhi"


def test_admin_can_get_shipment_by_id(app):
    session = create_mock_session()
    session.get.return_value = create_test_shipment()

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.get("/api/v1/shipments/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1


def test_admin_can_update_pending_shipment(app):
    session = create_mock_session()
    shipment = create_test_shipment()
    session.get.return_value = shipment

    driver_result = MagicMock()
    driver_result.scalar_one_or_none.return_value = create_test_user(
        UserRole.DRIVER,
        user_id=1,
    )
    session.execute.return_value = driver_result

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/shipments/1",
            json={"delivery_location": "Mumbai"},
        )

    assert response.status_code == 200
    assert response.json()["delivery_location"] == "Mumbai"
    session.commit.assert_awaited_once()


def test_driver_can_update_own_shipment_status(app):
    session = create_mock_session()
    shipment = create_test_shipment()
    session.get.return_value = shipment

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=1,
    )

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/shipments/1/status",
            json={"status": "in_transit"},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "in_transit"
    session.commit.assert_awaited_once()


def test_driver_cannot_update_another_drivers_shipment(app):
    session = create_mock_session()
    shipment = create_test_shipment()
    shipment.assigned_driver_id = 2
    session.get.return_value = shipment

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=1,
    )

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/shipments/1/status",
            json={"status": "in_transit"},
        )

    assert response.status_code == 403
    session.commit.assert_not_awaited()


def test_invalid_shipment_status_transition_is_rejected(app):
    session = create_mock_session()
    shipment = create_test_shipment()
    session.get.return_value = shipment

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/shipments/1/status",
            json={"status": "delivered"},
        )

    assert response.status_code == 409
    session.commit.assert_not_awaited()


def test_driver_cannot_manage_shipments(app):
    session = create_mock_session()

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
    )

    with TestClient(app) as client:
        response = client.get("/api/v1/shipments")

    assert response.status_code == 403


def test_shipment_weight_cannot_exceed_vehicle_capacity(app):
    session = create_mock_session()
    vehicle = create_test_vehicle()
    vehicle.capacity_kg = Decimal("100.00")
    session.get.return_value = vehicle

    driver_result = MagicMock()
    driver_result.scalar_one_or_none.return_value = create_test_user(
        UserRole.DRIVER,
        user_id=1,
    )
    session.execute.return_value = driver_result

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/shipments",
            json={
                "pickup_location": "Kolkata",
                "delivery_location": "Delhi",
                "weight_kg": "250.00",
                "assigned_vehicle_id": 1,
                "assigned_driver_id": 1,
            },
        )

    assert response.status_code == 400
    assert "exceeds vehicle capacity" in response.json()["detail"]
    session.commit.assert_not_awaited()



def test_admin_can_create_shipment_with_gps_coordinates(app):
    session = create_mock_session()

    async def refresh_shipment(shipment):
        shipment.id = 1
        shipment.created_at = datetime.now(timezone.utc)

    session.refresh.side_effect = refresh_shipment
    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/shipments",
            json={
                "pickup_location": "Kolkata",
                "delivery_location": "Delhi",
                "weight_kg": "250.00",
                "pickup_latitude": "22.5726",
                "pickup_longitude": "88.3639",
                "delivery_latitude": "28.6139",
                "delivery_longitude": "77.2090",
            },
        )

    assert response.status_code == 201
    data = response.json()
    assert data["pickup_latitude"] == "22.5726"
    assert data["pickup_longitude"] == "88.3639"
    assert data["delivery_latitude"] == "28.6139"
    assert data["delivery_longitude"] == "77.2090"
    session.add.assert_called_once()
    session.commit.assert_awaited_once()


def test_admin_can_update_shipment_gps_coordinates(app):
    session = create_mock_session()
    shipment = create_test_shipment()
    session.get.return_value = shipment

    driver_result = MagicMock()
    driver_result.scalar_one_or_none.return_value = create_test_user(
        UserRole.DRIVER,
        user_id=1,
    )
    session.execute.return_value = driver_result

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/shipments/1",
            json={
                "pickup_latitude": "22.6000",
                "pickup_longitude": "88.4000",
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["pickup_latitude"] == "22.6000"
    assert data["pickup_longitude"] == "88.4000"
    session.commit.assert_awaited_once()
