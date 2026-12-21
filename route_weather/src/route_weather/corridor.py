import math
from datetime import datetime, timedelta, timezone

from route_weather import config
from route_weather.budget import check_budget, within_budget
from route_weather.errors import InvalidInput, ProviderFailure
from route_weather.geometry import EARTH_RADIUS_M, cumulative_distances, haversine_m
from route_weather.models import GeoPoint, CorridorFrame, CorridorResult, ResultWarning
from route_weather.providers import weather
from route_weather.risk import assess_checkpoint


def validate_geometry(geometry: dict) -> list[GeoPoint]:
    if not isinstance(geometry, dict) or geometry.get("type") != "LineString":
        raise InvalidInput(
            "invalid_geometry",
            "Geometry must be a GeoJSON LineString.",
            {"geometry": ["Expected LineString."]},
        )
    coordinates = geometry.get("coordinates")
    if (
        not isinstance(coordinates, list)
        or not 2 <= len(coordinates) <= config.CORRIDOR_MAX_COORDINATES
    ):
        raise InvalidInput(
            "invalid_geometry",
            "Geometry requires 2 to 10000 coordinates.",
            {"geometry": ["Invalid coordinate count."]},
        )
    points = []
    for coordinate in coordinates:
        check_budget()
        if (
            not isinstance(coordinate, (list, tuple))
            or len(coordinate) != 2
            or any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                for value in coordinate
            )
        ):
            raise InvalidInput(
                "invalid_geometry",
                "Coordinates must be finite longitude/latitude pairs.",
                {"geometry": ["Invalid coordinate."]},
            )
        lon, lat = coordinate
        if not -180 <= lon <= 180 or not -90 <= lat <= 90:
            raise InvalidInput(
                "invalid_geometry",
                "Coordinates are outside geographic bounds.",
                {"geometry": ["Coordinate out of range."]},
            )
        point = GeoPoint(lat, lon)
        if not points or haversine_m(points[-1], point) > 0:
            points.append(point)
    if len(points) < 2:
        raise InvalidInput(
            "invalid_geometry",
            "Geometry must have positive length.",
            {"geometry": ["All coordinates are identical."]},
        )
    return points


def _bearing(start: GeoPoint, end: GeoPoint) -> float:
    lat1, lat2 = math.radians(start.lat), math.radians(end.lat)
    longitude = math.radians(end.lon - start.lon)
    return math.atan2(
        math.sin(longitude) * math.cos(lat2),
        math.cos(lat1) * math.sin(lat2)
        - math.sin(lat1) * math.cos(lat2) * math.cos(longitude),
    )


def _destination(point: GeoPoint, bearing: float, distance_m: float) -> GeoPoint:
    angular = distance_m / EARTH_RADIUS_M
    latitude, longitude = math.radians(point.lat), math.radians(point.lon)
    latitude_out = math.asin(
        max(
            -1,
            min(
                1,
                math.sin(latitude) * math.cos(angular)
                + math.cos(latitude) * math.sin(angular) * math.cos(bearing),
            ),
        )
    )
    longitude_out = longitude + math.atan2(
        math.sin(bearing) * math.sin(angular) * math.cos(latitude),
        math.cos(angular) - math.sin(latitude) * math.sin(latitude_out),
    )
    return GeoPoint(
        math.degrees(latitude_out), (math.degrees(longitude_out) + 180) % 360 - 180
    )


def sample_corridor(
    points: list[GeoPoint], spacing_km: float, offset_km: float
) -> list[GeoPoint]:
    cumulative = cumulative_distances(points)
    total = cumulative[-1]
    spacing_m = spacing_km * 1000
    count = math.ceil(total / spacing_m)
    accepted = []
    segment = 1
    for index in range(count + 1):
        check_budget()
        target = min(index * spacing_m, total)
        while segment < len(points) - 1 and cumulative[segment] < target:
            segment += 1
        start, end = points[segment - 1], points[segment]
        center = (
            end
            if target == cumulative[segment]
            else _destination(
                start, _bearing(start, end), target - cumulative[segment - 1]
            )
        )
        bearing = _bearing(start, end) if center == end else _bearing(center, end)
        candidates = [center]
        if offset_km:
            candidates.extend(
                [
                    _destination(center, bearing - math.pi / 2, offset_km * 1000),
                    _destination(center, bearing + math.pi / 2, offset_km * 1000),
                ]
            )
        for candidate in candidates:
            if any(
                haversine_m(candidate, existing) < spacing_m / 2
                for existing in accepted
            ):
                continue
            accepted.append(candidate)
            if len(accepted) > config.CORRIDOR_MAX_POINTS:
                raise InvalidInput(
                    "corridor_too_large",
                    "The corridor exceeds 300 sample points. Increase spacing or reduce the route length.",
                    {"geometry": ["Generated-point cap exceeded."]},
                )
    return accepted


@within_budget
def build_corridor_forecast(
    geometry: dict,
    load_lb: float,
    offset_km: float = config.CORRIDOR_DEFAULT_OFFSET_KM,
    spacing_km: float = config.CORRIDOR_DEFAULT_SPACING_KM,
) -> CorridorResult:
    for name, value, minimum, maximum in (
        ("load_lb", load_lb, 0, config.MAX_LOAD_LB),
        ("offset_km", offset_km, 0, config.CORRIDOR_MAX_OFFSET_KM),
        (
            "spacing_km",
            spacing_km,
            config.CORRIDOR_MIN_SPACING_KM,
            config.CORRIDOR_MAX_SPACING_KM,
        ),
    ):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or not minimum <= value <= maximum
        ):
            raise InvalidInput(
                "invalid_input",
                f"{name} is outside its supported range.",
                {name: [f"Choose a value between {minimum} and {maximum}."]},
            )
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=config.CORRIDOR_HOURS)
    points = sample_corridor(validate_geometry(geometry), spacing_km, offset_km)
    forecast_result = weather.get_forecasts(points, end)
    frames = []
    unavailable = False
    for hour in range(config.CORRIDOR_HOURS + 1):
        check_budget()
        timestamp = start + timedelta(hours=hour)
        risks = []
        for point in points:
            observed = weather.weather_at(forecast_result.forecasts[point], timestamp)
            if observed is None:
                risks.append(None)
                unavailable = True
            else:
                risks.append(
                    assess_checkpoint(
                        observed.wind_mph,
                        observed.rain_in_hr,
                        observed.snow_in_hr,
                        load_lb,
                    )
                )
        frames.append(CorridorFrame(hour, timestamp, risks))
    if any(
        warning.code == "partial_weather_failure"
        for warning in forecast_result.warnings
    ) and not any(risk is not None for frame in frames for risk in frame.risks):
        raise ProviderFailure(
            "weather_failed",
            "Weather requests failed and no usable corridor weather remains.",
        )
    warnings = list(forecast_result.warnings)
    if unavailable:
        warnings.append(
            ResultWarning(
                "weather_unavailable", "Some corridor forecast slots are unavailable."
            )
        )
    return CorridorResult(start, end, spacing_km, points, frames, warnings)
