import gzip
import json
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.test import Client

from route_weather.models import ForecastResult, HourlyWeather


def corridor_request():
    return {
        "geometry": {"type": "LineString", "coordinates": [[0, 0], [2, 0]]},
        "load_lb": 1000,
    }


@patch("route_weather.corridor.weather.get_forecasts")
def test_frames_are_complete_and_compressible(fetch):
    def forecasts(points, end):
        start = end - timedelta(hours=48)
        values = [
            HourlyWeather(start + timedelta(hours=hour), 0, 0, 0) for hour in range(49)
        ]
        return ForecastResult({point: values for point in points}, [])

    fetch.side_effect = forecasts
    response = Client().post(
        "/api/corridor/",
        corridor_request(),
        content_type="application/json",
        HTTP_HOST="localhost",
        HTTP_ACCEPT_ENCODING="gzip",
    )
    assert response.status_code == 200
    assert response["Content-Encoding"] == "gzip"
    data = json.loads(gzip.decompress(response.content))
    assert len(data["frames"]) == 49
    assert [frame["hour"] for frame in data["frames"]] == list(range(49))
    assert all(len(frame["risks"]) == len(data["points"]) for frame in data["frames"])
    assert all(frame["timestamp"].endswith("Z") for frame in data["frames"])


@pytest.mark.parametrize(
    "field,value",
    [
        ("spacing_km", 24),
        ("spacing_km", 101),
        ("offset_km", -1),
        ("offset_km", 51),
        ("load_lb", 150001),
        ("geometry", {"type": "Point", "coordinates": [0, 0]}),
    ],
)
@patch("route_weather.corridor.weather.get_forecasts")
def test_invalid_corridor_is_400(fetch, field, value):
    data = corridor_request()
    data[field] = value
    response = Client().post(
        "/api/corridor/", data, content_type="application/json", HTTP_HOST="localhost"
    )
    assert response.status_code == 400
    assert field in response.json()["error"]["fields"]
    fetch.assert_not_called()


@patch("route_weather.corridor.weather.get_forecasts")
def test_point_cap_is_400_without_weather_call(fetch):
    data = corridor_request()
    data["geometry"]["coordinates"] = [[0, 0], [100, 0]]
    data["spacing_km"] = 25
    response = Client().post(
        "/api/corridor/", data, content_type="application/json", HTTP_HOST="localhost"
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "corridor_too_large"
    fetch.assert_not_called()


@patch("route_weather.corridor.weather.get_forecasts")
def test_no_forecast_returns_null_frames(fetch):
    fetch.side_effect = lambda points, end: ForecastResult(
        {point: [] for point in points}, []
    )
    response = Client().post(
        "/api/corridor/",
        corridor_request(),
        content_type="application/json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200
    assert all(
        risk is None for frame in response.json()["frames"] for risk in frame["risks"]
    )
    assert response.json()["warnings"]
