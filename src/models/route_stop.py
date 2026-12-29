from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base


class RouteStop(Base):
    __tablename__ = "route_stops"

    __table_args__ = (
        UniqueConstraint(
            "route_id",
            "sequence",
            name="uq_route_stops_route_sequence",
        ),
        UniqueConstraint(
            "route_id",
            "shipment_id",
            "stop_type",
            name="uq_route_stops_route_shipment_type",
        ),
        CheckConstraint(
            "sequence > 0",
            name="ck_route_stops_positive_sequence",
        ),
        CheckConstraint(
            "stop_type IN ('pickup', 'delivery')",
            name="ck_route_stops_valid_type",
        ),
        CheckConstraint(
            "execution_status IN ('pending', 'completed')",
            name="ck_route_stops_valid_execution_status",
        ),
        CheckConstraint(
            "latitude >= -90 AND latitude <= 90",
            name="ck_route_stops_latitude_range",
        ),
        CheckConstraint(
            "longitude >= -180 AND longitude <= 180",
            name="ck_route_stops_longitude_range",
        ),
        CheckConstraint(
            "distance_from_previous_km >= 0",
            name="ck_route_stops_non_negative_distance",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    shipment_id: Mapped[int] = mapped_column(
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    sequence: Mapped[int] = mapped_column(nullable=False)

    stop_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    execution_status: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    latitude: Mapped[Decimal] = mapped_column(
        Numeric(9, 6),
        nullable=False,
    )

    longitude: Mapped[Decimal] = mapped_column(
        Numeric(9, 6),
        nullable=False,
    )

    distance_from_previous_km: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    route: Mapped["Route"] = relationship(
        back_populates="stops",
    )

    shipment: Mapped["Shipment"] = relationship(
        back_populates="route_stops",
    )


