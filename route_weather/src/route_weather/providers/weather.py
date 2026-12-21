import math
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

import httpx

from route_weather import config
from route_weather.models import GeoPoint, HourlyWeather, ForecastResult, ResultWarning
from route_weather.errors import ProviderFailure, RequestTimeout

MAX_FORECAST_DAYS = 16
HOURLY_FIELDS = ("wind_speed_10m", "rain", "showers", "snowfall")
_cache: OrderedDict[tuple, tuple[float, list[HourlyWeather]]] = OrderedDict()


def _factor(unit: str, wind: bool = False) -> float:
    factors = (
        {"mp/h": 1, "mph": 1, "km/h": 1 / 1.609344, "m/s": 2.236936}
        if wind
        else {
            "inch": 1,
            "mm": 1 / 25.4,
            "cm": 1 / 2.54,
        }
    )
    if unit not in factors:
        raise ValueError("Unsupported weather response unit")
    return factors[unit]


def _parse_forecast(payload: dict) -> list[HourlyWeather]:
    hourly = payload.get("hourly", {})
    units = payload.get("hourly_units", {})
    timestamps = hourly.get("time")
    if not isinstance(timestamps, list) or units.get("time") != "unixtime":
        raise ValueError("Invalid weather timestamps")
    factors = [
        _factor(units.get(field), field == "wind_speed_10m") for field in HOURLY_FIELDS
    ]
    columns = [hourly.get(field) for field in HOURLY_FIELDS]
    if any(
        not isinstance(column, list) or len(column) != len(timestamps)
        for column in columns
    ):
        raise ValueError("Invalid weather response columns")
    forecast = []
    for index, timestamp in enumerate(timestamps):
        values = [column[index] for column in columns]
        if any(value is None for value in values):
            continue
        if any(
            not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0
            for value in values
        ):
            raise ValueError("Invalid weather measurement")
        if not isinstance(timestamp, (int, float)) or not math.isfinite(timestamp):
            raise ValueError("Invalid weather timestamp")
        wind, rain, showers, snow = [
            value * factor for value, factor in zip(values, factors)
        ]
        forecast.append(
            HourlyWeather(
                dt=datetime.fromtimestamp(timestamp, tz=timezone.utc),
                wind_mph=wind,
                rain_in_hr=rain + showers,
                snow_in_hr=snow,
            )
        )
    return sorted(forecast, key=lambda item: item.dt)


def _cache_key(point: GeoPoint, days: int, today) -> tuple:
    return (point, days, today, config.OPEN_METEO_BASE_URL, HOURLY_FIELDS)


def get_forecasts(points: list[GeoPoint], last_eta: datetime) -> ForecastResult:
    now = datetime.now(timezone.utc)
    last_slot = last_eta.astimezone(timezone.utc).replace(
        minute=0, second=0, microsecond=0
    )
    if last_slot < last_eta:
        last_slot += timedelta(hours=1)
    days = max(1, min(MAX_FORECAST_DAYS, (last_slot.date() - now.date()).days + 1))
    results = {}
    failures = []
    missing = []
    for key, (expires, _) in list(_cache.items()):
        if expires <= time.monotonic():
            del _cache[key]
    for point in dict.fromkeys(points):
        key = _cache_key(point, days, now.date())
        if key in _cache:
            _cache.move_to_end(key)
            results[point] = _cache[key][1]
        else:
            missing.append(point)
    with httpx.Client(timeout=30) as client:
        for start in range(0, len(missing), config.WEATHER_BATCH_SIZE):
            batch = missing[start : start + config.WEATHER_BATCH_SIZE]
            params = {
                "latitude": ",".join(str(point.lat) for point in batch),
                "longitude": ",".join(str(point.lon) for point in batch),
                "hourly": ",".join(HOURLY_FIELDS),
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "GMT",
                "timeformat": "unixtime",
                "forecast_days": days,
            }
            if config.OPEN_METEO_API_KEY:
                params["apikey"] = config.OPEN_METEO_API_KEY
            try:
                response = client.get(
                    f"{config.OPEN_METEO_BASE_URL}/v1/forecast", params=params
                )
                response.raise_for_status()
                payloads = response.json()
                if isinstance(payloads, dict):
                    payloads = [payloads]
                if not isinstance(payloads, list) or len(payloads) != len(batch):
                    raise ValueError("Weather batch response length mismatch")
                parsed = [_parse_forecast(payload) for payload in payloads]
            except (
                httpx.HTTPError,
                ValueError,
                TypeError,
                AttributeError,
                OverflowError,
            ) as error:
                failures.append(error)
                for point in batch:
                    results[point] = []
                continue
            for point, forecast in zip(batch, parsed):
                results[point] = forecast
                if forecast:
                    key = _cache_key(point, days, now.date())
                    _cache[key] = (
                        time.monotonic() + config.WEATHER_CACHE_TTL,
                        forecast,
                    )
                    _cache.move_to_end(key)
                    while len(_cache) > config.WEATHER_CACHE_SIZE:
                        _cache.popitem(last=False)
    if failures and not any(results.values()):
        if all(isinstance(error, httpx.TimeoutException) for error in failures):
            raise RequestTimeout("weather_timeout", "Weather provider timed out.")
        raise ProviderFailure("weather_failed", "Weather provider failed.")
    result_warnings = []
    if failures:
        result_warnings.append(
            ResultWarning(
                "partial_weather_failure",
                "Some weather requests failed; coverage is incomplete.",
            )
        )
    return ForecastResult(results, result_warnings)


def weather_at(forecast: list[HourlyWeather], eta: datetime) -> HourlyWeather | None:
    if eta.tzinfo is None:
        eta = eta.replace(tzinfo=timezone.utc)
    slot = eta.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    if slot < eta:
        slot += timedelta(hours=1)
    return next((item for item in forecast if item.dt == slot), None)
