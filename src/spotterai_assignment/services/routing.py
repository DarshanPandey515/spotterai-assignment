import httpx

from spotterai_assignment.config import ORS_API_KEY, ORS_BASE_URL
from spotterai_assignment.core.models import GeoPoint, Route


def get_routes(origin: GeoPoint, destination: GeoPoint, count: int = 3) -> list[Route]:
    response = httpx.post(
        f"{ORS_BASE_URL}/openrouteservice/v2/directions/driving-car/geojson",
        headers={"Authorization": ORS_API_KEY},
        json={
            "coordinates": [
                [origin.lon, origin.lat],
                [destination.lon, destination.lat],
            ],
            "alternative_routes": {
                "target_count": count,
                "weight_factor": 1.4,
            },
        },
        timeout=60,
    )
    
    response.raise_for_status()
    features = response.json().get("features", [])
    
    routes = []
    
    for feature in features:
        coordinates = feature["geometry"]["coordinates"]
        geometry = [GeoPoint(lat=lat, lon=lon) for lon, lat in coordinates]
        summary = feature["properties"]["summary"]
        routes.append(
            Route(
                geometry=geometry,
                distance_m=summary["distance"],
                duration_s=summary["duration"],
            )
        )
    
    return routes