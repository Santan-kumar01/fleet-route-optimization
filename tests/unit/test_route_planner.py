from decimal import Decimal

import pytest

from src.services.route_planner import (
    ShipmentStopInput,
    optimize_shipment_stops,
)


def make_shipment(
    shipment_id,
    pickup_longitude,
    delivery_longitude,
    weight="5.00",
):
    return ShipmentStopInput(
        shipment_id=shipment_id,
        pickup_latitude=Decimal("0"),
        pickup_longitude=Decimal(str(pickup_longitude)),
        delivery_latitude=Decimal("0"),
        delivery_longitude=Decimal(str(delivery_longitude)),
        weight_kg=Decimal(weight),
    )


def test_single_shipment_pickup_precedes_delivery():
    plan = optimize_shipment_stops(
        Decimal("0"),
        Decimal("0"),
        Decimal("0"),
        Decimal("3"),
        [make_shipment(1, 1, 2)],
        Decimal("10"),
    )

    assert len(plan.stops) == 2
    assert plan.stops[0].stop_type == "pickup"
    assert plan.stops[1].stop_type == "delivery"
    assert plan.stops[0].shipment_id == 1
    assert plan.stops[1].shipment_id == 1
    assert plan.total_distance_km > 0
    assert plan.max_load_kg == Decimal("5.00")


def test_nearest_pickup_is_selected_first():
    shipments = [
        make_shipment(1, 1, 2),
        make_shipment(2, 0.5, 1.5),
    ]

    plan = optimize_shipment_stops(
        Decimal("0"),
        Decimal("0"),
        Decimal("0"),
        Decimal("3"),
        shipments,
        Decimal("20"),
    )

    assert plan.stops[0].shipment_id == 2
    assert plan.stops[0].stop_type == "pickup"


def test_vehicle_capacity_is_never_exceeded():
    shipments = [
        make_shipment(1, 0.1, 0.2, "6.00"),
        make_shipment(2, 0.15, 0.3, "6.00"),
    ]

    plan = optimize_shipment_stops(
        Decimal("0"),
        Decimal("0"),
        Decimal("0"),
        Decimal("1"),
        shipments,
        Decimal("10.00"),
    )

    assert plan.max_load_kg <= Decimal("10.00")
    assert plan.max_load_kg == Decimal("6.00")

    assert [
        (stop.shipment_id, stop.stop_type)
        for stop in plan.stops
    ] == [
        (1, "pickup"),
        (1, "delivery"),
        (2, "pickup"),
        (2, "delivery"),
    ]


def test_every_shipment_has_pickup_and_delivery():
    shipments = [
        make_shipment(1, 1, 2),
        make_shipment(2, 3, 4),
    ]

    plan = optimize_shipment_stops(
        Decimal("0"),
        Decimal("0"),
        Decimal("0"),
        Decimal("5"),
        shipments,
        Decimal("20"),
    )

    for shipment in shipments:
        pickup_positions = [
            stop.sequence
            for stop in plan.stops
            if stop.shipment_id == shipment.shipment_id
            and stop.stop_type == "pickup"
        ]

        delivery_positions = [
            stop.sequence
            for stop in plan.stops
            if stop.shipment_id == shipment.shipment_id
            and stop.stop_type == "delivery"
        ]

        assert len(pickup_positions) == 1
        assert len(delivery_positions) == 1
        assert pickup_positions[0] < delivery_positions[0]


def test_empty_shipments_are_rejected():
    with pytest.raises(ValueError, match="At least one shipment"):
        optimize_shipment_stops(
            Decimal("0"),
            Decimal("0"),
            Decimal("0"),
            Decimal("1"),
            [],
            Decimal("10"),
        )


def test_shipment_exceeding_vehicle_capacity_is_rejected():
    with pytest.raises(ValueError, match="exceeds vehicle capacity"):
        optimize_shipment_stops(
            Decimal("0"),
            Decimal("0"),
            Decimal("0"),
            Decimal("1"),
            [make_shipment(1, 0.1, 0.2, "15.00")],
            Decimal("10.00"),
        )


def test_invalid_vehicle_capacity_is_rejected():
    with pytest.raises(ValueError, match="positive finite"):
        optimize_shipment_stops(
            Decimal("0"),
            Decimal("0"),
            Decimal("0"),
            Decimal("1"),
            [make_shipment(1, 0.1, 0.2)],
            Decimal("0"),
        )


def test_duplicate_shipment_ids_are_rejected():
    shipments = [
        make_shipment(1, 0.1, 0.2),
        make_shipment(1, 0.3, 0.4),
    ]

    with pytest.raises(ValueError, match="Duplicate shipment IDs"):
        optimize_shipment_stops(
            Decimal("0"),
            Decimal("0"),
            Decimal("0"),
            Decimal("1"),
            shipments,
            Decimal("20"),
        )
