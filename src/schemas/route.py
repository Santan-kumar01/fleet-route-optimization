from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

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

class RouteOptimizationRequest(BaseModel):
    """Schema for requesting an optimized shipment route."""

    origin_latitude: Decimal = Field(ge=-90, le=90, max_digits=9, decimal_places=6)
    origin_longitude: Decimal = Field(ge=-180, le=180, max_digits=9, decimal_places=6)
    destination_latitude: Decimal = Field(ge=-90, le=90, max_digits=9, decimal_places=6)
    destination_longitude: Decimal = Field(ge=-180, le=180, max_digits=9, decimal_places=6)
    vehicle_id: int = Field(gt=0)
    driver_id: int = Field(gt=0)
    shipment_ids: list[int] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_shipment_ids(self):
        if any(shipment_id <= 0 for shipment_id in self.shipment_ids):
            raise ValueError("Shipment IDs must be positive.")
        if len(self.shipment_ids) != len(set(self.shipment_ids)):
            raise ValueError("Duplicate shipment IDs are not allowed.")
        return self


class OptimizedStopResponse(BaseModel):
    """Schema for one optimized route stop."""

    sequence: int = Field(gt=0)
    shipment_id: int = Field(gt=0)
    stop_type: Literal["pickup", "delivery"]
    latitude: Decimal
    longitude: Decimal
    distance_from_previous_km: Decimal


class RouteOptimizationResponse(BaseModel):
    """Schema for returning an optimized route."""

    route: RouteResponse
    stops: list[OptimizedStopResponse]
    total_distance_km: Decimal
    max_load_kg: Decimal

class RouteStopExecutionResponse(BaseModel):
    """Schema for returning route stop execution details."""

    route_id: int
    stop_id: int
    shipment_id: int
    sequence: int
    stop_type: Literal["pickup", "delivery"]
    execution_status: Literal["pending", "completed"]
    completed_at: datetime | None
    shipment_status: str
    route_status: RouteStatus




class GPSLocationCreate(BaseModel):
    """Schema for submitting a GPS location."""

    latitude: Decimal = Field(
        ge=-90,
        le=90,
        max_digits=9,
        decimal_places=6,
    )
    longitude: Decimal = Field(
        ge=-180,
        le=180,
        max_digits=9,
        decimal_places=6,
    )
    speed_kmh: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=7,
        decimal_places=2,
    )
    heading: Decimal | None = Field(
        default=None,
        ge=0,
        lt=360,
        max_digits=6,
        decimal_places=2,
    )
    recorded_at: datetime | None = None


class GPSLocationResponse(BaseModel):
    """Schema for returning GPS tracking records."""

    id: int
    route_id: int
    driver_id: int
    latitude: Decimal
    longitude: Decimal
    speed_kmh: Decimal | None
    heading: Decimal | None
    recorded_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
