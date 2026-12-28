from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from src.api.dependencies import get_current_user
from src.core.database import get_db_session
from src.main import create_application
from src.models.route import Route, RouteStatus
from src.models.user import User, UserRole


def create_test_user(role=UserRole.ADMIN, user_id=1):
    return User(
        id=user_id,
        full_name="Test User",
        email=f"user{user_id}@example.com",
        hashed_password="test-hash",
        role=role,
        is_active=True,
    )


def create_test_route(driver_id=1):
    return Route(
        id=1,
        origin_latitude=Decimal("22.572600"),
        origin_longitude=Decimal("88.363900"),
        destination_latitude=Decimal("28.613900"),
        destination_longitude=Decimal("77.209000"),
        distance_km=Decimal("1303.84"),
        assigned_vehicle_id=None,
        assigned_driver_id=driver_id,
        status=RouteStatus.PLANNED,
        created_at=datetime.now(timezone.utc),
    )


def create_mock_session():
    session = AsyncMock()
    session.add = MagicMock()
    return session


def override_dependencies(app, session, role=UserRole.ADMIN, user_id=1):
    user = create_test_user(role, user_id)

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_current_user] = lambda: user


def test_admin_can_create_route():
    app = create_application()
    session = create_mock_session()

    async def refresh_route(route):
        route.id = 1
        route.created_at = datetime.now(timezone.utc)

    session.refresh.side_effect = refresh_route
    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes",
            json={
                "origin_latitude": "22.5726",
                "origin_longitude": "88.3639",
                "destination_latitude": "28.6139",
                "destination_longitude": "77.2090",
            },
        )

    assert response.status_code == 201
    assert response.json()["status"] == "planned"
    assert response.json()["distance_km"] == "1303.84"
    session.add.assert_called_once()
    session.commit.assert_awaited_once()


def test_admin_can_list_routes():
    app = create_application()
    session = create_mock_session()
    route = create_test_route()

    result = MagicMock()
    result.scalars.return_value.all.return_value = [route]
    session.execute.return_value = result

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.get("/api/v1/routes")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == 1


def test_admin_can_get_route_by_id():
    app = create_application()
    session = create_mock_session()
    session.get.return_value = create_test_route()

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.get("/api/v1/routes/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["status"] == "planned"


def test_driver_can_update_own_route_status():
    app = create_application()
    session = create_mock_session()
    route = create_test_route(driver_id=2)
    session.get.return_value = route

    async def refresh_route(instance):
        return None

    session.refresh.side_effect = refresh_route
    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/routes/1/status",
            json={"status": "in_progress"},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"
    session.commit.assert_awaited_once()


def test_driver_cannot_update_another_drivers_route():
    app = create_application()
    session = create_mock_session()
    session.get.return_value = create_test_route(driver_id=3)

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/routes/1/status",
            json={"status": "in_progress"},
        )

    assert response.status_code == 403
    session.commit.assert_not_awaited()


def test_invalid_route_status_transition_is_rejected():
    app = create_application()
    session = create_mock_session()
    route = create_test_route()
    route.status = RouteStatus.COMPLETED
    session.get.return_value = route

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/routes/1/status",
            json={"status": "in_progress"},
        )

    assert response.status_code == 409
    session.commit.assert_not_awaited()

def test_admin_can_optimize_and_assign_route(monkeypatch):
    from types import SimpleNamespace

    from src.api.v1 import routes as routes_api
    from src.models.vehicle import VehicleStatus
    from src.services.route_planner import (
        OptimizedStop,
        RoutePlan,
    )

    app = create_application()
    session = create_mock_session()

    driver = create_test_user(
        role=UserRole.DRIVER,
        user_id=2,
    )

    vehicle = SimpleNamespace(
        id=10,
        capacity_kg=Decimal("100"),
        assigned_driver_id=None,
        status=VehicleStatus.AVAILABLE,
    )

    shipment = SimpleNamespace(
        id=20,
        pickup_latitude=Decimal("22.572600"),
        pickup_longitude=Decimal("88.363900"),
        delivery_latitude=Decimal("28.613900"),
        delivery_longitude=Decimal("77.209000"),
        weight_kg=Decimal("10"),
        route_id=None,
        assigned_vehicle_id=None,
        assigned_driver_id=None,
    )

    plan = RoutePlan(
        stops=(
            OptimizedStop(
                sequence=1,
                shipment_id=20,
                stop_type="pickup",
                latitude=Decimal("22.572600"),
                longitude=Decimal("88.363900"),
                distance_from_previous_km=Decimal("1.20"),
            ),
            OptimizedStop(
                sequence=2,
                shipment_id=20,
                stop_type="delivery",
                latitude=Decimal("28.613900"),
                longitude=Decimal("77.209000"),
                distance_from_previous_km=Decimal("24.30"),
            ),
        ),
        total_distance_km=Decimal("25.50"),
        max_load_kg=Decimal("10"),
    )

    async def mock_validate_driver(session_arg, driver_id):
        return driver

    async def mock_validate_vehicle(
        session_arg,
        vehicle_id,
        driver_id,
    ):
        return vehicle

    async def mock_validate_shipments(
        session_arg,
        shipment_ids,
    ):
        return [shipment]

    monkeypatch.setattr(
        routes_api,
        "validate_driver",
        mock_validate_driver,
    )
    monkeypatch.setattr(
        routes_api,
        "validate_vehicle",
        mock_validate_vehicle,
    )
    monkeypatch.setattr(
        routes_api,
        "validate_shipments",
        mock_validate_shipments,
    )
    monkeypatch.setattr(
        routes_api,
        "optimize_shipment_stops",
        lambda **kwargs: plan,
    )

    def add_object(instance):
        if isinstance(instance, Route):
            instance.id = 101

    session.add.side_effect = add_object

    async def refresh_object(instance):
        instance.created_at = datetime.now(timezone.utc)

    session.refresh.side_effect = refresh_object

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes/optimize",
            json={
                "origin_latitude": "22.572600",
                "origin_longitude": "88.363900",
                "destination_latitude": "28.613900",
                "destination_longitude": "77.209000",
                "vehicle_id": 10,
                "driver_id": 2,
                "shipment_ids": [20],
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["route"]["id"] == 101
    assert data["route"]["status"] == "planned"
    assert len(data["stops"]) == 2
    assert data["stops"][0]["stop_type"] == "pickup"
    assert data["stops"][1]["stop_type"] == "delivery"
    assert data["total_distance_km"] == "25.50"

    assert shipment.route_id == 101
    assert shipment.assigned_vehicle_id == 10
    assert shipment.assigned_driver_id == 2

    assert vehicle.status == VehicleStatus.ASSIGNED
    assert vehicle.assigned_driver_id == 2

    session.commit.assert_awaited_once()
    session.flush.assert_awaited_once()

def test_driver_cannot_optimize_route():
    app = create_application()
    session = create_mock_session()

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes/optimize",
            json={
                "origin_latitude": "22.572600",
                "origin_longitude": "88.363900",
                "destination_latitude": "28.613900",
                "destination_longitude": "77.209000",
                "vehicle_id": 10,
                "driver_id": 2,
                "shipment_ids": [20],
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Only admins and dispatchers can optimize routes."
    )
    session.commit.assert_not_awaited()

def test_optimize_route_rolls_back_on_driver_validation_error(monkeypatch):
    from src.api.v1 import routes as routes_api
    from src.services.assignment_validator import AssignmentValidationError

    app = create_application()
    session = create_mock_session()

    async def reject_driver(session_arg, driver_id):
        raise AssignmentValidationError("Driver is not available.")

    monkeypatch.setattr(
        routes_api,
        "validate_driver",
        reject_driver,
    )

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes/optimize",
            json={
                "origin_latitude": "22.572600",
                "origin_longitude": "88.363900",
                "destination_latitude": "28.613900",
                "destination_longitude": "77.209000",
                "vehicle_id": 10,
                "driver_id": 2,
                "shipment_ids": [20],
            },
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Driver is not available."
    session.rollback.assert_awaited_once()
    session.commit.assert_not_awaited()
