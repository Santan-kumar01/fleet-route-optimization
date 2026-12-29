from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user, require_roles
from src.core.database import get_db_session
from src.models.shipment import Shipment, ShipmentStatus
from src.models.user import User, UserRole
from src.models.vehicle import Vehicle, VehicleStatus
from src.schemas.shipment import (
    ShipmentCreate,
    ShipmentResponse,
    ShipmentStatusUpdate,
    ShipmentUpdate,
)

from src.services.assignment_validator import (
    AssignmentValidationError,
    validate_driver,
)

router = APIRouter(
    prefix="/shipments",
    tags=["Shipments"],
)

DatabaseSession = Annotated[AsyncSession, Depends(get_db_session)]

ShipmentManager = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
]


async def validate_assignment(
    session: AsyncSession,
    vehicle_id: int | None,
    driver_id: int | None,
    weight_kg,
) -> None:
    """Validate vehicle capacity, availability and driver assignment."""

    if driver_id is not None:
        try:
            await validate_driver(session, driver_id)
        except AssignmentValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned driver does not exist or is not an active driver",
            ) from exc
    if vehicle_id is None:
        return

    vehicle = await session.get(Vehicle, vehicle_id)

    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned vehicle not found",
        )

    if vehicle.status != VehicleStatus.AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned vehicle is not available",
        )

    if weight_kg > vehicle.capacity_kg:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Shipment weight exceeds vehicle capacity",
        )

    if (
        vehicle.assigned_driver_id is not None
        and driver_id is not None
        and vehicle.assigned_driver_id != driver_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Driver does not match the vehicle's assigned driver",
        )


@router.post(
    "",
    response_model=ShipmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_shipment(
    shipment_data: ShipmentCreate,
    session: DatabaseSession,
    current_user: ShipmentManager,
) -> Shipment:
    """Create a shipment."""

    await validate_assignment(
        session,
        shipment_data.assigned_vehicle_id,
        shipment_data.assigned_driver_id,
        shipment_data.weight_kg,
    )

    shipment = Shipment(**shipment_data.model_dump(), status=ShipmentStatus.PENDING)
    session.add(shipment)

    await session.commit()
    await session.refresh(shipment)

    return shipment


@router.get(
    "",
    response_model=list[ShipmentResponse],
)
async def list_shipments(
    session: DatabaseSession,
    current_user: ShipmentManager,
) -> list[Shipment]:
    """List all shipments."""

    result = await session.execute(
        select(Shipment).order_by(Shipment.id)
    )

    return list(result.scalars().all())


@router.get(
    "/{shipment_id}",
    response_model=ShipmentResponse,
)
async def get_shipment(
    shipment_id: int,
    session: DatabaseSession,
    current_user: ShipmentManager,
) -> Shipment:
    """Get shipment details."""

    shipment = await session.get(Shipment, shipment_id)

    if shipment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    return shipment


@router.patch(
    "/{shipment_id}",
    response_model=ShipmentResponse,
)
async def update_shipment(
    shipment_id: int,
    shipment_data: ShipmentUpdate,
    session: DatabaseSession,
    current_user: ShipmentManager,
) -> Shipment:
    """Update shipment details."""

    shipment = await session.get(Shipment, shipment_id)

    if shipment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    if shipment.status != ShipmentStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending shipments can be edited",
        )

    update_data = shipment_data.model_dump(exclude_unset=True)

    for field in (
        "pickup_location",
        "delivery_location",
        "weight_kg",
    ):
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field} cannot be null",
            )

    new_vehicle_id = update_data.get(
        "assigned_vehicle_id",
        shipment.assigned_vehicle_id,
    )
    new_driver_id = update_data.get(
        "assigned_driver_id",
        shipment.assigned_driver_id,
    )
    new_weight = update_data.get(
        "weight_kg",
        shipment.weight_kg,
    )

    await validate_assignment(
        session,
        new_vehicle_id,
        new_driver_id,
        new_weight,
    )

    for field, value in update_data.items():
        setattr(shipment, field, value)

    await session.commit()
    await session.refresh(shipment)

    return shipment


@router.patch(
    "/{shipment_id}/status",
    response_model=ShipmentResponse,
)
async def update_shipment_status(
    shipment_id: int,
    status_data: ShipmentStatusUpdate,
    session: DatabaseSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> Shipment:
    """Update shipment status with role and transition validation."""

    shipment = await session.get(Shipment, shipment_id)

    if shipment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    if shipment.route_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Route-assigned shipment status must be updated through route stop completion",
        )

    if current_user.role == UserRole.DRIVER:
        if shipment.assigned_driver_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your assigned shipments",
            )
    elif current_user.role not in (UserRole.ADMIN, UserRole.DISPATCHER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update shipment status",
        )

    allowed_transitions = {
        ShipmentStatus.PENDING: ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.IN_TRANSIT: ShipmentStatus.DELIVERED,
    }

    expected_status = allowed_transitions.get(shipment.status)

    if status_data.status != expected_status:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Invalid shipment status transition",
        )

    shipment.status = status_data.status

    await session.commit()
    await session.refresh(shipment)

    return shipment


