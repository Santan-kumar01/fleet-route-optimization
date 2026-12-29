from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SQLAlchemyEnum,
    ForeignKey,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base


class ShipmentStatus(str, Enum):
    PENDING = "pending"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"


class Shipment(Base):
    __tablename__ = "shipments"

    __table_args__ = (
        CheckConstraint(
            "weight_kg > 0",
            name="ck_shipments_positive_weight",
        ),
        CheckConstraint(
            "pickup_latitude >= -90 AND pickup_latitude <= 90",
            name="ck_shipments_pickup_latitude_range",
        ),
        CheckConstraint(
            "pickup_longitude >= -180 AND pickup_longitude <= 180",
            name="ck_shipments_pickup_longitude_range",
        ),
        CheckConstraint(
            "delivery_latitude >= -90 AND delivery_latitude <= 90",
            name="ck_shipments_delivery_latitude_range",
        ),
        CheckConstraint(
            "delivery_longitude >= -180 AND delivery_longitude <= 180",
            name="ck_shipments_delivery_longitude_range",
        ),
        CheckConstraint(
            "(pickup_latitude IS NULL AND pickup_longitude IS NULL) OR "
            "(pickup_latitude IS NOT NULL AND pickup_longitude IS NOT NULL)",
            name="ck_shipments_pickup_coordinates_pair",
        ),
        CheckConstraint(
            "(delivery_latitude IS NULL AND delivery_longitude IS NULL) OR "
            "(delivery_latitude IS NOT NULL AND delivery_longitude IS NOT NULL)",
            name="ck_shipments_delivery_coordinates_pair",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    pickup_location: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    delivery_location: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    pickup_latitude: Mapped[Decimal | None] = mapped_column(
        Numeric(9, 6),
        nullable=True,
    )

    pickup_longitude: Mapped[Decimal | None] = mapped_column(
        Numeric(9, 6),
        nullable=True,
    )

    delivery_latitude: Mapped[Decimal | None] = mapped_column(
        Numeric(9, 6),
        nullable=True,
    )

    delivery_longitude: Mapped[Decimal | None] = mapped_column(
        Numeric(9, 6),
        nullable=True,
    )

    weight_kg: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    assigned_vehicle_id: Mapped[int | None] = mapped_column(
        ForeignKey("vehicles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    assigned_driver_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    route: Mapped["Route | None"] = relationship(
        back_populates="shipments",
    )

    route_stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="shipment",
        passive_deletes=True,
    )

    status: Mapped[ShipmentStatus] = mapped_column(
        SQLAlchemyEnum(
            ShipmentStatus,
            name="shipment_status",
            native_enum=False,
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ],
            validate_strings=True,
        ),
        nullable=False,
        default=ShipmentStatus.PENDING,
        server_default=ShipmentStatus.PENDING.value,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )








