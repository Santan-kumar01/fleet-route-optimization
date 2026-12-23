from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.schemas.shipment import ShipmentCreate, ShipmentUpdate


def test_shipment_create_accepts_valid_coordinates():
    shipment = ShipmentCreate(
        pickup_location="Kolkata",
        delivery_location="Delhi",
        weight_kg=Decimal("100.00"),
        pickup_latitude=Decimal("22.5726"),
        pickup_longitude=Decimal("88.3639"),
        delivery_latitude=Decimal("28.6139"),
        delivery_longitude=Decimal("77.2090"),
    )

    assert shipment.pickup_latitude == Decimal("22.5726")
    assert shipment.delivery_latitude == Decimal("28.6139")


def test_shipment_create_allows_missing_coordinates():
    shipment = ShipmentCreate(
        pickup_location="Kolkata",
        delivery_location="Delhi",
        weight_kg=Decimal("100.00"),
    )

    assert shipment.pickup_latitude is None
    assert shipment.delivery_latitude is None


def test_shipment_create_rejects_incomplete_pickup_coordinates():
    with pytest.raises(ValidationError):
        ShipmentCreate(
            pickup_location="Kolkata",
            delivery_location="Delhi",
            weight_kg=Decimal("100.00"),
            pickup_latitude=Decimal("22.5726"),
        )


def test_shipment_create_rejects_invalid_latitude():
    with pytest.raises(ValidationError):
        ShipmentCreate(
            pickup_location="Kolkata",
            delivery_location="Delhi",
            weight_kg=Decimal("100.00"),
            pickup_latitude=Decimal("95"),
            pickup_longitude=Decimal("88"),
        )


def test_shipment_create_rejects_invalid_longitude():
    with pytest.raises(ValidationError):
        ShipmentCreate(
            pickup_location="Kolkata",
            delivery_location="Delhi",
            weight_kg=Decimal("100.00"),
            pickup_latitude=Decimal("22"),
            pickup_longitude=Decimal("190"),
        )


def test_shipment_update_accepts_complete_coordinate_pair():
    update = ShipmentUpdate(
        pickup_latitude=Decimal("22.6000"),
        pickup_longitude=Decimal("88.4000"),
    )

    assert update.pickup_latitude == Decimal("22.6000")
    assert update.pickup_longitude == Decimal("88.4000")


def test_shipment_update_rejects_incomplete_coordinate_pair():
    with pytest.raises(ValidationError):
        ShipmentUpdate(pickup_latitude=Decimal("22.6000"))


def test_shipment_update_allows_clearing_coordinate_pair():
    update = ShipmentUpdate(
        pickup_latitude=None,
        pickup_longitude=None,
    )

    assert update.pickup_latitude is None
    assert update.pickup_longitude is None


def test_shipment_update_allows_unmodified_coordinates():
    update = ShipmentUpdate(weight_kg=Decimal("150.00"))

    assert update.weight_kg == Decimal("150.00")
    assert "pickup_latitude" not in update.model_fields_set
