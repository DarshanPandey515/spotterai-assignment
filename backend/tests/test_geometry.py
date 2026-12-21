import json
import math
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from django.test import Client

from backend.api.geometry import douglas_peucker, simplify
from route_weather import assess_trip
from route_weather.geometry import EARTH_RADIUS_M
from route_weather.models import GeoPoint, Route, RoutingResult, ForecastResult


def chicago_coordinates():
    path = Path(__file__).parent / "fixtures" / "chicago_denver.json"
    return json.loads(path.read_text())["coordinates"]


def bearing(a, b):
    lon1, lat1 = map(math.radians, a)
    lon2, lat2 = map(math.radians, b)
    delta = lon2 - lon1
    return math.atan2(
        math.sin(delta) * math.cos(lat2),
        math.cos(lat1) * math.sin(lat2)
        - math.sin(lat1) * math.cos(lat2) * math.cos(delta),
    )


def arc(a, b):
    lon1, lat1 = map(math.radians, a)
    lon2, lat2 = map(math.radians, b)
    value = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * math.asin(math.sqrt(min(1, value)))


def perpendicular_distance(point, start, end):
    distance = arc(start, point)
    angle = bearing(start, point) - bearing(start, end)
    along = math.atan2(math.sin(distance) * math.cos(angle), math.cos(distance))
    if along < 0 or along > arc(start, end):
        return min(arc(point, start), arc(point, end)) * EARTH_RADIUS_M
    return abs(math.asin(math.sin(distance) * math.sin(angle))) * EARTH_RADIUS_M


def test_chicago_denver_perpendicular_deviation():
    original = chicago_coordinates()
    coordinates, tolerance = simplify(original)
    assert tolerance == 50
    assert len(coordinates) <= 3000
    assert coordinates[0] == original[0]
    assert coordinates[-1] == original[-1]
    segment = 0
    deviations = []
    for point in original:
        if point == coordinates[segment + 1] and segment < len(coordinates) - 2:
            segment += 1
        deviations.append(
            perpendicular_distance(
                point, coordinates[segment], coordinates[segment + 1]
            )
        )
    assert max(deviations) <= 50 + 1e-6


@pytest.mark.parametrize("count", [0, 1, 2, 3])
def test_short_geometry_unchanged(count):
    original = [[index, index] for index in range(count)]
    assert simplify(original) == (original, 50)


@pytest.mark.parametrize("amplitude,expected", [(0.001, 200), (0.02, 800)])
def test_dense_geometry_escalation_and_ceiling(amplitude, expected):
    coordinates = [
        [index * 0.02, amplitude if index % 2 else -amplitude] for index in range(3002)
    ]
    with patch(
        "backend.api.geometry.douglas_peucker", wraps=douglas_peucker
    ) as reduction:
        simplified, tolerance = simplify(coordinates)
    assert tolerance == expected
    assert 50 < tolerance <= 800
    assert [call.args[1] for call in reduction.call_args_list] == [
        50 * 2**index for index in range(len(reduction.call_args_list))
    ]
    assert len(reduction.call_args_list) <= 5
    if expected == 800:
        assert len(simplified) > 3000


def test_api_preserves_engine_distance_and_checkpoints():
    from test_trips import request_data

    coordinates = chicago_coordinates()
    points = [GeoPoint(lat, lon) for lon, lat in coordinates]
    payload = request_data()
    with (
        patch(
            "route_weather.pipeline.geocoding.geocode",
            side_effect=[points[0], points[-1]] * 2,
        ),
        patch(
            "route_weather.pipeline.routing.get_routes",
            return_value=RoutingResult([Route(points, 1614333, 53712)], []),
        ),
        patch(
            "route_weather.pipeline.weather.get_forecasts",
            side_effect=lambda points, last: ForecastResult(
                {point: [] for point in points}, []
            ),
        ),
    ):
        expected = assess_trip(
            payload["origin"],
            payload["destination"],
            datetime.fromisoformat(payload["departure_at"]),
            payload["load_lb"],
            payload["interval_miles"],
        )
        response = Client().post(
            "/api/trips/",
            payload,
            content_type="application/json",
            HTTP_HOST="localhost",
        )
    assert response.status_code == 200
    route = response.json()["routes"][0]
    assessment = expected.routes[0]
    assert route["distance_miles"] == assessment.route.distance_m / 1609.344
    assert len(route["geometry"]["coordinates"]) < len(points)
    assert len(route["checkpoints"]) == len(assessment.checkpoints)
    for actual, checkpoint in zip(route["checkpoints"], assessment.checkpoints):
        assert actual["location"] == [checkpoint.point.lon, checkpoint.point.lat]
        assert datetime.fromisoformat(actual["eta"]) == checkpoint.eta
        assert actual["distance_miles"] == checkpoint.distance_m / 1609.344
        assert actual["risk"] is None
    assert "effective_tolerance_m" not in response.content.decode()
    assert [
        [point.lon, point.lat] for point in assessment.route.geometry
    ] == coordinates
