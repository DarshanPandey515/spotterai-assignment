from datetime import datetime, timedelta, timezone

from spotterai_assignment.core.geometry import (
    checkpoints_at_intervals,
    cumulative_distances,
)
from spotterai_assignment.core.models import (
    Checkpoint,
    RiskLevel,
    Route,
    RouteAssessment,
)
from spotterai_assignment.services import geocoding, recommendation, risk, routing, weather

MILES_TO_METERS = 1609.344


def _build_checkpoints(
    route: Route,
    departure: datetime,
    load_lb: float,
    interval_miles: float,
) -> list[Checkpoint]:
    
    cumulative = cumulative_distances(route.geometry)
    
    targets = checkpoints_at_intervals(
        route.geometry,
        cumulative,
        interval_miles * MILES_TO_METERS,
    )
    
    checkpoints = []
    
    for point, distance_m in targets:
        eta = departure + timedelta(
            seconds=(distance_m / route.distance_m) * route.duration_s
        )
    
        forecast = weather.get_hourly_forecast(point)
        observed = weather.weather_at(forecast, eta)
    
        if observed is None:
            checkpoints.append(
                Checkpoint(
                    point=point,
                    distance_m=distance_m,
                    eta=eta,
                    wind_mph=None,
                    rain_in_hr=None,
                    snow_in_hr=None,
                    risk=RiskLevel.NO_TRAVEL,
                    segment_m=0.0,
                )
            )
            continue
    
        risk_level = risk.assess_checkpoint(
            observed.wind_mph,
            observed.rain_in_hr,
            observed.snow_in_hr,
            load_lb,
        )
    
        checkpoints.append(
            Checkpoint(
                point=point,
                distance_m=distance_m,
                eta=eta,
                wind_mph=observed.wind_mph,
                rain_in_hr=observed.rain_in_hr,
                snow_in_hr=observed.snow_in_hr,
                risk=risk_level,
                segment_m=0.0,
            )
        )
    
    return checkpoints


def run(
    origin_query: str,
    destination_query: str,
    departure: datetime,
    load_lb: float,
    interval_miles: float = 25.0,
) -> list[RouteAssessment]:
    
    if departure.tzinfo is None:
        departure = departure.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    if departure < now:
        raise ValueError(
            f"Departure {departure.isoformat()} is in the past "
            f"(now={now.isoformat()}). Use a future time, e.g. "
            f"{(now + timedelta(hours=1)).isoformat()}"
        )

    origin = geocoding.geocode(origin_query)
    destination = geocoding.geocode(destination_query)
    routes = routing.get_routes(origin, destination, count=3)
    
    if not routes:
        raise ValueError("No routes returned by routing service")
    
    assessments = []
    
    for route in routes:
        checkpoints = _build_checkpoints(route, departure, load_lb, interval_miles)
        assessments.append(recommendation.assess_route(route, checkpoints))
    
    return recommendation.recommend(assessments)