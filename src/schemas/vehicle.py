from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from src.models.vehicle import VehicleStatus


class VehicleCreate(BaseModel):
    """Schema for creating a vehicle."""

    registration_number: str = Field(min_length=1, max_length=20)
    make: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    capacity_kg: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    status: VehicleStatus = VehicleStatus.AVAILABLE
    assigned_driver_id: int | None = Field(default=None, gt=0)


class VehicleUpdate(BaseModel):
    """Schema for updating a vehicle."""

    registration_number: str | None = Field(
        default=None, min_length=1, max_length=20
    )
    make: str | None = Field(default=None, min_length=1, max_length=80)
    model: str | None = Field(default=None, min_length=1, max_length=80)
    capacity_kg: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    status: VehicleStatus | None = None
    assigned_driver_id: int | None = Field(default=None, gt=0)


class VehicleResponse(BaseModel):
    """Schema for returning vehicle information."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    registration_number: str
    make: str
    model: str
    capacity_kg: Decimal
    status: VehicleStatus
    assigned_driver_id: int | None
    created_at: datetime
