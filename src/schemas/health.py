from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Standard response schema for API health."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "healthy",
                "app_name": "Fleet Route Optimization API",
                "version": "1.0.0",
                "timestamp": "2027-01-02T15:00:00Z",
            }
        }
    )

    status: str
    app_name: str
    version: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    """Response schema for application readiness."""

    status: str
    database: str
    timestamp: datetime


def build_health_response(
    app_name: str,
    version: str,
) -> HealthResponse:
    return HealthResponse(
        status="healthy",
        app_name=app_name,
        version=version,
        timestamp=datetime.now(timezone.utc),
    )


def build_readiness_response() -> ReadinessResponse:
    return ReadinessResponse(
        status="ready",
        database="connected",
        timestamp=datetime.now(timezone.utc),
    )
