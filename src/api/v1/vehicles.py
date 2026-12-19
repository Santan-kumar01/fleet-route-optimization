from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import require_roles
from src.core.database import get_db_session
from src.models.user import User, UserRole
from src.models.vehicle import Vehicle
from src.schemas.vehicle import (
    VehicleCreate,
    VehicleResponse,
    VehicleUpdate,
)


router = APIRouter(
    prefix="/vehicles",
    tags=["Vehicles"],
)

DatabaseSession = Annotated[AsyncSession, Depends(get_db_session)]

VehicleManager = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
]


async def validate_driver(
    session: AsyncSession,
    driver_id: int | None,
) -> None:
    """Validate that an assigned driver exists and is active."""

    if driver_id is None:
        return

    result = await session.execute(
        select(User).where(
            User.id == driver_id,
            User.role == UserRole.DRIVER,
            User.is_active.is_(True),
        )
    )

    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned driver does not exist or is not an active driver",
        )


@router.post(
    "",
    response_model=VehicleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_vehicle(
    vehicle_data: VehicleCreate,
    session: DatabaseSession,
    current_user: VehicleManager,
) -> Vehicle:
    """Create a new vehicle."""

    await validate_driver(
        session,
        vehicle_data.assigned_driver_id,
    )

    vehicle = Vehicle(**vehicle_data.model_dump())

    session.add(vehicle)

    try:
        await session.commit()
        await session.refresh(vehicle)
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vehicle registration number already exists",
        )

    return vehicle


@router.get(
    "",
    response_model=list[VehicleResponse],
)
async def list_vehicles(
    session: DatabaseSession,
    current_user: VehicleManager,
) -> list[Vehicle]:
    """Return all vehicles."""

    result = await session.execute(
        select(Vehicle).order_by(Vehicle.id)
    )

    return list(result.scalars().all())


@router.get(
    "/{vehicle_id}",
    response_model=VehicleResponse,
)
async def get_vehicle(
    vehicle_id: int,
    session: DatabaseSession,
    current_user: VehicleManager,
) -> Vehicle:
    """Return a vehicle by ID."""

    vehicle = await session.get(Vehicle, vehicle_id)

    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found",
        )

    return vehicle


@router.patch(
    "/{vehicle_id}",
    response_model=VehicleResponse,
)
async def update_vehicle(
    vehicle_id: int,
    vehicle_data: VehicleUpdate,
    session: DatabaseSession,
    current_user: VehicleManager,
) -> Vehicle:
    """Update an existing vehicle."""

    vehicle = await session.get(Vehicle, vehicle_id)

    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found",
        )

    update_data = vehicle_data.model_dump(exclude_unset=True)

    for field in ("registration_number", "make", "model", "capacity_kg", "status"):
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field} cannot be null",
            )

    if "assigned_driver_id" in update_data:
        await validate_driver(
            session,
            update_data["assigned_driver_id"],
        )

    for field, value in update_data.items():
        setattr(vehicle, field, value)

    try:
        await session.commit()
        await session.refresh(vehicle)
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vehicle registration number already exists",
        )

    return vehicle


@router.delete(
    "/{vehicle_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_vehicle(
    vehicle_id: int,
    session: DatabaseSession,
    current_user: VehicleManager,
) -> None:
    """Delete a vehicle."""

    vehicle = await session.get(Vehicle, vehicle_id)

    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found",
        )

    await session.delete(vehicle)
    await session.commit()
