from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from route_weather.models import GeoPoint
from route_weather.providers import weather
from route_weather.errors import ProviderFailure, RequestTimeout


def payload(snow_unit="inch", wind=30):
    return {
        "hourly_units": {
            "time": "unixtime",
            "wind_speed_10m": "mp/h",
            "rain": "inch",
            "showers": "inch",
            "snowfall": snow_unit,
        },
        "hourly": {
            "time": [1893492000],
            "wind_speed_10m": [wind],
            "rain": [0.1],
            "showers": [0.2],
            "snowfall": [2.54],
        },
    }


@pytest.fixture(autouse=True)
def empty_cache():
    weather.clear_cache()
    yield
    weather.clear_cache()


def test_live_observed_units_and_rain_showers():
    item = weather._parse_forecast(payload())[0]
    assert item.rain_in_hr == pytest.approx(0.3)
    assert item.snow_in_hr == 2.54
    assert item.wind_mph == 30


def test_centimeter_snow_conversion():
    assert weather._parse_forecast(payload("cm"))[0].snow_in_hr == pytest.approx(1)


def test_null_is_unavailable():
    assert weather._parse_forecast(payload(wind=None)) == []


def test_unknown_unit_rejected():
    with pytest.raises(ValueError):
        weather._parse_forecast(payload("feet"))


def test_ceiling_slot_boundaries():
    forecast = weather._parse_forecast(payload())
    instant = forecast[0].dt
    assert weather.weather_at(forecast, instant) is forecast[0]
    assert weather.weather_at(forecast, instant - timedelta(minutes=30)) is forecast[0]
    assert weather.weather_at(forecast, instant - timedelta(hours=1)) is None
    assert weather.weather_at(forecast, instant + timedelta(seconds=1)) is None


@patch.object(weather, "get_many_json")
def test_batches_cache_and_expiry(fetch):
    fetch.return_value = [payload(), payload()]
    points = [GeoPoint(1, 2), GeoPoint(3, 4), GeoPoint(1, 2)]
    with patch.object(weather.config, "WEATHER_BATCH_SIZE", 1):
        with patch.object(weather.time, "monotonic", return_value=0):
            result = weather.get_forecasts(points, datetime.now(timezone.utc))
            assert len(result.forecasts) == 2
            assert len(fetch.call_args.args[1]) == 2
            weather.get_forecasts(points, datetime.now(timezone.utc))
            assert fetch.call_count == 1
        with patch.object(weather.time, "monotonic", return_value=10000):
            weather.get_forecasts(points, datetime.now(timezone.utc))
            assert fetch.call_count == 2


@patch.object(weather, "get_many_json")
def test_total_failure_is_not_cached(fetch):
    fetch.return_value = [ProviderFailure("failed", "offline")]
    with pytest.raises(ProviderFailure):
        weather.get_forecasts([GeoPoint(1, 2)], datetime.now(timezone.utc))
    assert not weather._cache


@patch.object(weather, "get_many_json")
def test_total_timeout(fetch):
    fetch.return_value = [RequestTimeout("timeout", "timeout")]
    with pytest.raises(RequestTimeout):
        weather.get_forecasts([GeoPoint(1, 2)], datetime.now(timezone.utc))


@patch.object(weather, "get_many_json")
def test_partial_batch_rejected(fetch):
    fetch.return_value = [[payload()]]
    with pytest.raises(ProviderFailure):
        weather.get_forecasts(
            [GeoPoint(1, 2), GeoPoint(3, 4)], datetime.now(timezone.utc)
        )
    assert not weather._cache


@patch.object(weather, "get_many_json")
def test_partial_failure_preserves_good_batch(fetch):
    fetch.return_value = [payload(), ProviderFailure("failed", "offline")]
    with patch.object(weather.config, "WEATHER_BATCH_SIZE", 1):
        result = weather.get_forecasts(
            [GeoPoint(1, 2), GeoPoint(3, 4)], datetime.now(timezone.utc)
        )
    assert result.forecasts[GeoPoint(1, 2)]
    assert not result.forecasts[GeoPoint(3, 4)]
    assert result.warnings[0].code == "partial_weather_failure"


@patch.object(weather, "get_many_json")
def test_valid_empty_forecast_is_not_provider_failure(fetch):
    fetch.return_value = [payload(wind=None)]
    result = weather.get_forecasts([GeoPoint(1, 2)], datetime.now(timezone.utc))
    assert not result.forecasts[GeoPoint(1, 2)]
    assert not result.warnings


@patch.object(weather, "get_many_json")
def test_midnight_ceiling_requests_next_day(fetch):
    fetch.return_value = [payload()]
    now = datetime(2030, 1, 1, 12, tzinfo=timezone.utc)
    with patch.object(weather, "datetime") as clock:
        clock.now.return_value = now
        clock.fromtimestamp.side_effect = datetime.fromtimestamp
        weather.get_forecasts([GeoPoint(1, 2)], now.replace(hour=23, minute=30))
    assert fetch.call_args.args[1][0]["forecast_days"] == 2


@patch.object(weather, "get_many_json")
def test_horizon_and_lru_limits(fetch):
    fetch.return_value = [[payload(), payload()]]
    with patch.object(weather.config, "WEATHER_CACHE_SIZE", 1):
        result = weather.get_forecasts(
            [GeoPoint(1, 2), GeoPoint(3, 4)],
            datetime.now(timezone.utc) + timedelta(days=30),
        )
    assert len(result.forecasts) == 2
    assert len(weather._cache) == 1
    assert fetch.call_args.args[1][0]["forecast_days"] == 16


def test_missing_middle_hour_not_bridged():
    item = weather._parse_forecast(payload())[0]
    later = weather.HourlyWeather(item.dt + timedelta(hours=2), 0, 0, 0)
    assert weather.weather_at([item, later], item.dt + timedelta(minutes=30)) is None


def test_malformed_columns():
    data = payload()
    data["hourly"]["rain"] = []
    with pytest.raises(ValueError):
        weather._parse_forecast(data)


def test_concurrent_cache_lookup_eviction_and_clear():
    from concurrent.futures import ThreadPoolExecutor

    def fetch(url, parameters):
        return [
            [payload() for _ in params["latitude"].split(",")] for params in parameters
        ]

    def lookup(index):
        point = GeoPoint(index / 100, 2)
        for attempt in range(10):
            if attempt % 3 == 0:
                weather.clear_cache()
            assert weather.get_forecasts([point], datetime.now(timezone.utc)).forecasts[
                point
            ]

    with (
        patch.object(weather, "get_many_json", fetch),
        patch.object(weather.config, "WEATHER_CACHE_SIZE", 2),
    ):
        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(lookup, range(8)))
        assert len(weather._cache) <= 2
