import pytest

from src.services.route_optimizer import calculate_distance_km


def test_same_location_returns_zero():
    distance = calculate_distance_km(
        22.5726, 88.3639,
        22.5726, 88.3639,
    )

    assert distance == pytest.approx(0.0)


def test_kolkata_to_delhi_distance():
    distance = calculate_distance_km(
        22.5726, 88.3639,
        28.6139, 77.2090,
    )

    assert distance == pytest.approx(1303.84, abs=0.02)


def test_distance_is_symmetric():
    forward = calculate_distance_km(
        22.5726, 88.3639,
        28.6139, 77.2090,
    )

    backward = calculate_distance_km(
        28.6139, 77.2090,
        22.5726, 88.3639,
    )

    assert forward == pytest.approx(backward)


@pytest.mark.parametrize(
    "coordinates",
    [
        (91, 0, 20, 30),
        (-91, 0, 20, 30),
        (20, 181, 20, 30),
        (20, -181, 20, 30),
        (20, 30, 91, 0),
        (20, 30, 20, 181),
    ],
)
def test_invalid_coordinates_raise_value_error(coordinates):
    with pytest.raises(ValueError):
        calculate_distance_km(*coordinates)


@pytest.mark.parametrize(
    "coordinates",
    [
        (float("nan"), 0, 20, 30),
        (20, float("inf"), 20, 30),
        (20, 30, float("-inf"), 30),
    ],
)
def test_non_finite_coordinates_raise_value_error(coordinates):
    with pytest.raises(ValueError):
        calculate_distance_km(*coordinates)


def test_antipodal_points_distance():
    distance = calculate_distance_km(0, 0, 0, 180)

    assert distance == pytest.approx(20015.11, abs=0.02)
