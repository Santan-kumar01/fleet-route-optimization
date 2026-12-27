from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.models.shipment import Shipment, ShipmentStatus
from src.models.user import User, UserRole
from src.models.vehicle import Vehicle, VehicleStatus
from src.services.assignment_validator import (
    AssignmentValidationError,
    validate_driver,
    validate_vehicle,
    validate_shipments,
    validate_route_capacity,
)


def make_driver():
    return User(
        id=1,
        full_name="Test Driver",
        email="driver@example.com",
        hashed_password="test-hash",
        role=UserRole.DRIVER,
        is_active=True,
    )


def make_vehicle():
    return Vehicle(
        id=1,
        registration_number="WB12AB1234",
        make="Tata",
        model="Ace",
        capacity_kg=Decimal("1000.00"),
        status=VehicleStatus.AVAILABLE,
        assigned_driver_id=1,
    )


def make_shipment(**overrides):
    data = {
        "id": 1,
        "pickup_location": "Kolkata",
        "delivery_location": "Delhi",
        "pickup_latitude": Decimal("22.5726"),
        "pickup_longitude": Decimal("88.3639"),
        "delivery_latitude": Decimal("28.6139"),
        "delivery_longitude": Decimal("77.2090"),
        "weight_kg": Decimal("250.00"),
        "assigned_vehicle_id": None,
        "assigned_driver_id": None,
        "route_id": None,
        "status": ShipmentStatus.PENDING,
    }
    data.update(overrides)
    return Shipment(**data)


def make_session(result):
    session = AsyncMock()
    session.execute.return_value = result
    return session


def make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


def make_shipment_result(shipments):
    result = MagicMock()
    result.scalars.return_value.all.return_value = shipments
    return result


@pytest.mark.asyncio
async def test_validate_driver_success():
    driver = make_driver()
    session = make_session(make_scalar_result(driver))

    result = await validate_driver(session, 1)

    assert result is driver
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_validate_driver_not_found():
    session = make_session(make_scalar_result(None))

    with pytest.raises(AssignmentValidationError, match="active driver"):
        await validate_driver(session, 1)


@pytest.mark.asyncio
async def test_validate_driver_rejects_invalid_id():
    session = AsyncMock()

    with pytest.raises(AssignmentValidationError, match="positive"):
        await validate_driver(session, 0)

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_validate_vehicle_success():
    vehicle = make_vehicle()
    session = make_session(make_scalar_result(vehicle))

    result = await validate_vehicle(session, 1, 1)

    assert result is vehicle
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_validate_vehicle_not_found():
    session = make_session(make_scalar_result(None))

    with pytest.raises(AssignmentValidationError, match="not found"):
        await validate_vehicle(session, 1, 1)


@pytest.mark.asyncio
async def test_validate_vehicle_not_available():
    vehicle = make_vehicle()
    vehicle.status = VehicleStatus.MAINTENANCE
    session = make_session(make_scalar_result(vehicle))

    with pytest.raises(AssignmentValidationError, match="not available"):
        await validate_vehicle(session, 1, 1)


@pytest.mark.asyncio
async def test_validate_vehicle_driver_mismatch():
    vehicle = make_vehicle()
    vehicle.assigned_driver_id = 2
    session = make_session(make_scalar_result(vehicle))

    with pytest.raises(AssignmentValidationError, match="does not match"):
        await validate_vehicle(session, 1, 1)


@pytest.mark.asyncio
async def test_validate_shipments_success():
    shipment = make_shipment()
    session = make_session(make_shipment_result([shipment]))

    result = await validate_shipments(session, [1])

    assert result == [shipment]
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_validate_shipments_empty_list():
    session = AsyncMock()

    with pytest.raises(AssignmentValidationError, match="At least one"):
        await validate_shipments(session, [])

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_validate_shipments_duplicate_ids():
    session = AsyncMock()

    with pytest.raises(AssignmentValidationError, match="Duplicate"):
        await validate_shipments(session, [1, 1])

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_validate_shipments_rejects_non_positive_id():
    session = AsyncMock()

    with pytest.raises(AssignmentValidationError, match="positive"):
        await validate_shipments(session, [0])

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_validate_shipments_not_found():
    session = make_session(make_shipment_result([]))

    with pytest.raises(AssignmentValidationError, match="not found"):
        await validate_shipments(session, [1])


@pytest.mark.asyncio
async def test_validate_shipments_rejects_non_pending():
    shipment = make_shipment(status=ShipmentStatus.IN_TRANSIT)
    session = make_session(make_shipment_result([shipment]))

    with pytest.raises(AssignmentValidationError, match="not pending"):
        await validate_shipments(session, [1])


@pytest.mark.asyncio
async def test_validate_shipments_rejects_already_assigned():
    shipment = make_shipment(route_id=5)
    session = make_session(make_shipment_result([shipment]))

    with pytest.raises(AssignmentValidationError, match="already assigned"):
        await validate_shipments(session, [1])


@pytest.mark.asyncio
async def test_validate_shipments_rejects_missing_gps():
    shipment = make_shipment(pickup_latitude=None)
    session = make_session(make_shipment_result([shipment]))

    with pytest.raises(AssignmentValidationError, match="GPS coordinates"):
        await validate_shipments(session, [1])


@pytest.mark.asyncio
async def test_validate_shipments_rejects_invalid_weight():
    shipment = make_shipment(weight_kg=Decimal("0"))
    session = make_session(make_shipment_result([shipment]))

    with pytest.raises(AssignmentValidationError, match="invalid weight"):
        await validate_shipments(session, [1])


def test_validate_route_capacity_success():
    vehicle = make_vehicle()

    validate_route_capacity(Decimal("750.00"), vehicle)


def test_validate_route_capacity_exceeded():
    vehicle = make_vehicle()

    with pytest.raises(AssignmentValidationError, match="exceeds vehicle capacity"):
        validate_route_capacity(Decimal("1200.00"), vehicle)


@pytest.mark.parametrize(
    "load",
    [
        Decimal("0"),
        Decimal("-10"),
        Decimal("NaN"),
    ],
)
def test_validate_route_capacity_rejects_invalid_load(load):
    vehicle = make_vehicle()

    with pytest.raises(AssignmentValidationError, match="positive finite"):
        validate_route_capacity(load, vehicle)
