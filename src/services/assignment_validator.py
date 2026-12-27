from decimal import Decimal
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.shipment import Shipment, ShipmentStatus
from src.models.user import User, UserRole
from src.models.vehicle import Vehicle, VehicleStatus


class AssignmentValidationError(ValueError):
    """Raised when a route assignment violates business rules."""


async def validate_driver(
    session: AsyncSession,
    driver_id: int,
) -> User:
    """Ensure the selected driver exists and is active."""

    if driver_id <= 0:
        raise AssignmentValidationError("Driver ID must be positive.")

    result = await session.execute(
        select(User)
        .where(
            User.id == driver_id,
            User.role == UserRole.DRIVER,
            User.is_active.is_(True),
        )
        .with_for_update()
    )

    driver = result.scalar_one_or_none()

    if driver is None:
        raise AssignmentValidationError(
            "Assigned driver does not exist or is not an active driver."
        )

    return driver


async def validate_vehicle(
    session: AsyncSession,
    vehicle_id: int,
    driver_id: int,
) -> Vehicle:
    """Ensure the vehicle is available and matches the selected driver."""

    if vehicle_id <= 0:
        raise AssignmentValidationError("Vehicle ID must be positive.")

    result = await session.execute(
        select(Vehicle)
        .where(Vehicle.id == vehicle_id)
        .with_for_update()
    )

    vehicle = result.scalar_one_or_none()

    if vehicle is None:
        raise AssignmentValidationError("Assigned vehicle not found.")

    if vehicle.status != VehicleStatus.AVAILABLE:
        raise AssignmentValidationError("Assigned vehicle is not available.")

    if (
        vehicle.assigned_driver_id is not None
        and vehicle.assigned_driver_id != driver_id
    ):
        raise AssignmentValidationError(
            "Driver does not match the vehicle's assigned driver."
        )

    return vehicle


async def validate_shipments(
    session: AsyncSession,
    shipment_ids: Sequence[int],
) -> list[Shipment]:
    """Validate shipment eligibility for route assignment."""

    if not shipment_ids:
        raise AssignmentValidationError(
            "At least one shipment is required."
        )

    if any(shipment_id <= 0 for shipment_id in shipment_ids):
        raise AssignmentValidationError(
            "Shipment IDs must be positive."
        )

    if len(set(shipment_ids)) != len(shipment_ids):
        raise AssignmentValidationError(
            "Duplicate shipment IDs are not allowed."
        )

    result = await session.execute(
        select(Shipment)
        .where(Shipment.id.in_(shipment_ids))
        .with_for_update()
    )

    shipments = result.scalars().all()
    shipment_map = {shipment.id: shipment for shipment in shipments}

    if len(shipment_map) != len(shipment_ids):
        raise AssignmentValidationError(
            "One or more shipments were not found."
        )

    validated_shipments = []

    for shipment_id in shipment_ids:
        shipment = shipment_map[shipment_id]

        if shipment.status != ShipmentStatus.PENDING:
            raise AssignmentValidationError(
                f"Shipment {shipment_id} is not pending."
            )

        if (
            shipment.route_id is not None
            or shipment.assigned_vehicle_id is not None
            or shipment.assigned_driver_id is not None
        ):
            raise AssignmentValidationError(
                f"Shipment {shipment_id} is already assigned."
            )

        coordinates = (
            shipment.pickup_latitude,
            shipment.pickup_longitude,
            shipment.delivery_latitude,
            shipment.delivery_longitude,
        )

        if any(coordinate is None for coordinate in coordinates):
            raise AssignmentValidationError(
                f"Shipment {shipment_id} is missing GPS coordinates."
            )

        if not shipment.weight_kg.is_finite() or shipment.weight_kg <= 0:
            raise AssignmentValidationError(
                f"Shipment {shipment_id} has an invalid weight."
            )

        validated_shipments.append(shipment)

    return validated_shipments


def validate_route_capacity(
    max_load_kg: Decimal,
    vehicle: Vehicle,
) -> None:
    """Ensure the optimized route's maximum load fits the vehicle."""

    if not max_load_kg.is_finite() or max_load_kg <= 0:
        raise AssignmentValidationError(
            "Maximum route load must be a positive finite number."
        )

    if max_load_kg > vehicle.capacity_kg:
        raise AssignmentValidationError(
            "Optimized route load exceeds vehicle capacity."
        )
