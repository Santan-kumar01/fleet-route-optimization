from sqlalchemy.orm import configure_mappers

from src.models import (
    Base,
    User,
    UserRole,
    Vehicle,
    VehicleStatus,
    Shipment,
    ShipmentStatus,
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
