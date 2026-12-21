import math
import time
from collections import OrderedDict
from concurrent.futures import Future
from datetime import datetime, timedelta, timezone

from threading import RLock

from route_weather import config
from route_weather.budget import check_budget, remaining_seconds
from route_weather.providers.http import get_many_json
from route_weather.models import GeoPoint, HourlyWeather, ForecastResult, ResultWarning
from route_weather.errors import ProviderFailure, RequestTimeout
from route_weather.timing import event

MAX_FORECAST_DAYS = config.FORECAST_DAYS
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


_cache_lock = RLock()
_inflight: dict[tuple, Future] = {}


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def get_forecasts(points: list[GeoPoint], last_eta: datetime) -> ForecastResult:
    now = datetime.now(timezone.utc)
    last_slot = last_eta.astimezone(timezone.utc).replace(
        minute=0, second=0, microsecond=0
    )
    if last_slot < last_eta:
        last_slot += timedelta(hours=1)
    days = max(1, min(MAX_FORECAST_DAYS, (last_slot.date() - now.date()).days + 1))
    results = {}
    owned = {}
    waiting = {}
    with _cache_lock:
        for key, (expires, _) in list(_cache.items()):
            if expires <= time.monotonic():
                del _cache[key]
        for point in dict.fromkeys(points):
            key = _cache_key(point, days, now.date())
            if key in _cache:
                _cache.move_to_end(key)
                results[point] = list(_cache[key][1])
            elif key in _inflight:
                waiting[point] = _inflight[key]
            else:
                owned[point] = _inflight[key] = Future()
    event("weather_cache", hits=len(results), misses=len(owned), shared=len(waiting))
    try:
        fetched = _fetch_missing(list(owned), days)
    except BaseException as error:
        with _cache_lock:
            for point, future in owned.items():
                future.set_exception(error)
                del _inflight[_cache_key(point, days, now.date())]
        raise
    with _cache_lock:
        for point, future in owned.items():
            forecast, failure = fetched[point]
            key = _cache_key(point, days, now.date())
            if forecast:
                _cache[key] = (
                    time.monotonic() + config.WEATHER_CACHE_TTL,
                    list(forecast),
                )
                _cache.move_to_end(key)
                while len(_cache) > config.WEATHER_CACHE_SIZE:
                    _cache.popitem(last=False)
            future.set_result((forecast, failure))
            del _inflight[key]
    failures = []
    for point, future in (owned | waiting).items():
        try:
            forecast, failure = future.result(timeout=remaining_seconds())
        except TimeoutError:
            raise RequestTimeout(
                "weather_timeout",
                "Waiting for shared weather exceeded the request budget.",
            ) from None
        results[point] = list(forecast)
        if failure is not None:
            failures.append(failure)
    if failures and not any(results.values()):
        if all(isinstance(error, RequestTimeout) for error in failures):
            raise RequestTimeout("weather_timeout", "Weather provider timed out.")
        raise ProviderFailure("weather_failed", "Weather provider failed.")
    warnings = []
    if failures:
        warnings.append(
            ResultWarning(
                "partial_weather_failure",
                "Some weather requests failed; coverage is incomplete.",
            )
        )
    return ForecastResult(results, warnings)


def _fetch_missing(missing, days):
    results = {}
    batches = [
        missing[start : start + config.WEATHER_BATCH_SIZE]
        for start in range(0, len(missing), config.WEATHER_BATCH_SIZE)
    ]
    parameters = []
    for batch in batches:
        check_budget()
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
        parameters.append(params)
    event("weather_batches", locations=len(missing), batches=len(parameters))
    responses = (
        get_many_json(f"{config.OPEN_METEO_BASE_URL}/v1/forecast", parameters)
        if parameters
        else []
    )
    for batch, payloads in zip(batches, responses):
        check_budget()
        if isinstance(payloads, dict):
            payloads = [payloads]
        if (
            isinstance(payloads, Exception)
            or not isinstance(payloads, list)
            or len(payloads) != len(batch)
        ):
            error = (
                payloads
                if isinstance(payloads, Exception)
                else ProviderFailure(
                    "weather_failed", "Invalid weather batch response."
                )
            )
            results.update({point: ([], error) for point in batch})
            continue
        for point, payload in zip(batch, payloads):
            try:
                results[point] = (_parse_forecast(payload), None)
            except (ValueError, TypeError, AttributeError, OverflowError):
                results[point] = (
                    [],
                    ProviderFailure("weather_failed", "Invalid weather response."),
                )
    return results


def weather_at(forecast: list[HourlyWeather], eta: datetime) -> HourlyWeather | None:
    if eta.tzinfo is None:
        eta = eta.replace(tzinfo=timezone.utc)
    slot = eta.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    if slot < eta:
        slot += timedelta(hours=1)
    return next((item for item in forecast if item.dt == slot), None)
