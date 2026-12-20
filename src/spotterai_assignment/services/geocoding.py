import httpx

from spotterai_assignment.config import ORS_API_KEY, ORS_BASE_URL
from spotterai_assignment.core.models import GeoPoint


def geocode(query: str) -> GeoPoint:
    response = httpx.get(
        f"{ORS_BASE_URL}/pelias/v1/search",
        params={
            "api_key": ORS_API_KEY,
            "text": query,
            "size": 1,
        },
        timeout=30,
    )
    
    response.raise_for_status()
    features = response.json().get("features", [])
    
    if not features:
        raise ValueError(f"No geocoding result for: {query}")
    
    lon, lat = features[0]["geometry"]["coordinates"]
    
    return GeoPoint(lat=lat, lon=lon)