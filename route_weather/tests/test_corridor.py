from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from route_weather import build_corridor_forecast
from route_weather.corridor import validate_geometry, sample_corridor
from route_weather.geometry import haversine_m
from route_weather.models import ForecastResult, HourlyWeather, RiskLevel
from route_weather.errors import InvalidInput


def geometry():
    return {"type": "LineString", "coordinates": [[0, 0], [2, 0]]}


@pytest.mark.parametrize(
    "value",
    [
        {},
        {"type": "Point", "coordinates": [0, 0]},
        {"type": "LineString", "coordinates": [[0, 0], [0, 0]]},
        {"type": "LineString", "coordinates": [[181, 0], [0, 0]]},
        {"type": "LineString", "coordinates": [[True, 0], [0, 1]]},
    ],
)
def test_invalid_geometry(value):
    with pytest.raises(InvalidInput):
        validate_geometry(value)


def test_coordinate_cap():
    with pytest.raises(InvalidInput):
        validate_geometry({"type": "LineString", "coordinates": [[0, 0]] * 10001})


def test_three_lanes_and_deduplication():
    points = sample_corridor(validate_geometry(geometry()), 50, 25)
    assert len(points) <= 18
    assert any(point.lat > 0 for point in points)
    assert any(point.lat < 0 for point in points)
    assert all(
        haversine_m(point, other) >= 25000
        for index, point in enumerate(points)
        for other in points[index + 1 :]
    )


def test_zero_offset_centerline_only():
    points = sample_corridor(validate_geometry(geometry()), 50, 0)
    assert all(abs(point.lat) < 1e-8 for point in points)


def test_generated_cap_before_weather():
    with patch("route_weather.corridor.weather.get_forecasts") as fetch:
        with pytest.raises(InvalidInput, match="300"):
            build_corridor_forecast(
                {"type": "LineString", "coordinates": [[0, 0], [100, 0]]},
                1000,
                spacing_km=25,
            )
        fetch.assert_not_called()


def test_dateline_sampling_stays_near_dateline():
    points = sample_corridor(
        validate_geometry({"type": "LineString", "coordinates": [[179, 0], [-179, 0]]}),
        50,
        0,
    )
    assert all(abs(point.lon) > 178 for point in points)


@patch("route_weather.corridor.weather.get_forecasts")
def test_49_frames_aligned_to_points_and_missing_is_null(fetch):
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    fetch.side_effect = lambda points, end: ForecastResult(
        {point: [HourlyWeather(start, 40, 0, 0)] for point in points}, []
    )
    with patch("route_weather.corridor.datetime") as clock:
        clock.now.return_value = start
        result = build_corridor_forecast(geometry(), 45000)
    assert len(result.frames) == 49
    assert result.frames[-1].timestamp == start + timedelta(hours=48)
    assert all(len(frame.risks) == len(result.points) for frame in result.frames)
    assert all(risk is RiskLevel.SEVERE for risk in result.frames[0].risks)
    assert all(risk is None for risk in result.frames[1].risks)
    assert fetch.call_count == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"spacing_km": 24},
        {"spacing_km": 101},
        {"offset_km": -1},
        {"offset_km": 51},
        {"load_lb": 150001},
    ],
)
def test_bounds(kwargs):
    values = {"load_lb": 1000, **kwargs}
    with pytest.raises(InvalidInput):
        build_corridor_forecast(geometry(), **values)


@patch("route_weather.corridor.weather.get_forecasts")
def test_failed_weather_without_usable_slots_is_provider_failure(fetch):
    from route_weather.errors import ProviderFailure
    from route_weather.models import ResultWarning

    fetch.side_effect = lambda points, end: ForecastResult(
        {point: [] for point in points},
        [ResultWarning("partial_weather_failure", "failed")],
    )
    with pytest.raises(ProviderFailure):
        build_corridor_forecast(geometry(), 1000)
