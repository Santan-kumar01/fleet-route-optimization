from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user, require_roles
from src.core.database import get_db_session
from src.models.route import Route, RouteStatus
from src.models.shipment import Shipment, ShipmentStatus
from src.models.route_stop import RouteStop
from src.models.gps_location import GPSLocation
from src.models.user import User, UserRole
from src.models.vehicle import Vehicle, VehicleStatus
from src.schemas.route import (
    RouteCreate,
    RouteResponse,
    RouteStatusUpdate,
    RouteUpdate,
    RouteOptimizationRequest,
    RouteOptimizationResponse,
    OptimizedStopResponse,
    RouteStopExecutionResponse,
    GPSLocationCreate,
    GPSLocationResponse,
)
from src.services.route_optimizer import calculate_distance_km
from src.services.route_planner import (
    ShipmentStopInput,
    optimize_shipment_stops,
)


from src.services.assignment_validator import (
    AssignmentValidationError,
    validate_driver,
    validate_vehicle,
    validate_shipments,
    validate_route_capacity,
)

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

    if status_data.status == RouteStatus.COMPLETED:
        result = await session.execute(
            select(RouteStop.execution_status).where(
                RouteStop.route_id == route_id
            )
        )
        stop_statuses = result.scalars().all()

        if not stop_statuses or any(
            stop_status != "completed"
            for stop_status in stop_statuses
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="All route stops must be completed before completing the route",
            )

    route.status = status_data.status

    await session.commit()
    await session.refresh(route)

    return route

@router.patch(
    "/{route_id}/stops/{stop_id}/complete",
    response_model=RouteStopExecutionResponse,
)
async def complete_route_stop(
    route_id: int,
    stop_id: int,
    session: DatabaseSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> RouteStopExecutionResponse:
    """Complete a pickup or delivery stop on an active route."""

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
                detail="You can only execute your assigned routes",
            )
    elif current_user.role not in (
        UserRole.ADMIN,
        UserRole.DISPATCHER,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to execute this route",
        )

    if route.status != RouteStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Route must be in progress before completing stops",
        )

    stop_result = await session.execute(
        select(RouteStop).where(
            RouteStop.id == stop_id,
            RouteStop.route_id == route_id,
        )
    )
    stop = stop_result.scalar_one_or_none()

    if stop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route stop not found",
        )

    if stop.execution_status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Route stop is already completed",
        )

    previous_result = await session.execute(
        select(RouteStop.id)
        .where(
            RouteStop.route_id == route_id,
            RouteStop.sequence < stop.sequence,
            RouteStop.execution_status != "completed",
        )
        .limit(1)
    )

    if previous_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Previous route stops must be completed first",
        )

    shipment = await session.get(Shipment, stop.shipment_id)

    if shipment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    if stop.stop_type == "pickup":
        if shipment.status != ShipmentStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Shipment must be pending before pickup",
            )

        shipment.status = ShipmentStatus.IN_TRANSIT

    elif stop.stop_type == "delivery":
        if shipment.status != ShipmentStatus.IN_TRANSIT:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Shipment must be in transit before delivery",
            )

        shipment.status = ShipmentStatus.DELIVERED

    stop.execution_status = "completed"
    stop.completed_at = datetime.now(timezone.utc)

    await session.flush()

    pending_result = await session.execute(
        select(RouteStop.id)
        .where(
            RouteStop.route_id == route_id,
            RouteStop.execution_status == "pending",
        )
        .limit(1)
    )

    if pending_result.scalar_one_or_none() is None:
        route.status = RouteStatus.COMPLETED

    await session.commit()

    return RouteStopExecutionResponse(
        route_id=route.id,
        stop_id=stop.id,
        shipment_id=shipment.id,
        sequence=stop.sequence,
        stop_type=stop.stop_type,
        execution_status=stop.execution_status,
        completed_at=stop.completed_at,
        shipment_status=shipment.status.value,
        route_status=route.status,
    )

@router.post(
    "/{route_id}/start",
    response_model=RouteResponse,
)
async def start_route(
    route_id: int,
    session: DatabaseSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> Route:
    """Start an assigned route."""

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
                detail="You can only start your assigned routes",
            )
    elif current_user.role not in (UserRole.ADMIN, UserRole.DISPATCHER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to start this route",
        )

    if route.status != RouteStatus.PLANNED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only planned routes can be started",
        )

    result = await session.execute(
        select(RouteStop.id).where(RouteStop.route_id == route_id).limit(1)
    )

    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Route has no stops and cannot be started",
        )

    route.status = RouteStatus.IN_PROGRESS

    await session.commit()
    await session.refresh(route)

    return route

@router.post(
    "/optimize",
    response_model=RouteOptimizationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def optimize_and_assign_route(
    request: RouteOptimizationRequest,
    session: DatabaseSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> RouteOptimizationResponse:
    """Optimize shipment stops and assign them to a driver and vehicle."""

    if current_user.role not in (UserRole.ADMIN, UserRole.DISPATCHER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins and dispatchers can optimize routes.",
        )

    try:
        driver = await validate_driver(session, request.driver_id)

        vehicle = await validate_vehicle(
            session,
            request.vehicle_id,
            request.driver_id,
        )

        shipments = await validate_shipments(
            session,
            request.shipment_ids,
        )

        shipment_inputs = [
            ShipmentStopInput(
                shipment_id=shipment.id,
                pickup_latitude=shipment.pickup_latitude,
                pickup_longitude=shipment.pickup_longitude,
                delivery_latitude=shipment.delivery_latitude,
                delivery_longitude=shipment.delivery_longitude,
                weight_kg=shipment.weight_kg,
            )
            for shipment in shipments
        ]

        plan = optimize_shipment_stops(
            origin_latitude=request.origin_latitude,
            origin_longitude=request.origin_longitude,
            destination_latitude=request.destination_latitude,
            destination_longitude=request.destination_longitude,
            shipments=shipment_inputs,
            vehicle_capacity_kg=vehicle.capacity_kg,
        )

        validate_route_capacity(
            Decimal(str(plan.max_load_kg)),
            vehicle,
        )

        route = Route(
            origin_latitude=request.origin_latitude,
            origin_longitude=request.origin_longitude,
            destination_latitude=request.destination_latitude,
            destination_longitude=request.destination_longitude,
            distance_km=Decimal(str(plan.total_distance_km)).quantize(
                Decimal("0.01")
            ),
            assigned_vehicle_id=vehicle.id,
            assigned_driver_id=driver.id,
            status=RouteStatus.PLANNED,
        )

        session.add(route)
        await session.flush()

        optimized_stops = []

        for stop in plan.stops:
            distance = Decimal(
                str(stop.distance_from_previous_km)
            ).quantize(Decimal("0.01"))

            route_stop = RouteStop(
                route_id=route.id,
                shipment_id=stop.shipment_id,
                sequence=stop.sequence,
                stop_type=stop.stop_type,
                latitude=Decimal(str(stop.latitude)),
                longitude=Decimal(str(stop.longitude)),
                distance_from_previous_km=distance,
            )

            session.add(route_stop)

            optimized_stops.append(
                OptimizedStopResponse(
                    sequence=stop.sequence,
                    shipment_id=stop.shipment_id,
                    stop_type=stop.stop_type,
                    latitude=Decimal(str(stop.latitude)),
                    longitude=Decimal(str(stop.longitude)),
                    distance_from_previous_km=distance,
                )
            )

        for shipment in shipments:
            shipment.route_id = route.id
            shipment.assigned_vehicle_id = vehicle.id
            shipment.assigned_driver_id = driver.id

        vehicle.assigned_driver_id = driver.id
        vehicle.status = VehicleStatus.ASSIGNED

        await session.refresh(route)

        response = RouteOptimizationResponse(
            route=RouteResponse.model_validate(route),
            stops=optimized_stops,
            total_distance_km=Decimal(
                str(plan.total_distance_km)
            ).quantize(Decimal("0.01")),
            max_load_kg=Decimal(str(plan.max_load_kg)),
        )

        await session.commit()

        return response

    except (AssignmentValidationError, ValueError) as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception:
        await session.rollback()
        raise






@router.post(
    "/{route_id}/locations",
    response_model=GPSLocationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def record_gps_location(
    route_id: int,
    location_data: GPSLocationCreate,
    session: DatabaseSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> GPSLocation:
    """Record a GPS location for an active route."""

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
                detail="You can only track your assigned routes",
            )
        driver_id = current_user.id

    elif current_user.role in (UserRole.ADMIN, UserRole.DISPATCHER):
        if route.assigned_driver_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Route must have an assigned driver",
            )
        driver_id = route.assigned_driver_id

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to record GPS location",
        )

    if route.status != RouteStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="GPS tracking is allowed only for routes in progress",
        )

    gps_location = GPSLocation(
        route_id=route.id,
        driver_id=driver_id,
        latitude=location_data.latitude,
        longitude=location_data.longitude,
        speed_kmh=location_data.speed_kmh,
        heading=location_data.heading,
        recorded_at=location_data.recorded_at,
    )

    session.add(gps_location)
    await session.commit()
    await session.refresh(gps_location)

    return gps_location


@router.get(
    "/{route_id}/locations",
    response_model=list[GPSLocationResponse],
)
async def get_route_gps_locations(
    route_id: int,
    session: DatabaseSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[GPSLocation]:
    """Return GPS tracking history for a route."""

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
                detail="You can only view your assigned route tracking",
            )
    elif current_user.role not in (UserRole.ADMIN, UserRole.DISPATCHER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view GPS tracking",
        )

    result = await session.execute(
        select(GPSLocation)
        .where(GPSLocation.route_id == route_id)
        .order_by(
            GPSLocation.recorded_at.asc(),
            GPSLocation.id.asc(),
        )
    )

    return list(result.scalars().all())
