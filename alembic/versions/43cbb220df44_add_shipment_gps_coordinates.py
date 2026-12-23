"""add shipment GPS coordinates

Revision ID: 43cbb220df44
Revises: 8309ecf8280e
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "43cbb220df44"
down_revision: Union[str, Sequence[str], None] = "8309ecf8280e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add optional shipment GPS coordinates and validation constraints."""

    op.add_column(
        "shipments",
        sa.Column("pickup_latitude", sa.Numeric(9, 6), nullable=True),
    )
    op.add_column(
        "shipments",
        sa.Column("pickup_longitude", sa.Numeric(9, 6), nullable=True),
    )
    op.add_column(
        "shipments",
        sa.Column("delivery_latitude", sa.Numeric(9, 6), nullable=True),
    )
    op.add_column(
        "shipments",
        sa.Column("delivery_longitude", sa.Numeric(9, 6), nullable=True),
    )

    op.create_check_constraint(
        "ck_shipments_pickup_latitude_range",
        "shipments",
        "pickup_latitude >= -90 AND pickup_latitude <= 90",
    )
    op.create_check_constraint(
        "ck_shipments_pickup_longitude_range",
        "shipments",
        "pickup_longitude >= -180 AND pickup_longitude <= 180",
    )
    op.create_check_constraint(
        "ck_shipments_delivery_latitude_range",
        "shipments",
        "delivery_latitude >= -90 AND delivery_latitude <= 90",
    )
    op.create_check_constraint(
        "ck_shipments_delivery_longitude_range",
        "shipments",
        "delivery_longitude >= -180 AND delivery_longitude <= 180",
    )
    op.create_check_constraint(
        "ck_shipments_pickup_coordinates_pair",
        "shipments",
        "(pickup_latitude IS NULL AND pickup_longitude IS NULL) OR "
        "(pickup_latitude IS NOT NULL AND pickup_longitude IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_shipments_delivery_coordinates_pair",
        "shipments",
        "(delivery_latitude IS NULL AND delivery_longitude IS NULL) OR "
        "(delivery_latitude IS NOT NULL AND delivery_longitude IS NOT NULL)",
    )


def downgrade() -> None:
    """Remove shipment GPS coordinates and their constraints."""

    op.drop_constraint(
        "ck_shipments_delivery_coordinates_pair",
        "shipments",
        type_="check",
    )
    op.drop_constraint(
        "ck_shipments_pickup_coordinates_pair",
        "shipments",
        type_="check",
    )
    op.drop_constraint(
        "ck_shipments_delivery_longitude_range",
        "shipments",
        type_="check",
    )
    op.drop_constraint(
        "ck_shipments_delivery_latitude_range",
        "shipments",
        type_="check",
    )
    op.drop_constraint(
        "ck_shipments_pickup_longitude_range",
        "shipments",
        type_="check",
    )
    op.drop_constraint(
        "ck_shipments_pickup_latitude_range",
        "shipments",
        type_="check",
    )

    op.drop_column("shipments", "delivery_longitude")
    op.drop_column("shipments", "delivery_latitude")
    op.drop_column("shipments", "pickup_longitude")
    op.drop_column("shipments", "pickup_latitude")
