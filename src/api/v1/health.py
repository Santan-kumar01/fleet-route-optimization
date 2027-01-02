from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db_session
from src.schemas.health import (
    HealthResponse,
    ReadinessResponse,
    build_health_response,
    build_readiness_response,
)


router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API liveness",
    description="Checks whether the API application is running.",
)
async def health_check(request: Request) -> HealthResponse:
    """Return API liveness information."""

    settings = request.app.state.settings

    return build_health_response(
        app_name=settings.app_name,
        version=settings.app_version,
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    summary="Check API readiness",
    description="Checks whether the API can communicate with the database.",
)
async def readiness_check(
    session: AsyncSession = Depends(get_db_session),
) -> ReadinessResponse:
    """Check database connectivity before marking the API ready."""

    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database is unavailable.",
        ) from exc

    return build_readiness_response()
