from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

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

    pickup_latitude: Decimal | None = Field(
        default=None, ge=-90, le=90, max_digits=9, decimal_places=6
    )
    pickup_longitude: Decimal | None = Field(
        default=None, ge=-180, le=180, max_digits=9, decimal_places=6
    )
    delivery_latitude: Decimal | None = Field(
        default=None, ge=-90, le=90, max_digits=9, decimal_places=6
    )
    delivery_longitude: Decimal | None = Field(
        default=None, ge=-180, le=180, max_digits=9, decimal_places=6
    )

    assigned_vehicle_id: int | None = Field(default=None, gt=0)
    assigned_driver_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_coordinate_pairs(self):
        pairs = (
            (self.pickup_latitude, self.pickup_longitude),
            (self.delivery_latitude, self.delivery_longitude),
        )

        for latitude, longitude in pairs:
            if (latitude is None) != (longitude is None):
                raise ValueError(
                    "Latitude and longitude must be provided together."
                )

        return self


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

    pickup_latitude: Decimal | None = Field(
        default=None, ge=-90, le=90, max_digits=9, decimal_places=6
    )
    pickup_longitude: Decimal | None = Field(
        default=None, ge=-180, le=180, max_digits=9, decimal_places=6
    )
    delivery_latitude: Decimal | None = Field(
        default=None, ge=-90, le=90, max_digits=9, decimal_places=6
    )
    delivery_longitude: Decimal | None = Field(
        default=None, ge=-180, le=180, max_digits=9, decimal_places=6
    )

    assigned_vehicle_id: int | None = Field(default=None, gt=0)
    assigned_driver_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_coordinate_pairs(self):
        fields = self.model_fields_set

        pairs = (
            ("pickup_latitude", "pickup_longitude"),
            ("delivery_latitude", "delivery_longitude"),
        )

        for latitude_field, longitude_field in pairs:
            latitude_set = latitude_field in fields
            longitude_set = longitude_field in fields

            if latitude_set != longitude_set:
                raise ValueError(
                    f"{latitude_field} and {longitude_field} "
                    "must be updated together."
                )

            if latitude_set:
                latitude = getattr(self, latitude_field)
                longitude = getattr(self, longitude_field)

                if (latitude is None) != (longitude is None):
                    raise ValueError(
                        "Latitude and longitude must both be null "
                        "or both contain values."
                    )

        return self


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
    pickup_latitude: Decimal | None
    pickup_longitude: Decimal | None
    delivery_latitude: Decimal | None
    delivery_longitude: Decimal | None
    assigned_vehicle_id: int | None
    assigned_driver_id: int | None
    status: ShipmentStatus
    created_at: datetime
