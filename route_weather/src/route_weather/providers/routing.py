import heapq
import math

import httpx

from route_weather import config
from route_weather.timing import stage
from route_weather.budget import check_budget, remaining_seconds
from route_weather.providers.http import get_json
from route_weather.geometry import (
    EARTH_RADIUS_M,
    checkpoints_at_intervals,
    cumulative_distances,
    haversine_m,
)
from route_weather.models import GeoPoint, Route, RoutingResult, ResultWarning
from route_weather.errors import ProviderFailure, RequestTimeout


def _request_routes(points: list[GeoPoint]) -> list[Route]:
    coordinates = ";".join(f"{point.lon},{point.lat}" for point in points)
    payload = get_json(
        f"{config.MAPBOX_BASE_URL}/directions/v5/mapbox/driving/{coordinates}",
        params={
            "alternatives": "true",
            "geometries": "geojson",
            "overview": "full",
            "access_token": config.MAPBOX_ACCESS_TOKEN,
        },
    )
    routes = []
    for item in payload.get("routes", []):
        try:
            route = Route(
                geometry=[
                    GeoPoint(lat=lat, lon=lon)
                    for lon, lat in item["geometry"]["coordinates"]
                ],
                distance_m=float(item["distance"]),
                duration_s=float(item["duration"]),
            )
            if _valid_route(route):
                routes.append(route)
        except (KeyError, TypeError, ValueError):
            continue
    return routes


def _valid_route(route: Route) -> bool:
    return (
        len(route.geometry) >= 2
        and math.isfinite(route.distance_m)
        and math.isfinite(route.duration_s)
        and route.distance_m > 0
        and route.duration_s > 0
        and all(_valid_point(point) for point in route.geometry)
        and cumulative_distances(route.geometry)[-1] > 0
    )


def _valid_point(point: GeoPoint) -> bool:
    return (
        math.isfinite(point.lat)
        and math.isfinite(point.lon)
        and -90 <= point.lat <= 90
        and -180 <= point.lon <= 180
    )


def _samples(route: Route) -> list[GeoPoint]:
    cumulative = cumulative_distances(route.geometry)
    interval = cumulative[-1] / (config.ROUTE_SAMPLE_COUNT - 1)
    return [
        point
        for point, _ in checkpoints_at_intervals(route.geometry, cumulative, interval)
    ]


def _segment_distance(point: GeoPoint, start: GeoPoint, end: GeoPoint) -> float:
    check_budget()

    def project(other: GeoPoint) -> tuple[float, float]:
        longitude = (other.lon - point.lon + 180) % 360 - 180
        return (
            math.radians(longitude)
            * EARTH_RADIUS_M
            * math.cos(math.radians(point.lat)),
            math.radians(other.lat - point.lat) * EARTH_RADIUS_M,
        )

    x1, y1 = project(start)
    x2, y2 = project(end)
    dx, dy = x2 - x1, y2 - y1
    squared = dx * dx + dy * dy
    fraction = max(0, min(1, -(x1 * dx + y1 * dy) / squared)) if squared else 0
    return math.hypot(x1 + fraction * dx, y1 + fraction * dy)


def _overlap(first: Route, second: Route) -> float:
    check_budget()
    samples = _samples(first)
    tolerance = min(
        config.ROUTE_PROXIMITY_M, first.distance_m * config.ROUTE_OFFSET_RATIO / 2
    )
    latitude_padding = math.degrees(tolerance / EARTH_RADIUS_M)
    segments = sorted(
        (
            (min(start.lat, end.lat), max(start.lat, end.lat), index, start, end)
            for index, (start, end) in enumerate(
                zip(second.geometry, second.geometry[1:])
            )
        ),
        key=lambda segment: segment[0],
    )
    weighted_samples = sorted(
        (
            (point, 0.5 if index in (0, len(samples) - 1) else 1)
            for index, point in enumerate(samples)
        ),
        key=lambda sample: sample[0].lat,
    )
    active = {}
    expires = []
    next_segment = 0
    shared = 0.0
    for point, weight in weighted_samples:
        check_budget()
        while (
            next_segment < len(segments)
            and segments[next_segment][0] <= point.lat + latitude_padding
        ):
            _, upper, index, start, end = segments[next_segment]
            active[index] = (start, end)
            heapq.heappush(expires, (upper, index))
            next_segment += 1
        while expires and expires[0][0] < point.lat - latitude_padding:
            _, index = heapq.heappop(expires)
            del active[index]
        longitude_scale = EARTH_RADIUS_M * math.cos(math.radians(point.lat))
        for start, end in active.values():
            check_budget()
            x1 = (
                math.radians((start.lon - point.lon + 180) % 360 - 180)
                * longitude_scale
            )
            x2 = math.radians((end.lon - point.lon + 180) % 360 - 180) * longitude_scale
            if min(x1, x2) > tolerance or max(x1, x2) < -tolerance:
                continue
            if _segment_distance(point, start, end) <= tolerance:
                shared += weight
                break
    return shared / sum(weight for _, weight in weighted_samples)


@stage("route_comparison")
def _distinct(candidate: Route, accepted: list[Route]) -> bool:
    return all(
        _overlap(candidate, existing) < config.ROUTE_OVERLAP_THRESHOLD
        or _overlap(existing, candidate) < config.ROUTE_OVERLAP_THRESHOLD
        for existing in accepted
    )


def _offset(point: GeoPoint, bearing: float, distance: float) -> GeoPoint:
    angular = distance / EARTH_RADIUS_M
    latitude = math.radians(point.lat)
    longitude = math.radians(point.lon)
    result_lat = math.asin(
        math.sin(latitude) * math.cos(angular)
        + math.cos(latitude) * math.sin(angular) * math.cos(bearing)
    )
    result_lon = longitude + math.atan2(
        math.sin(bearing) * math.sin(angular) * math.cos(latitude),
        math.cos(angular) - math.sin(latitude) * math.sin(result_lat),
    )
    return GeoPoint(
        math.degrees(result_lat), (math.degrees(result_lon) + 180) % 360 - 180
    )


def _waypoints(route: Route):
    samples = _samples(route)
    middle = len(samples) // 2
    previous, following = samples[middle - 1], samples[middle + 1]
    latitude1, latitude2 = math.radians(previous.lat), math.radians(following.lat)
    longitude = math.radians(following.lon - previous.lon)
    bearing = math.atan2(
        math.sin(longitude) * math.cos(latitude2),
        math.cos(latitude1) * math.sin(latitude2)
        - math.sin(latitude1) * math.cos(latitude2) * math.cos(longitude),
    )
    for index in range(config.ROUTE_PROBE_BUDGET):
        distance = min(
            route.distance_m * config.ROUTE_OFFSET_RATIO * (index // 2 + 1),
            config.ROUTE_MAX_OFFSET_M,
        )
        direction = bearing + (math.pi / 2 if index % 2 == 0 else -math.pi / 2)
        yield _offset(samples[middle], direction, distance)


def _has_backtracking(route: Route) -> bool:
    samples = _samples(route)
    return any(
        haversine_m(samples[index - 1], samples[index + 1])
        < min(
            haversine_m(samples[index - 1], samples[index]),
            haversine_m(samples[index], samples[index + 1]),
        )
        for index in range(1, len(samples) - 1)
    )


def get_routes(
    origin: GeoPoint, destination: GeoPoint, count: int = 3
) -> RoutingResult:
    if not _valid_point(origin) or not _valid_point(destination) or count < 1:
        raise ValueError("Invalid routing coordinates or route count")
    try:
        initial = _request_routes([origin, destination])
    except httpx.TimeoutException:
        raise RequestTimeout(
            "provider_timeout", "Routing provider timed out."
        ) from None
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        raise ProviderFailure("routing_failed", "Routing provider failed.") from None
    result_warnings = []
    accepted = []
    for route in initial:
        if _distinct(route, accepted):
            accepted.append(route)
        if len(accepted) >= count:
            return RoutingResult(accepted[:count], result_warnings)
    if not accepted:
        return RoutingResult([], result_warnings)
    primary = accepted[0]
    with stage("route_probes"):
        try:
            for waypoint in _waypoints(primary):
                if remaining_seconds() < config.PROVIDER_TIMEOUT_SECONDS:
                    result_warnings.append(
                        ResultWarning(
                            "route_probe_budget",
                            "Optional discovery stopped to preserve time for weather.",
                        )
                    )
                    break
                candidates = _request_routes([origin, waypoint, destination])
                for candidate in candidates:
                    if candidate.distance_m > primary.distance_m * (
                        1 + config.ROUTE_MAX_DETOUR
                    ):
                        continue
                    if _has_backtracking(candidate) or not _distinct(
                        candidate, accepted
                    ):
                        continue
                    accepted.append(candidate)
                    if len(accepted) >= count:
                        return RoutingResult(accepted, result_warnings)
        except (
            httpx.HTTPError,
            ProviderFailure,
            RequestTimeout,
            ValueError,
            TypeError,
            KeyError,
        ):
            result_warnings.append(
                ResultWarning(
                    "route_probe_failed",
                    "Additional route search failed; using accepted routes.",
                )
            )
    return RoutingResult(accepted, result_warnings)
