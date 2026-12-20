import math
import os

from dotenv import load_dotenv

load_dotenv()


def positive_setting(name: str, default: float) -> float:
    value = float(os.getenv(name, str(default)))
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return value


def integer_setting(name: str, default: int) -> int:
    value = positive_setting(name, default)
    if not value.is_integer():
        raise ValueError(f"{name} must be an integer")
    return int(value)


MAPBOX_ACCESS_TOKEN = os.getenv("MAPBOX_ACCESS_TOKEN", "")
MAPBOX_BASE_URL = os.getenv("MAPBOX_BASE_URL", "https://api.mapbox.com")
OPEN_METEO_API_KEY = os.getenv("OPEN_METEO_API_KEY", "")
OPEN_METEO_BASE_URL = os.getenv(
    "OPEN_METEO_BASE_URL",
    "https://customer-api.open-meteo.com"
    if OPEN_METEO_API_KEY
    else "https://api.open-meteo.com",
)
WEATHER_BATCH_SIZE = integer_setting("WEATHER_BATCH_SIZE", 40)
WEATHER_CACHE_TTL = positive_setting("WEATHER_CACHE_TTL", 1800)
WEATHER_CACHE_SIZE = integer_setting("WEATHER_CACHE_SIZE", 500)
ROUTE_PROBE_BUDGET = integer_setting("ROUTE_PROBE_BUDGET", 4)
ROUTE_MAX_DETOUR = positive_setting("ROUTE_MAX_DETOUR", 0.20)
ROUTE_OVERLAP_THRESHOLD = positive_setting("ROUTE_OVERLAP_THRESHOLD", 0.80)
ROUTE_PROXIMITY_M = positive_setting("ROUTE_PROXIMITY_M", 1000)
ROUTE_SAMPLE_COUNT = integer_setting("ROUTE_SAMPLE_COUNT", 100)
ROUTE_OFFSET_RATIO = positive_setting("ROUTE_OFFSET_RATIO", 0.02)
ROUTE_MAX_OFFSET_M = positive_setting("ROUTE_MAX_OFFSET_M", 50000)

if ROUTE_OVERLAP_THRESHOLD > 1 or ROUTE_SAMPLE_COUNT < 2:
    raise ValueError("Route overlap must be at most 1 and sample count at least 2")
