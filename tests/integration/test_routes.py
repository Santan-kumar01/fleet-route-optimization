from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from src.api.dependencies import get_current_user
from src.core.database import get_db_session
from src.main import create_application
from src.models.route import Route, RouteStatus
from src.models.route_stop import RouteStop
from src.models.gps_location import GPSLocation
from src.models.shipment import Shipment, ShipmentStatus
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

def test_driver_can_start_own_route():
    app = create_application()
    session = create_mock_session()
    route = create_test_route(driver_id=2)
    session.get.return_value = route

    result = MagicMock()
    result.scalar_one_or_none.return_value = 10
    session.execute.return_value = result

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
        response = client.post("/api/v1/routes/1/start")

    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"
    session.commit.assert_awaited_once()


def test_driver_cannot_start_another_drivers_route():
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
        response = client.post("/api/v1/routes/1/start")

    assert response.status_code == 403
    session.commit.assert_not_awaited()


def test_route_without_stops_cannot_be_started():
    app = create_application()
    session = create_mock_session()
    session.get.return_value = create_test_route()

    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute.return_value = result

    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.post("/api/v1/routes/1/start")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Route has no stops and cannot be started"
    )
    session.commit.assert_not_awaited()

def test_route_cannot_complete_with_pending_stops():
    app = create_application()
    session = create_mock_session()
    route = create_test_route()
    route.status = RouteStatus.IN_PROGRESS
    session.get.return_value = route

    result = MagicMock()
    result.scalars.return_value.all.return_value = [
        "completed",
        "pending",
    ]
    session.execute.return_value = result

    async def refresh_route(instance):
        return None

    session.refresh.side_effect = refresh_route
    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/routes/1/status",
            json={"status": "completed"},
        )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "All route stops must be completed before completing the route"
    )
    session.commit.assert_not_awaited()


def test_route_can_complete_when_all_stops_are_completed():
    app = create_application()
    session = create_mock_session()
    route = create_test_route()
    route.status = RouteStatus.IN_PROGRESS
    session.get.return_value = route

    result = MagicMock()
    result.scalars.return_value.all.return_value = [
        "completed",
        "completed",
    ]
    session.execute.return_value = result

    async def refresh_route(instance):
        return None

    session.refresh.side_effect = refresh_route
    override_dependencies(app, session)

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/routes/1/status",
            json={"status": "completed"},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    session.commit.assert_awaited_once()


def test_driver_can_complete_pickup_stop():
    app = create_application()
    session = create_mock_session()

    route = create_test_route(driver_id=2)
    route.status = RouteStatus.IN_PROGRESS

    shipment = Shipment(
        id=20,
        pickup_location="Kolkata",
        delivery_location="Delhi",
        weight_kg=Decimal("10.00"),
        assigned_driver_id=2,
        route_id=1,
        status=ShipmentStatus.PENDING,
    )

    stop = RouteStop(
        id=10,
        route_id=1,
        shipment_id=20,
        sequence=1,
        stop_type="pickup",
        latitude=Decimal("22.572600"),
        longitude=Decimal("88.363900"),
        distance_from_previous_km=Decimal("0.00"),
    )

    session.get.side_effect = [route, shipment]

    stop_result = MagicMock()
    stop_result.scalar_one_or_none.return_value = stop

    previous_result = MagicMock()
    previous_result.scalar_one_or_none.return_value = None

    pending_result = MagicMock()
    pending_result.scalar_one_or_none.return_value = 11

    session.execute.side_effect = [
        stop_result,
        previous_result,
        pending_result,
    ]

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/routes/1/stops/10/complete"
        )

    assert response.status_code == 200
    assert response.json()["shipment_status"] == "in_transit"
    assert response.json()["execution_status"] == "completed"
    assert response.json()["route_status"] == "in_progress"

    assert shipment.status == ShipmentStatus.IN_TRANSIT
    assert stop.execution_status == "completed"
    assert stop.completed_at is not None
    session.commit.assert_awaited_once()

def test_driver_can_complete_delivery_stop():
    app = create_application()
    session = create_mock_session()

    route = create_test_route(driver_id=2)
    route.status = RouteStatus.IN_PROGRESS

    shipment = Shipment(
        id=20,
        pickup_location="Kolkata",
        delivery_location="Delhi",
        weight_kg=Decimal("10.00"),
        assigned_driver_id=2,
        route_id=1,
        status=ShipmentStatus.IN_TRANSIT,
    )

    stop = RouteStop(
        id=11,
        route_id=1,
        shipment_id=20,
        sequence=2,
        stop_type="delivery",
        execution_status="pending",
        latitude=Decimal("28.613900"),
        longitude=Decimal("77.209000"),
        distance_from_previous_km=Decimal("1303.84"),
    )

    session.get.side_effect = [route, shipment]

    stop_result = MagicMock()
    stop_result.scalar_one_or_none.return_value = stop

    previous_result = MagicMock()
    previous_result.scalar_one_or_none.return_value = None

    pending_result = MagicMock()
    pending_result.scalar_one_or_none.return_value = None

    session.execute.side_effect = [
        stop_result,
        previous_result,
        pending_result,
    ]

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/routes/1/stops/11/complete"
        )

    assert response.status_code == 200
    assert response.json()["shipment_status"] == "delivered"
    assert response.json()["execution_status"] == "completed"
    assert response.json()["route_status"] == "completed"

    assert shipment.status == ShipmentStatus.DELIVERED
    assert stop.execution_status == "completed"
    assert stop.completed_at is not None
    assert route.status == RouteStatus.COMPLETED
    session.commit.assert_awaited_once()

def test_driver_cannot_complete_stop_out_of_sequence():
    app = create_application()
    session = create_mock_session()

    route = create_test_route(driver_id=2)
    route.status = RouteStatus.IN_PROGRESS

    stop = RouteStop(
        id=11,
        route_id=1,
        shipment_id=20,
        sequence=2,
        stop_type="delivery",
        latitude=Decimal("28.613900"),
        longitude=Decimal("77.209000"),
        distance_from_previous_km=Decimal("1303.84"),
    )

    session.get.return_value = route

    stop_result = MagicMock()
    stop_result.scalar_one_or_none.return_value = stop

    previous_result = MagicMock()
    previous_result.scalar_one_or_none.return_value = 10

    session.execute.side_effect = [
        stop_result,
        previous_result,
    ]

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/routes/1/stops/11/complete"
        )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Previous route stops must be completed first"
    )
    session.commit.assert_not_awaited()


def test_driver_can_record_gps_location():
    app = create_application()
    session = create_mock_session()

    route = create_test_route(driver_id=2)
    route.status = RouteStatus.IN_PROGRESS
    session.get.return_value = route

    async def refresh_location(location):
        location.id = 101
        location.recorded_at = datetime.now(timezone.utc)
        location.created_at = datetime.now(timezone.utc)

    session.refresh.side_effect = refresh_location

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes/1/locations",
            json={
                "latitude": "22.572600",
                "longitude": "88.363900",
                "speed_kmh": "45.50",
                "heading": "180.00",
            },
        )

    assert response.status_code == 201
    assert response.json()["route_id"] == 1
    assert response.json()["driver_id"] == 2
    assert response.json()["latitude"] == "22.572600"
    assert response.json()["longitude"] == "88.363900"
    assert response.json()["speed_kmh"] == "45.50"

    session.add.assert_called_once()
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once()

def test_driver_cannot_record_gps_for_another_drivers_route():
    app = create_application()
    session = create_mock_session()

    route = create_test_route(driver_id=99)
    route.status = RouteStatus.IN_PROGRESS
    session.get.return_value = route

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes/1/locations",
            json={
                "latitude": "22.572600",
                "longitude": "88.363900",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You can only track your assigned routes"
    )
    session.add.assert_not_called()
    session.commit.assert_not_awaited()

def test_driver_cannot_record_gps_when_route_is_not_in_progress():
    app = create_application()
    session = create_mock_session()

    route = create_test_route(driver_id=2)
    session.get.return_value = route

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes/1/locations",
            json={
                "latitude": "22.572600",
                "longitude": "88.363900",
            },
        )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "GPS tracking is allowed only for routes in progress"
    )
    session.add.assert_not_called()
    session.commit.assert_not_awaited()

def test_driver_can_view_route_gps_history():
    app = create_application()
    session = create_mock_session()

    route = create_test_route(driver_id=2)
    route.status = RouteStatus.IN_PROGRESS
    session.get.return_value = route

    first_time = datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc)
    second_time = datetime(2026, 12, 29, 10, 5, tzinfo=timezone.utc)

    first_location = GPSLocation(
        id=101,
        route_id=1,
        driver_id=2,
        latitude=Decimal("22.572600"),
        longitude=Decimal("88.363900"),
        speed_kmh=Decimal("35.00"),
        heading=Decimal("180.00"),
        recorded_at=first_time,
        created_at=first_time,
    )

    second_location = GPSLocation(
        id=102,
        route_id=1,
        driver_id=2,
        latitude=Decimal("22.580000"),
        longitude=Decimal("88.370000"),
        speed_kmh=Decimal("40.00"),
        heading=Decimal("190.00"),
        recorded_at=second_time,
        created_at=second_time,
    )

    result = MagicMock()
    result.scalars.return_value.all.return_value = [
        first_location,
        second_location,
    ]
    session.execute.return_value = result

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.get("/api/v1/routes/1/locations")

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert response.json()[0]["id"] == 101
    assert response.json()[1]["id"] == 102
    assert response.json()[0]["latitude"] == "22.572600"

    session.execute.assert_awaited_once()

def test_driver_cannot_view_another_drivers_gps_history():
    app = create_application()
    session = create_mock_session()

    route = create_test_route(driver_id=99)
    route.status = RouteStatus.IN_PROGRESS
    session.get.return_value = route

    override_dependencies(
        app,
        session,
        role=UserRole.DRIVER,
        user_id=2,
    )

    with TestClient(app) as client:
        response = client.get("/api/v1/routes/1/locations")

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You can only view your assigned route tracking"
    )
    session.execute.assert_not_awaited()

def test_gps_location_rejects_invalid_coordinates():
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
            "/api/v1/routes/1/locations",
            json={
                "latitude": "91.000000",
                "longitude": "88.363900",
            },
        )

    assert response.status_code == 422
    session.get.assert_not_awaited()
    session.add.assert_not_called()
    session.commit.assert_not_awaited()
