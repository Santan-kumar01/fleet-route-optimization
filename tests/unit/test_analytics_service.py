from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.services.analytics_service import (
    get_driver_performance,
    get_overall_analytics,
)


def mock_result(one_value=None, scalar_value=None, drivers=None):
    result = MagicMock()

    if one_value is not None:
        result.one.return_value = one_value

    result.scalar_one.return_value = scalar_value

    if drivers is not None:
        result.scalars.return_value.all.return_value = drivers

    return result


@pytest.mark.asyncio
async def test_overall_analytics_calculates_metrics():
    session = AsyncMock()

    route_result = mock_result(
        one_value=(
            10, 6, 2, 1,
            Decimal("50.00"),
            Decimal("500.00"),
        )
    )

    shipment_result = mock_result(
        one_value=(20, 15, 3, 2)
    )

    duration_result = mock_result(
        scalar_value=120.0
    )

    session.execute.side_effect = [
        route_result,
        shipment_result,
        duration_result,
    ]

    result = await get_overall_analytics(session)

    assert result["total_routes"] == 10
    assert result["completed_routes"] == 6
    assert result["total_distance_km"] == 500.0
    assert result["average_route_distance_km"] == 50.0
    assert result["total_shipments"] == 20
    assert result["delivered_shipments"] == 15
    assert result["delivery_success_rate"] == 75.0
    assert result["average_delivery_time_minutes"] == 120.0


@pytest.mark.asyncio
async def test_overall_analytics_handles_empty_database():
    session = AsyncMock()

    route_result = mock_result(
        one_value=(0, None, None, None, 0, 0)
    )

    shipment_result = mock_result(
        one_value=(0, None, None, None)
    )

    duration_result = mock_result(
        scalar_value=None
    )

    session.execute.side_effect = [
        route_result,
        shipment_result,
        duration_result,
    ]

    result = await get_overall_analytics(session)

    assert result["total_routes"] == 0
    assert result["total_shipments"] == 0
    assert result["delivery_success_rate"] == 0.0
    assert result["average_delivery_time_minutes"] == 0.0


@pytest.mark.asyncio
async def test_driver_performance_calculates_metrics():
    session = AsyncMock()

    drivers = [
        SimpleNamespace(
            id=2,
            full_name="Driver One",
        ),
        SimpleNamespace(
            id=3,
            full_name="Driver Two",
        ),
    ]

    driver_result = mock_result(drivers=drivers)

    driver_one_routes = mock_result(
        one_value=(5, 4, Decimal("250.00"))
    )
    driver_one_shipments = mock_result(
        one_value=(10, 8)
    )

    driver_two_routes = mock_result(
        one_value=(2, 1, Decimal("100.00"))
    )
    driver_two_shipments = mock_result(
        one_value=(5, 3)
    )

    session.execute.side_effect = [
        driver_result,
        driver_one_routes,
        driver_one_shipments,
        driver_two_routes,
        driver_two_shipments,
    ]

    result = await get_driver_performance(session)

    assert len(result) == 2

    assert result[0]["driver_name"] == "Driver One"
    assert result[0]["total_routes"] == 5
    assert result[0]["completed_routes"] == 4
    assert result[0]["delivery_success_rate"] == 80.0

    assert result[1]["driver_name"] == "Driver Two"
    assert result[1]["total_routes"] == 2
    assert result[1]["delivered_shipments"] == 3
    assert result[1]["delivery_success_rate"] == 60.0
