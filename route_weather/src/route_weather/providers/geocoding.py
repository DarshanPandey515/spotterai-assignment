from urllib.parse import quote

import httpx

from route_weather.config import MAPBOX_ACCESS_TOKEN, MAPBOX_BASE_URL
from route_weather.models import GeoPoint
from route_weather.errors import InvalidInput, ProviderFailure, RequestTimeout


def geocode(query: str) -> GeoPoint:
    try:
        response = httpx.get(
            f"{MAPBOX_BASE_URL}/geocoding/v5/mapbox.places/{quote(query)}.json",
            params={
                "access_token": MAPBOX_ACCESS_TOKEN,
                "limit": 1,
            },
            timeout=30,
        )
        response.raise_for_status()
        features = response.json().get("features", [])
    except httpx.TimeoutException:
        raise RequestTimeout(
            "provider_timeout", "Geocoding provider timed out."
        ) from None
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        raise ProviderFailure(
            "geocoding_failed", "Geocoding provider failed."
        ) from None
    if not features:
        raise InvalidInput(
            "location_not_found", "No geocoding result for the supplied location."
        )
    lon, lat = features[0]["center"]
    return GeoPoint(lat=lat, lon=lon)
