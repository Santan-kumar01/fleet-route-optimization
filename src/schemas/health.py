
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Standard response schema for the API health endpoint."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "healthy",
                "app_name": "Fleet Route Optimization API",
                "version": "1.0.0",
                "timestamp": "2026-12-16T15:00:00Z",
            }
        }
    )

    status: str
    app_name: str
    version: str
    timestamp: datetime


def build_health_response(
    app_name: str,
    version: str,
) -> HealthResponse:
    """Build a health response with a UTC timestamp."""

    return HealthResponse(
        status="healthy",
        app_name=app_name,
        version=version,
        timestamp=datetime.now(timezone.utc),
    )
