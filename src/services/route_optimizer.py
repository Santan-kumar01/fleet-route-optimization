import math


EARTH_RADIUS_KM = 6371.0088


def calculate_distance_km(
    origin_latitude: float,
    origin_longitude: float,
    destination_latitude: float,
    destination_longitude: float,
) -> float:
    """
    Calculate the great-circle distance between two GPS coordinates.

    Returns:
        Distance in kilometres.
    """
    coordinates = (
        origin_latitude,
        origin_longitude,
        destination_latitude,
        destination_longitude,
    )

    if not all(math.isfinite(value) for value in coordinates):
        raise ValueError("Coordinates must be finite numbers.")

    if not -90 <= origin_latitude <= 90:
        raise ValueError("Origin latitude must be between -90 and 90.")

    if not -180 <= origin_longitude <= 180:
        raise ValueError("Origin longitude must be between -180 and 180.")

    if not -90 <= destination_latitude <= 90:
        raise ValueError("Destination latitude must be between -90 and 90.")

    if not -180 <= destination_longitude <= 180:
        raise ValueError("Destination longitude must be between -180 and 180.")

    origin_lat = math.radians(origin_latitude)
    origin_lon = math.radians(origin_longitude)
    destination_lat = math.radians(destination_latitude)
    destination_lon = math.radians(destination_longitude)

    latitude_difference = destination_lat - origin_lat
    longitude_difference = destination_lon - origin_lon

    haversine_value = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(origin_lat)
        * math.cos(destination_lat)
        * math.sin(longitude_difference / 2) ** 2
    )

    central_angle = 2 * math.asin(
        math.sqrt(min(1.0, max(0.0, haversine_value)))
    )

    return EARTH_RADIUS_KM * central_angle
