from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user, require_roles
from src.core.database import get_db_session
from src.models.route import Route, RouteStatus
from src.models.user import User, UserRole
from src.models.vehicle import Vehicle, VehicleStatus
from src.schemas.route import (
    RouteCreate,
    RouteResponse,
    RouteStatusUpdate,
    RouteUpdate,
)
from src.services.route_optimizer import calculate_distance_km


router = APIRouter(
    prefix="/routes",
    tags=["Routes"],
)

DatabaseSession = Annotated[AsyncSession, Depends(get_db_session)]

RouteManager = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
]


async def validate_route_assignment(
    session: AsyncSession,
    vehicle_id: int | None,
    driver_id: int | None,
) -> None:
    """Validate route vehicle and driver assignments."""

    if driver_id is not None:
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

    if (
        vehicle.assigned_driver_id is not None
        and driver_id is not None
        and vehicle.assigned_driver_id != driver_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Driver does not match the vehicle's assigned driver",
        )


def calculate_route_distance(
    origin_latitude: Decimal,
    origin_longitude: Decimal,
    destination_latitude: Decimal,
    destination_longitude: Decimal,
) -> Decimal:
    """Calculate route distance using the Haversine formula."""

    distance = calculate_distance_km(
        float(origin_latitude),
        float(origin_longitude),
        float(destination_latitude),
        float(destination_longitude),
    )

    return Decimal(str(round(distance, 2)))


@router.post(
    "",
    response_model=RouteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_route(
    route_data: RouteCreate,
    session: DatabaseSession,
    current_user: RouteManager,
) -> Route:
    """Create a route and calculate its distance."""

    await validate_route_assignment(
        session,
        route_data.assigned_vehicle_id,
        route_data.assigned_driver_id,
    )

    route_values = route_data.model_dump()
    route_values["status"] = RouteStatus.PLANNED

    route_values["distance_km"] = calculate_route_distance(
        route_data.origin_latitude,
        route_data.origin_longitude,
        route_data.destination_latitude,
        route_data.destination_longitude,
    )

    route = Route(**route_values)

    session.add(route)
    await session.commit()
    await session.refresh(route)

    return route


@router.get(
    "",
    response_model=list[RouteResponse],
)
async def list_routes(
    session: DatabaseSession,
    current_user: RouteManager,
) -> list[Route]:
    """Return all routes."""

    result = await session.execute(
        select(Route).order_by(Route.id)
    )

    return list(result.scalars().all())


@router.get(
    "/{route_id}",
    response_model=RouteResponse,
)
async def get_route(
    route_id: int,
    session: DatabaseSession,
    current_user: RouteManager,
) -> Route:
    """Return route details by ID."""

    route = await session.get(Route, route_id)

    if route is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route not found",
        )

    return route


@router.patch(
    "/{route_id}",
    response_model=RouteResponse,
)
async def update_route(
    route_id: int,
    route_data: RouteUpdate,
    session: DatabaseSession,
    current_user: RouteManager,
) -> Route:
    """Update a planned route."""

    route = await session.get(Route, route_id)

    if route is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route not found",
        )

    if route.status != RouteStatus.PLANNED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only planned routes can be edited",
        )

    update_data = route_data.model_dump(exclude_unset=True)

    coordinate_fields = (
        "origin_latitude",
        "origin_longitude",
        "destination_latitude",
        "destination_longitude",
    )

    for field in coordinate_fields:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field} cannot be null",
            )

    new_vehicle_id = update_data.get(
        "assigned_vehicle_id",
        route.assigned_vehicle_id,
    )
    new_driver_id = update_data.get(
        "assigned_driver_id",
        route.assigned_driver_id,
    )

    await validate_route_assignment(
        session,
        new_vehicle_id,
        new_driver_id,
    )

    new_origin_latitude = update_data.get(
        "origin_latitude",
        route.origin_latitude,
    )
    new_origin_longitude = update_data.get(
        "origin_longitude",
        route.origin_longitude,
    )
    new_destination_latitude = update_data.get(
        "destination_latitude",
        route.destination_latitude,
    )
    new_destination_longitude = update_data.get(
        "destination_longitude",
        route.destination_longitude,
    )

    for field, value in update_data.items():
        setattr(route, field, value)

    if any(field in update_data for field in coordinate_fields):
        route.distance_km = calculate_route_distance(
            new_origin_latitude,
            new_origin_longitude,
            new_destination_latitude,
            new_destination_longitude,
        )

    await session.commit()
    await session.refresh(route)

    return route


@router.patch(
    "/{route_id}/status",
    response_model=RouteResponse,
)
async def update_route_status(
    route_id: int,
    status_data: RouteStatusUpdate,
    session: DatabaseSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> Route:
    """Update route status with role and transition validation."""

    route = await session.get(Route, route_id)

    if route is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route not found",
        )

    if current_user.role == UserRole.DRIVER:
        if route.assigned_driver_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your assigned routes",
            )
    elif current_user.role not in (
        UserRole.ADMIN,
        UserRole.DISPATCHER,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update route status",
        )

    allowed_transitions = {
        RouteStatus.PLANNED: (
            RouteStatus.IN_PROGRESS,
            RouteStatus.CANCELLED,
        ),
        RouteStatus.IN_PROGRESS: (
            RouteStatus.COMPLETED,
            RouteStatus.CANCELLED,
        ),
    }

    allowed_statuses = allowed_transitions.get(route.status, ())

    if status_data.status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Invalid route status transition",
        )

    route.status = status_data.status

    await session.commit()
    await session.refresh(route)

    return route
