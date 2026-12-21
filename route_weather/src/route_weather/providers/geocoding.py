from urllib.parse import quote

from route_weather import config
from route_weather.models import GeoPoint
from route_weather.errors import InvalidInput, ProviderFailure
from route_weather.providers.http import get_json


def geocode(query: str) -> GeoPoint:
    payload = get_json(
        f"{config.MAPBOX_BASE_URL}/geocoding/v5/mapbox.places/{quote(query, safe='')}.json",
        {"access_token": config.MAPBOX_ACCESS_TOKEN, "limit": 1},
    )
    try:
        features = payload["features"]
        if not isinstance(features, list):
            raise ValueError
        if not features:
            raise InvalidInput(
                "location_not_found", "No geocoding result for the supplied location."
            )
        lon, lat = features[0]["center"]
        if not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError
        return GeoPoint(lat=lat, lon=lon)
    except InvalidInput:
        raise
    except (KeyError, ValueError, TypeError):
        raise ProviderFailure(
            "geocoding_failed", "Geocoding provider returned an invalid response."
        ) from None
