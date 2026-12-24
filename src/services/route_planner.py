from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Sequence

from src.services.route_optimizer import calculate_distance_km


@dataclass(frozen=True)
class ShipmentStopInput:
    shipment_id: int
    pickup_latitude: Decimal
    pickup_longitude: Decimal
    delivery_latitude: Decimal
    delivery_longitude: Decimal
    weight_kg: Decimal


@dataclass(frozen=True)
class OptimizedStop:
    sequence: int
    shipment_id: int
    stop_type: Literal["pickup", "delivery"]
    latitude: Decimal
    longitude: Decimal
    distance_from_previous_km: Decimal


@dataclass(frozen=True)
class RoutePlan:
    stops: tuple[OptimizedStop, ...]
    total_distance_km: Decimal
    max_load_kg: Decimal


def optimize_shipment_stops(
    origin_latitude: Decimal,
    origin_longitude: Decimal,
    destination_latitude: Decimal,
    destination_longitude: Decimal,
    shipments: Sequence[ShipmentStopInput],
    vehicle_capacity_kg: Decimal,
) -> RoutePlan:
    """Build a capacity-aware route using nearest-neighbour selection."""

    if not shipments:
        raise ValueError("At least one shipment is required.")

    if not vehicle_capacity_kg.is_finite() or vehicle_capacity_kg <= 0:
        raise ValueError("Vehicle capacity must be a positive finite number.")

    calculate_distance_km(
        float(origin_latitude),
        float(origin_longitude),
        float(origin_latitude),
        float(origin_longitude),
    )

    calculate_distance_km(
        float(destination_latitude),
        float(destination_longitude),
        float(destination_latitude),
        float(destination_longitude),
    )

    shipment_map = {}

    for shipment in shipments:
        if shipment.shipment_id <= 0:
            raise ValueError("Shipment IDs must be positive.")

        if shipment.shipment_id in shipment_map:
            raise ValueError("Duplicate shipment IDs are not allowed.")

        if not shipment.weight_kg.is_finite() or shipment.weight_kg <= 0:
            raise ValueError("Shipment weight must be a positive finite number.")

        if shipment.weight_kg > vehicle_capacity_kg:
            raise ValueError(
                f"Shipment {shipment.shipment_id} exceeds vehicle capacity."
            )

        calculate_distance_km(
            float(shipment.pickup_latitude),
            float(shipment.pickup_longitude),
            float(shipment.pickup_latitude),
            float(shipment.pickup_longitude),
        )

        calculate_distance_km(
            float(shipment.delivery_latitude),
            float(shipment.delivery_longitude),
            float(shipment.delivery_latitude),
            float(shipment.delivery_longitude),
        )

        shipment_map[shipment.shipment_id] = shipment

    pending_pickups = set(shipment_map)
    picked_shipments = set()
    delivered_shipments = set()

    current_latitude = origin_latitude
    current_longitude = origin_longitude

    current_load = Decimal("0")
    maximum_load = Decimal("0")
    total_distance = 0.0

    optimized_stops = []

    while len(delivered_shipments) < len(shipment_map):
        candidates = []

        for shipment_id in pending_pickups:
            shipment = shipment_map[shipment_id]

            if current_load + shipment.weight_kg > vehicle_capacity_kg:
                continue

            distance = calculate_distance_km(
                float(current_latitude),
                float(current_longitude),
                float(shipment.pickup_latitude),
                float(shipment.pickup_longitude),
            )

            candidates.append(
                (
                    distance,
                    shipment_id,
                    "pickup",
                    shipment.pickup_latitude,
                    shipment.pickup_longitude,
                )
            )

        for shipment_id in picked_shipments - delivered_shipments:
            shipment = shipment_map[shipment_id]

            distance = calculate_distance_km(
                float(current_latitude),
                float(current_longitude),
                float(shipment.delivery_latitude),
                float(shipment.delivery_longitude),
            )

            candidates.append(
                (
                    distance,
                    shipment_id,
                    "delivery",
                    shipment.delivery_latitude,
                    shipment.delivery_longitude,
                )
            )

        if not candidates:
            raise ValueError(
                "No feasible next stop is available under vehicle capacity."
            )

        distance, shipment_id, stop_type, latitude, longitude = min(
            candidates,
            key=lambda candidate: (
                candidate[0],
                candidate[1],
                candidate[2],
            ),
        )

        shipment = shipment_map[shipment_id]

        if stop_type == "pickup":
            current_load += shipment.weight_kg
            pending_pickups.remove(shipment_id)
            picked_shipments.add(shipment_id)
        else:
            current_load -= shipment.weight_kg
            delivered_shipments.add(shipment_id)

        maximum_load = max(maximum_load, current_load)
        total_distance += distance

        optimized_stops.append(
            OptimizedStop(
                sequence=len(optimized_stops) + 1,
                shipment_id=shipment_id,
                stop_type=stop_type,
                latitude=latitude,
                longitude=longitude,
                distance_from_previous_km=Decimal(
                    str(round(distance, 2))
                ),
            )
        )

        current_latitude = latitude
        current_longitude = longitude

    final_distance = calculate_distance_km(
        float(current_latitude),
        float(current_longitude),
        float(destination_latitude),
        float(destination_longitude),
    )

    total_distance += final_distance

    return RoutePlan(
        stops=tuple(optimized_stops),
        total_distance_km=Decimal(str(round(total_distance, 2))),
        max_load_kg=maximum_load,
    )
