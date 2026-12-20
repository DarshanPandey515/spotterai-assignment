import math
from typing import List, Tuple

from spotterai_assignment.core.models import GeoPoint

EARTH_RADIUS_M = 6371000


def haversine_m(a: GeoPoint, b: GeoPoint) -> float:
    lat1, lon1 = math.radians(a.lat), math.radians(a.lon)
    lat2, lon2 = math.radians(b.lat), math.radians(b.lon)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )

    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, max(0.0, h))))


def cumulative_distances(points: List[GeoPoint]) -> List[float]:
    distances = [0.0]

    for previous, current in zip(points, points[1:]):
        distances.append(distances[-1] + haversine_m(previous, current))

    return distances


def interpolate(a: GeoPoint, b: GeoPoint, fraction: float) -> GeoPoint:

    return GeoPoint(
        lat=a.lat + (b.lat - a.lat) * fraction,
        lon=a.lon + (b.lon - a.lon) * fraction,
    )


def checkpoints_at_intervals(
    points: List[GeoPoint],
    cumulative: List[float],
    interval_m: float,
) -> List[Tuple[GeoPoint, float]]:

    if not math.isfinite(interval_m) or interval_m <= 0:
        raise ValueError("Sampling interval must be finite and positive")
    if not points or len(points) != len(cumulative):
        raise ValueError("Route geometry is empty or inconsistent")
    total = cumulative[-1]

    if total <= 0:
        return [(points[0], 0.0)]

    targets = []
    distance = 0.0

    while distance < total:
        targets.append(distance)
        distance += interval_m

    targets.append(total)

    checkpoints = []
    vertex_index = 1

    for target in targets:
        while vertex_index < len(cumulative) and cumulative[vertex_index] < target:
            vertex_index += 1

        if vertex_index >= len(cumulative):
            checkpoints.append((points[-1], total))
            continue

        previous_index = vertex_index - 1
        segment_start = cumulative[previous_index]
        segment_end = cumulative[vertex_index]

        if segment_end == segment_start:
            checkpoints.append((points[vertex_index], target))
            continue

        fraction = (target - segment_start) / (segment_end - segment_start)
        point = interpolate(points[previous_index], points[vertex_index], fraction)
        checkpoints.append((point, target))

    return checkpoints
