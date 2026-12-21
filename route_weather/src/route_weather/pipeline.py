import math
from datetime import datetime, timedelta, timezone

from route_weather.geometry import (
    checkpoints_at_intervals,
    cumulative_distances,
)
from route_weather.models import (
    Checkpoint,
    Route,
    TripResult,
    ResultWarning,
)
from route_weather import recommendation, risk
from route_weather.providers import geocoding, routing, weather

MILES_TO_METERS = 1609.344


def _prepare_checkpoints(
    route: Route, departure: datetime, interval_miles: float
) -> list[Checkpoint]:
    cumulative = cumulative_distances(route.geometry)
    if cumulative[-1] <= 0 or route.distance_m <= 0 or route.duration_s <= 0:
        raise ValueError("Route must have positive distance and duration")
    geometry_interval = (
        interval_miles * MILES_TO_METERS * cumulative[-1] / route.distance_m
    )
    targets = checkpoints_at_intervals(route.geometry, cumulative, geometry_interval)
    return [
        Checkpoint(
            point=point,
            distance_m=distance / cumulative[-1] * route.distance_m,
            eta=departure
            + timedelta(seconds=distance / cumulative[-1] * route.duration_s),
            wind_mph=None,
            rain_in_hr=None,
            snow_in_hr=None,
            risk=None,
        )
        for point, distance in targets
    ]


def assess_trip(
    origin_query: str,
    destination_query: str,
    departure: datetime,
    load_lb: float,
    interval_miles: float = 25.0,
) -> TripResult:

    if not math.isfinite(interval_miles) or interval_miles <= 0:
        raise ValueError("Sampling interval must be finite and positive")
    if not math.isfinite(load_lb) or load_lb < 0:
        raise ValueError("Load weight must be finite and nonnegative")
    if not origin_query.strip() or not destination_query.strip():
        raise ValueError("Origin and destination are required")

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
    routing_result = routing.get_routes(origin, destination, count=3)
    routes = routing_result.routes
    result_warnings = list(routing_result.warnings)

    if not routes:
        raise ValueError("No routes returned by routing service")

    groups = [
        _prepare_checkpoints(route, departure, interval_miles) for route in routes
    ]
    checkpoints = [checkpoint for group in groups for checkpoint in group]
    forecast_result = weather.get_forecasts(
        [checkpoint.point for checkpoint in checkpoints],
        max(checkpoint.eta for checkpoint in checkpoints),
    )
    forecasts = forecast_result.forecasts
    result_warnings.extend(forecast_result.warnings)
    if len(routes) < 3:
        result_warnings.append(
            ResultWarning(
                "route_shortfall",
                f"{len(routes)} distinct routes found; no additional suitable route found.",
            )
        )
    for checkpoint in checkpoints:
        observed = weather.weather_at(forecasts[checkpoint.point], checkpoint.eta)
        if observed is not None:
            checkpoint.wind_mph = observed.wind_mph
            checkpoint.rain_in_hr = observed.rain_in_hr
            checkpoint.snow_in_hr = observed.snow_in_hr
            checkpoint.risk = risk.assess_checkpoint(
                observed.wind_mph, observed.rain_in_hr, observed.snow_in_hr, load_lb
            )
    assessments = [
        recommendation.assess_route(route, group)
        for route, group in zip(routes, groups)
    ]
    if any(checkpoint.risk is None for checkpoint in checkpoints):
        result_warnings.append(
            ResultWarning(
                "weather_unavailable",
                "Weather is unavailable at some checkpoint arrival times.",
            )
        )
    return TripResult(recommendation.recommend(assessments), result_warnings)
