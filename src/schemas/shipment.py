from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from src.models.shipment import ShipmentStatus


class ShipmentCreate(BaseModel):
    """Schema for creating a shipment."""

    pickup_location: str = Field(min_length=1, max_length=255)
    delivery_location: str = Field(min_length=1, max_length=255)
    weight_kg: Decimal = Field(
        gt=0,
        max_digits=10,
        decimal_places=2,
    )
    assigned_vehicle_id: int | None = Field(default=None, gt=0)
    assigned_driver_id: int | None = Field(default=None, gt=0)


class ShipmentUpdate(BaseModel):
    """Schema for updating shipment details."""

    pickup_location: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    delivery_location: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    weight_kg: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
    )
    assigned_vehicle_id: int | None = Field(default=None, gt=0)
    assigned_driver_id: int | None = Field(default=None, gt=0)


class ShipmentStatusUpdate(BaseModel):
    """Schema for updating shipment status."""

    status: ShipmentStatus


class ShipmentResponse(BaseModel):
    """Schema for returning shipment information."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    pickup_location: str
    delivery_location: str
    weight_kg: Decimal
    assigned_vehicle_id: int | None
    assigned_driver_id: int | None
    status: ShipmentStatus
    created_at: datetime
