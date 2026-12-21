import math
from unittest.mock import patch

import pytest

from route_weather.geometry import EARTH_RADIUS_M
from route_weather.models import GeoPoint, Route
from route_weather.providers import routing


def reference_overlap(first, second):
    samples = routing._samples(first)
    tolerance = min(
        routing.config.ROUTE_PROXIMITY_M,
        first.distance_m * routing.config.ROUTE_OFFSET_RATIO / 2,
    )
    weights = [
        0.5 if index in (0, len(samples) - 1) else 1 for index in range(len(samples))
    ]
    return sum(
        weight
        for point, weight in zip(samples, weights)
        if min(
            routing._segment_distance(point, start, end)
            for start, end in zip(second.geometry, second.geometry[1:])
        )
        <= tolerance
    ) / sum(weights)


@pytest.mark.parametrize(
    "coordinates",
    [
        [(0, 0), (0, 1), (0.2, 2)],
        [(0, 179), (0, -179), (1, -178)],
        [(89.9, -100), (89.9, 20), (89.8, 100)],
        [(40, -90), (40, -90), (41, -89), (40, -88)],
        [(2, 0), (-2, 0), (2, 1), (-2, 1)],
    ],
)
@pytest.mark.parametrize("offset", [0, 0.005, 0.03])
def test_overlap_matches_exhaustive_distance(coordinates, offset):
    first = Route([GeoPoint(lat, lon) for lat, lon in coordinates], 100000, 3600)
    second = Route(
        [GeoPoint(lat - offset, lon) for lat, lon in coordinates], 100000, 3600
    )
    assert routing._overlap(first, second) == reference_overlap(first, second)
    assert routing._overlap(second, first) == reference_overlap(second, first)


@pytest.mark.parametrize("scale", [0.999999, 1, 1.000001])
def test_overlap_proximity_boundary(scale):
    offset = math.degrees(routing.config.ROUTE_PROXIMITY_M / EARTH_RADIUS_M) * scale
    first = Route([GeoPoint(0, 0), GeoPoint(0, 1)], 1000000, 3600)
    second = Route([GeoPoint(offset, 0), GeoPoint(offset, 1)], 1000000, 3600)
    assert routing._overlap(first, second) == reference_overlap(first, second)


def test_dense_routes_skip_irrelevant_distance_checks():
    points = [GeoPoint(index / 10000, index / 10000) for index in range(10001)]
    route = Route(points, 150000, 3600)
    with patch.object(
        routing, "_segment_distance", wraps=routing._segment_distance
    ) as distance:
        assert routing._overlap(route, route) == 1
    exhaustive_checks = routing.config.ROUTE_SAMPLE_COUNT * (len(points) - 1)
    assert distance.call_count < exhaustive_checks / 100


def test_distinct_skips_reverse_overlap_when_already_distinct():
    route = Route([GeoPoint(0, 0), GeoPoint(0, 1)], 100000, 3600)
    with patch.object(routing, "_overlap", return_value=0.2) as overlap:
        assert routing._distinct(route, [route])
    assert overlap.call_count == 1
