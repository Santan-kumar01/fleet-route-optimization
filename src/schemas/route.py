from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from src.models.route import RouteStatus


class RouteCreate(BaseModel):
    """Schema for creating a route."""

    origin_latitude: Decimal = Field(
        ge=-90,
        le=90,
        max_digits=9,
        decimal_places=6,
    )
    origin_longitude: Decimal = Field(
        ge=-180,
        le=180,
        max_digits=9,
        decimal_places=6,
    )
    destination_latitude: Decimal = Field(
        ge=-90,
        le=90,
        max_digits=9,
        decimal_places=6,
    )
    destination_longitude: Decimal = Field(
        ge=-180,
        le=180,
        max_digits=9,
        decimal_places=6,
    )
    assigned_vehicle_id: int | None = Field(default=None, gt=0)
    assigned_driver_id: int | None = Field(default=None, gt=0)


class RouteUpdate(BaseModel):
    """Schema for updating route details."""

    origin_latitude: Decimal | None = Field(
        default=None,
        ge=-90,
        le=90,
        max_digits=9,
        decimal_places=6,
    )
    origin_longitude: Decimal | None = Field(
        default=None,
        ge=-180,
        le=180,
        max_digits=9,
        decimal_places=6,
    )
    destination_latitude: Decimal | None = Field(
        default=None,
        ge=-90,
        le=90,
        max_digits=9,
        decimal_places=6,
    )
    destination_longitude: Decimal | None = Field(
        default=None,
        ge=-180,
        le=180,
        max_digits=9,
        decimal_places=6,
    )
    assigned_vehicle_id: int | None = Field(default=None, gt=0)
    assigned_driver_id: int | None = Field(default=None, gt=0)


class RouteStatusUpdate(BaseModel):
    """Schema for updating route status."""

    status: RouteStatus


class RouteResponse(BaseModel):
    """Schema for returning route information."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    origin_latitude: Decimal
    origin_longitude: Decimal
    destination_latitude: Decimal
    destination_longitude: Decimal
    distance_km: Decimal
    assigned_vehicle_id: int | None
    assigned_driver_id: int | None
    status: RouteStatus
    created_at: datetime
