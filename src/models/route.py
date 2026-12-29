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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base


class RouteStatus(str, Enum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Route(Base):
    __tablename__ = "routes"

    __table_args__ = (
        CheckConstraint(
            "origin_latitude >= -90 AND origin_latitude <= 90",
            name="ck_routes_origin_latitude_range",
        ),
        CheckConstraint(
            "origin_longitude >= -180 AND origin_longitude <= 180",
            name="ck_routes_origin_longitude_range",
        ),
        CheckConstraint(
            "destination_latitude >= -90 AND destination_latitude <= 90",
            name="ck_routes_destination_latitude_range",
        ),
        CheckConstraint(
            "destination_longitude >= -180 AND destination_longitude <= 180",
            name="ck_routes_destination_longitude_range",
        ),
        CheckConstraint(
            "distance_km >= 0",
            name="ck_routes_non_negative_distance",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    origin_latitude: Mapped[Decimal] = mapped_column(
        Numeric(9, 6),
        nullable=False,
    )

    origin_longitude: Mapped[Decimal] = mapped_column(
        Numeric(9, 6),
        nullable=False,
    )

    destination_latitude: Mapped[Decimal] = mapped_column(
        Numeric(9, 6),
        nullable=False,
    )

    destination_longitude: Mapped[Decimal] = mapped_column(
        Numeric(9, 6),
        nullable=False,
    )

    distance_km: Mapped[Decimal] = mapped_column(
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

    shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="route",
        passive_deletes=True,
    )

    stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    gps_locations: Mapped[list["GPSLocation"]] = relationship(
        back_populates="route",
        passive_deletes=True,
    )

    status: Mapped[RouteStatus] = mapped_column(
        SQLAlchemyEnum(
            RouteStatus,
            name="route_status",
            native_enum=False,
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ],
            validate_strings=True,
        ),
        nullable=False,
        default=RouteStatus.PLANNED,
        server_default=RouteStatus.PLANNED.value,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


