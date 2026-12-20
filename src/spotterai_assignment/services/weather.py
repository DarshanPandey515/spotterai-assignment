from datetime import datetime, timezone
from typing import Optional

import httpx

from spotterai_assignment.config import OWM_API_KEY, OWM_BASE_URL
from spotterai_assignment.core.models import GeoPoint, HourlyWeather

MPS_TO_MPH = 2.23694
MM_TO_INCHES = 1 / 25.4
MAX_FORECAST_GAP_SECONDS = 5400

_cache: dict[tuple[float, float], list[HourlyWeather]] = {}


def _fetch_hourly(point: GeoPoint) -> list[HourlyWeather]:
    response = httpx.get(
        f"{OWM_BASE_URL}/data/3.0/onecall",
        params={
            "lat": point.lat,
            "lon": point.lon,
            "appid": OWM_API_KEY,
            "units": "metric",
            "exclude": "current,minutely,daily,alerts",
        },
        timeout=30,
    )
    
    response.raise_for_status()
    hourly = response.json().get("hourly", [])
    
    forecast = []
    
    for entry in hourly:
        wind_mph = entry.get("wind_speed", 0.0) * MPS_TO_MPH
        rain_mm = entry.get("rain", {}).get("1h", 0.0)
        snow_mm = entry.get("snow", {}).get("1h", 0.0)
    
        forecast.append(
            HourlyWeather(
                dt=datetime.fromtimestamp(entry["dt"], tz=timezone.utc),
                wind_mph=wind_mph,
                rain_in_hr=rain_mm * MM_TO_INCHES,
                snow_in_hr=snow_mm * MM_TO_INCHES,
            )
        )
    
    return forecast


def get_hourly_forecast(point: GeoPoint) -> list[HourlyWeather]:
    key = (round(point.lat, 2), round(point.lon, 2))
    if key not in _cache:
        _cache[key] = _fetch_hourly(point)
    return _cache[key]


def weather_at(forecast: list[HourlyWeather], eta: datetime) -> Optional[HourlyWeather]:
    if not forecast:
        return None
    
    if eta.tzinfo is None:
        eta = eta.replace(tzinfo=timezone.utc)
    
    best = min(forecast, key=lambda item: abs((item.dt - eta).total_seconds()))
    
    if abs((best.dt - eta).total_seconds()) > MAX_FORECAST_GAP_SECONDS:
        return None
    
    return best