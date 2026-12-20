from urllib.parse import quote

import httpx

from spotterai_assignment.config import MAPBOX_ACCESS_TOKEN, MAPBOX_BASE_URL
from spotterai_assignment.core.models import GeoPoint


def geocode(query: str) -> GeoPoint:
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
    if not features:
        raise ValueError(f"No geocoding result for: {query}")
    lon, lat = features[0]["center"]
    return GeoPoint(lat=lat, lon=lon)
