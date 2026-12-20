import httpx

from spotterai_assignment.config import MAPBOX_ACCESS_TOKEN, MAPBOX_BASE_URL
from spotterai_assignment.core.models import GeoPoint, Route


def get_routes(origin: GeoPoint, destination: GeoPoint, count: int = 3) -> list[Route]:
    coordinates = f"{origin.lon},{origin.lat};{destination.lon},{destination.lat}"
    
    response = httpx.get(
        f"{MAPBOX_BASE_URL}/directions/v5/mapbox/driving/{coordinates}",
        params={
            "alternatives": "true",
            "geometries": "geojson",
            "overview": "full",
            "access_token": MAPBOX_ACCESS_TOKEN,
        },
        timeout=60,
    )
    
    response.raise_for_status()
    
    routes = []
    
    for item in response.json().get("routes", []):
        geometry = [
            GeoPoint(lat=lat, lon=lon)
            for lon, lat in item["geometry"]["coordinates"]
        ]
        routes.append(
            Route(
                geometry=geometry,
                distance_m=item["distance"],
                duration_s=item["duration"],
            )
        )
    
    return routes[:count]