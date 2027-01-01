
from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from src.models.route import Route, RouteStatus
from src.models.route_stop import RouteStop
from src.models.shipment import Shipment, ShipmentStatus
from src.models.user import User, UserRole


async def get_overall_analytics(
    session: AsyncSession,
) -> dict:
    """Calculate overall fleet and delivery analytics."""

    route_result = await session.execute(
        select(
            func.count(Route.id),
            func.sum(
                case(
                    (Route.status == RouteStatus.COMPLETED, 1),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (Route.status == RouteStatus.IN_PROGRESS, 1),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (Route.status == RouteStatus.CANCELLED, 1),
                    else_=0,
                )
            ),
            func.coalesce(func.avg(Route.distance_km), 0),
            func.coalesce(func.sum(Route.distance_km), 0),
        )
    )

    (
        total_routes,
        completed_routes,
        in_progress_routes,
        cancelled_routes,
        average_route_distance,
        total_distance,
    ) = route_result.one()

    shipment_result = await session.execute(
        select(
            func.count(Shipment.id),
            func.sum(
                case(
                    (Shipment.status == ShipmentStatus.DELIVERED, 1),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (Shipment.status == ShipmentStatus.IN_TRANSIT, 1),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (Shipment.status == ShipmentStatus.PENDING, 1),
                    else_=0,
                )
            ),
        )
    )

    (
        total_shipments,
        delivered_shipments,
        in_transit_shipments,
        pending_shipments,
    ) = shipment_result.one()

    pickup_stop = aliased(RouteStop)
    delivery_stop = aliased(RouteStop)

    duration_result = await session.execute(
        select(
            func.avg(
                func.extract(
                    "epoch",
                    delivery_stop.completed_at
                    - pickup_stop.completed_at,
                ) / 60.0
            )
        )
        .select_from(pickup_stop)
        .join(
            delivery_stop,
            and_(
                delivery_stop.route_id == pickup_stop.route_id,
                delivery_stop.shipment_id == pickup_stop.shipment_id,
                delivery_stop.stop_type == "delivery",
            ),
        )
        .where(
            pickup_stop.stop_type == "pickup",
            pickup_stop.execution_status == "completed",
            delivery_stop.execution_status == "completed",
            pickup_stop.completed_at.is_not(None),
            delivery_stop.completed_at.is_not(None),
            delivery_stop.completed_at >= pickup_stop.completed_at,
        )
    )

    average_delivery_time = duration_result.scalar_one()

    delivered_count = delivered_shipments or 0

    delivery_success_rate = (
        (delivered_count / total_shipments) * 100
        if total_shipments
        else 0.0
    )

    return {
        "total_routes": total_routes or 0,
        "completed_routes": completed_routes or 0,
        "in_progress_routes": in_progress_routes or 0,
        "cancelled_routes": cancelled_routes or 0,
        "total_distance_km": float(total_distance or 0),
        "average_route_distance_km": float(
            average_route_distance or 0
        ),
        "total_shipments": total_shipments or 0,
        "delivered_shipments": delivered_count,
        "in_transit_shipments": in_transit_shipments or 0,
        "pending_shipments": pending_shipments or 0,
        "delivery_success_rate": round(delivery_success_rate, 2),
        "average_delivery_time_minutes": round(
            float(average_delivery_time or 0), 2
        ),
    }


async def get_driver_performance(
    session: AsyncSession,
) -> list[dict]:
    """Calculate route and delivery performance for each driver."""

    driver_result = await session.execute(
        select(User).where(User.role == UserRole.DRIVER)
    )

    drivers = driver_result.scalars().all()
    performance = []

    for driver in drivers:
        route_result = await session.execute(
            select(
                func.count(Route.id),
                func.sum(
                    case(
                        (Route.status == RouteStatus.COMPLETED, 1),
                        else_=0,
                    )
                ),
                func.coalesce(func.sum(Route.distance_km), 0),
            ).where(Route.assigned_driver_id == driver.id)
        )

        total_routes, completed_routes, total_distance = (
            route_result.one()
        )

        shipment_result = await session.execute(
            select(
                func.count(Shipment.id),
                func.sum(
                    case(
                        (
                            Shipment.status == ShipmentStatus.DELIVERED,
                            1,
                        ),
                        else_=0,
                    )
                ),
            ).where(Shipment.assigned_driver_id == driver.id)
        )

        total_shipments, delivered_shipments = shipment_result.one()

        delivered_count = delivered_shipments or 0

        success_rate = (
            (delivered_count / total_shipments) * 100
            if total_shipments
            else 0.0
        )

        performance.append(
            {
                "driver_id": driver.id,
                "driver_name": driver.full_name,
                "total_routes": total_routes or 0,
                "completed_routes": completed_routes or 0,
                "total_distance_km": float(total_distance or 0),
                "total_shipments": total_shipments or 0,
                "delivered_shipments": delivered_count,
                "delivery_success_rate": round(success_rate, 2),
            }
        )

    return performance
