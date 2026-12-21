import math

from route_weather.budget import check_budget
from route_weather.geometry import EARTH_RADIUS_M

DP_TOLERANCE_M = 50
DP_TOLERANCE_MAX_M = 800
DP_TARGET_POINTS = 3000


def unit_vector(coordinate):
    longitude, latitude = map(math.radians, coordinate)
    cosine = math.cos(latitude)
    return (
        cosine * math.cos(longitude),
        cosine * math.sin(longitude),
        math.sin(latitude),
    )


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def angular_distance(a, b):
    return math.atan2(math.sqrt(dot(cross(a, b), cross(a, b))), dot(a, b))


def segment_distance(point, start, end):
    normal = cross(start, end)
    length = math.sqrt(dot(normal, normal))
    if length < 1e-12:
        return EARTH_RADIUS_M * min(
            angular_distance(point, start), angular_distance(point, end)
        )
    normal = tuple(value / length for value in normal)
    if dot(point, cross(normal, start)) < 0 or dot(point, cross(end, normal)) < 0:
        return EARTH_RADIUS_M * min(
            angular_distance(point, start), angular_distance(point, end)
        )
    return EARTH_RADIUS_M * math.asin(min(1.0, abs(dot(point, normal))))


def douglas_peucker(vectors, tolerance):
    retained = {0, len(vectors) - 1}
    pending = [(0, len(vectors) - 1)]
    while pending:
        check_budget()
        start, end = pending.pop()
        normal = cross(vectors[start], vectors[end])
        length = math.sqrt(dot(normal, normal))
        tangent_start = cross(normal, vectors[start])
        tangent_end = cross(vectors[end], normal)
        farthest = None
        maximum = tolerance
        for index in range(start + 1, end):
            if index % 256 == 0:
                check_budget()
            point = vectors[index]
            if (
                length > 1e-12
                and dot(point, tangent_start) >= 0
                and dot(point, tangent_end) >= 0
            ):
                distance = EARTH_RADIUS_M * math.asin(
                    min(1.0, abs(dot(point, normal)) / length)
                )
            else:
                distance = segment_distance(point, vectors[start], vectors[end])
            if distance > maximum:
                farthest, maximum = index, distance
        if farthest is not None:
            retained.add(farthest)
            pending.extend(((start, farthest), (farthest, end)))
    return sorted(retained)


def simplify(coords):
    tolerance = DP_TOLERANCE_M
    if len(coords) <= 3:
        return coords, tolerance
    vectors = [unit_vector(coordinate) for coordinate in coords]
    while True:
        indices = douglas_peucker(vectors, tolerance)
        if len(indices) <= DP_TARGET_POINTS or tolerance == DP_TOLERANCE_MAX_M:
            return [coords[index] for index in indices], tolerance
        tolerance = min(tolerance * 2, DP_TOLERANCE_MAX_M)
