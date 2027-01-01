from typing import Annotated

from fastapi import APIRouter, Depends

from src.api.dependencies import require_roles
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db_session
from src.models.user import User, UserRole
from src.schemas.analytics import (
    DriverPerformanceResponse,
    OverallAnalyticsResponse,
)
from src.services.analytics_service import (
    get_driver_performance,
    get_overall_analytics,
)

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
)


@router.get(
    "/overview",
    response_model=OverallAnalyticsResponse,
)
async def analytics_overview(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[
        User,
        Depends(
            require_roles(
                UserRole.ADMIN,
                UserRole.DISPATCHER,
            )
        ),
    ],
):
    """Return overall fleet and delivery analytics."""

    return await get_overall_analytics(session)


@router.get(
    "/drivers",
    response_model=list[DriverPerformanceResponse],
)
async def driver_performance(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[
        User,
        Depends(
            require_roles(
                UserRole.ADMIN,
                UserRole.DISPATCHER,
            )
        ),
    ],
):
    """Return performance metrics for all drivers."""

    return await get_driver_performance(session)


