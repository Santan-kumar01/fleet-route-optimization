
from fastapi import APIRouter, Request

from src.schemas.health import (
    HealthResponse,
    build_health_response,
)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API health",
    description="Returns the current health status of the API.",
)
async def health_check(request: Request) -> HealthResponse:
    """Return API health information."""

    settings = request.app.state.settings

    return build_health_response(
        app_name=settings.app_name,
        version=settings.app_version,
    )
