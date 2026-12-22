from sqlalchemy.orm import configure_mappers

from src.models import (
    Base,
    User,
    UserRole,
    Vehicle,
    VehicleStatus,
    Shipment,
    ShipmentStatus,
    Route,
    RouteStatus,
)


def test_user_model_table_structure():
    assert User.__tablename__ == "users"
    assert "email" in User.__table__.columns
    assert "hashed_password" in User.__table__.columns
    assert User.__table__.c.email.unique is True


def test_user_role_values():
    assert UserRole.ADMIN.value == "admin"
    assert UserRole.DISPATCHER.value == "dispatcher"
    assert UserRole.DRIVER.value == "driver"


def test_vehicle_model_table_structure():
    assert Vehicle.__tablename__ == "vehicles"
    assert "registration_number" in Vehicle.__table__.columns
    assert Vehicle.__table__.c.registration_number.unique is True


def test_vehicle_status_values():
    assert VehicleStatus.AVAILABLE.value == "available"
    assert VehicleStatus.ASSIGNED.value == "assigned"
    assert VehicleStatus.MAINTENANCE.value == "maintenance"
    assert VehicleStatus.INACTIVE.value == "inactive"


def test_vehicle_driver_foreign_key():
    foreign_keys = Vehicle.__table__.c.assigned_driver_id.foreign_keys

    assert len(foreign_keys) == 1

    foreign_key = next(iter(foreign_keys))

    assert foreign_key.target_fullname == "users.id"
    assert foreign_key.ondelete == "SET NULL"


def test_vehicle_capacity_constraint():
    constraints = Vehicle.__table__.constraints

    capacity_constraint = next(
        constraint
        for constraint in constraints
        if constraint.name == "ck_vehicles_positive_capacity"
    )

    assert "capacity_kg > 0" in str(capacity_constraint.sqltext)


def test_user_vehicle_relationship():
    configure_mappers()

    user = User(
        full_name="Test Driver",
        email="driver@example.com",
        hashed_password="test-hashed-password",
        role=UserRole.DRIVER,
    )

    vehicle = Vehicle(
        registration_number="WB-01-AB-1234",
        make="Tata",
        model="Ace",
        capacity_kg=750,
        assigned_driver=user,
    )

    assert vehicle.assigned_driver is user
    assert vehicle in user.assigned_vehicles


def test_shipment_model_table_structure():
    assert Shipment.__tablename__ == "shipments"

    assert "pickup_location" in Shipment.__table__.columns
    assert "delivery_location" in Shipment.__table__.columns
    assert "weight_kg" in Shipment.__table__.columns
    assert "assigned_vehicle_id" in Shipment.__table__.columns
    assert "assigned_driver_id" in Shipment.__table__.columns
    assert "status" in Shipment.__table__.columns


def test_shipment_status_values():
    assert ShipmentStatus.PENDING.value == "pending"
    assert ShipmentStatus.IN_TRANSIT.value == "in_transit"
    assert ShipmentStatus.DELIVERED.value == "delivered"


def test_shipment_default_status():
    status_column = Shipment.__table__.c.status

    assert status_column.default.arg == ShipmentStatus.PENDING
    assert status_column.server_default.arg == "pending"


def test_shipment_vehicle_foreign_key():
    foreign_keys = Shipment.__table__.c.assigned_vehicle_id.foreign_keys

    foreign_key = next(iter(foreign_keys))

    assert foreign_key.target_fullname == "vehicles.id"
    assert foreign_key.ondelete == "SET NULL"


def test_shipment_driver_foreign_key():
    foreign_keys = Shipment.__table__.c.assigned_driver_id.foreign_keys

    foreign_key = next(iter(foreign_keys))

    assert foreign_key.target_fullname == "users.id"
    assert foreign_key.ondelete == "SET NULL"


def test_shipment_weight_constraint():
    constraints = Shipment.__table__.constraints

    weight_constraint = next(
        constraint
        for constraint in constraints
        if constraint.name == "ck_shipments_positive_weight"
    )

    assert "weight_kg > 0" in str(weight_constraint.sqltext)


def test_all_models_registered_in_metadata():
    assert "users" in Base.metadata.tables
    assert "vehicles" in Base.metadata.tables
    assert "shipments" in Base.metadata.tables


def test_route_model_table_structure():
    assert Route.__tablename__ == "routes"

    expected_columns = [
        "origin_latitude",
        "origin_longitude",
        "destination_latitude",
        "destination_longitude",
        "distance_km",
        "assigned_vehicle_id",
        "assigned_driver_id",
        "status",
    ]

    for column in expected_columns:
        assert column in Route.__table__.columns


def test_route_status_values():
    assert RouteStatus.PLANNED.value == "planned"
    assert RouteStatus.IN_PROGRESS.value == "in_progress"
    assert RouteStatus.COMPLETED.value == "completed"
    assert RouteStatus.CANCELLED.value == "cancelled"


def test_route_shipment_foreign_key():
    foreign_keys = Shipment.__table__.c.route_id.foreign_keys

    foreign_key = next(iter(foreign_keys))

    assert foreign_key.target_fullname == "routes.id"
    assert foreign_key.ondelete == "SET NULL"


def test_route_shipment_relationship():
    configure_mappers()

    route = Route(
        origin_latitude=22.5726,
        origin_longitude=88.3639,
        destination_latitude=28.6139,
        destination_longitude=77.2090,
        distance_km=1300,
    )

    shipment = Shipment(
        pickup_location="Kolkata",
        delivery_location="Delhi",
        weight_kg=100,
        route=route,
    )

    assert shipment.route is route
    assert shipment in route.shipments


def test_route_registered_in_metadata():
    assert "routes" in Base.metadata.tables
