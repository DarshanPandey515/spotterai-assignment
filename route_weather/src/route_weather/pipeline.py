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
from route_weather import recommendation, risk, config
from route_weather.budget import within_budget, check_budget
from route_weather.errors import InvalidInput, ProviderFailure
from route_weather.providers import geocoding, routing, weather
from route_weather.timing import stage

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


@stage("trip")
@within_budget
def assess_trip(
    origin_query: str,
    destination_query: str,
    departure: datetime,
    load_lb: float,
    interval_miles: float = 25.0,
) -> TripResult:

    if not math.isfinite(interval_miles) or interval_miles <= 0:
        raise InvalidInput(
            "invalid_interval", "Sampling interval must be finite and positive."
        )
    if not math.isfinite(load_lb) or not 0 <= load_lb <= config.MAX_LOAD_LB:
        raise InvalidInput(
            "invalid_load",
            "Load weight must be between 0 and 150000 lb.",
            {"load_lb": ["Out of range."]},
        )
    if not origin_query.strip() or not destination_query.strip():
        raise InvalidInput("invalid_location", "Origin and destination are required.")

    if departure.tzinfo is None or departure.utcoffset() is None:
        raise InvalidInput(
            "invalid_departure",
            "Departure requires a timezone offset.",
            {"departure_at": ["Timezone is required."]},
        )
    now = datetime.now(timezone.utc)
    horizon = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
        days=config.FORECAST_DAYS
    )
    last_slot = horizon - timedelta(hours=1)
    if departure < now - timedelta(seconds=config.DEPARTURE_GRACE_SECONDS):
        raise InvalidInput(
            "past_departure",
            "Departure is more than five minutes in the past.",
            {"departure_at": ["Choose a recent or future departure."]},
        )
    if departure > last_slot:
        raise InvalidInput(
            "departure_out_of_range",
            "Departure is beyond the forecast horizon.",
            {"departure_at": ["Choose a departure within the forecast horizon."]},
        )

    with stage("geocode"):
        origin = geocoding.geocode(origin_query)
        destination = geocoding.geocode(destination_query)
    with stage("routing"):
        routing_result = routing.get_routes(origin, destination, count=3)
    routes = routing_result.routes
    result_warnings = list(routing_result.warnings)

    if not routes:
        raise InvalidInput("no_routes", "No route was found for these locations.")

    groups = [
        _prepare_checkpoints(route, departure, interval_miles) for route in routes
    ]
    checkpoints = [checkpoint for group in groups for checkpoint in group]
    with stage("weather_fetch"):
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
    with stage("risk_ranking"):
        for checkpoint in checkpoints:
            check_budget()
            observed = weather.weather_at(forecasts[checkpoint.point], checkpoint.eta)
            if observed is not None:
                checkpoint.wind_mph = observed.wind_mph
                checkpoint.rain_in_hr = observed.rain_in_hr
                checkpoint.snow_in_hr = observed.snow_in_hr
                checkpoint.risk = risk.assess_checkpoint(
                    observed.wind_mph, observed.rain_in_hr, observed.snow_in_hr, load_lb
                )
        if any(
            warning.code == "partial_weather_failure" for warning in result_warnings
        ) and not any(checkpoint.risk is not None for checkpoint in checkpoints):
            raise ProviderFailure(
                "weather_failed",
                "Weather requests failed and no usable checkpoint weather remains.",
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
