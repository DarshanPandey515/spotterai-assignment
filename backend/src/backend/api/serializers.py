import math
from datetime import datetime, timedelta, timezone

from rest_framework import serializers

from backend.api.geometry import simplify

from route_weather import config
from route_weather.budget import check_budget

MILES_TO_METERS = 1609.344


class FiniteFloatField(serializers.FloatField):
    def to_internal_value(self, data):
        if isinstance(data, bool):
            self.fail("invalid")
        value = super().to_internal_value(data)
        if not math.isfinite(value):
            self.fail("invalid")
        return value


class AwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, data):
        try:
            parsed = datetime.fromisoformat(data) if isinstance(data, str) else data
            if not isinstance(parsed, datetime) or parsed.utcoffset() is None:
                raise ValueError
        except ValueError:
            raise serializers.ValidationError(
                "Use an ISO 8601 timestamp with a timezone offset."
            ) from None
        return super().to_internal_value(data)


class TripRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(allow_blank=False)
    destination = serializers.CharField(allow_blank=False)
    departure_at = AwareDateTimeField()
    load_lb = FiniteFloatField(min_value=0, max_value=config.MAX_LOAD_LB)
    interval_miles = serializers.ChoiceField(
        choices=config.SAMPLING_INTERVALS, default=25
    )

    def validate_departure_at(self, value):
        now = datetime.now(timezone.utc)
        horizon = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
            days=config.FORECAST_DAYS, hours=-1
        )
        if value < now - timedelta(seconds=config.DEPARTURE_GRACE_SECONDS):
            raise serializers.ValidationError(
                "Departure may be at most five minutes in the past.",
                code="past_departure",
            )
        if value > horizon:
            raise serializers.ValidationError(
                "Departure is beyond the forecast horizon.",
                code="departure_out_of_range",
            )
        return value


def utc_timestamp(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def risk_code(value):
    return value.name.lower() if value is not None else None


def serialize_warnings(warnings):
    return [{"code": warning.code, "message": warning.message} for warning in warnings]


def serialize_trip(result):
    routes = []
    recommended_id = None
    for index, assessment in enumerate(result.routes, start=1):
        check_budget()
        if assessment.is_recommended:
            recommended_id = index
        checkpoints = [
            {
                "eta": utc_timestamp(checkpoint.eta),
                "location": [checkpoint.point.lon, checkpoint.point.lat],
                "distance_miles": checkpoint.distance_m / MILES_TO_METERS,
                "wind_mph": checkpoint.wind_mph,
                "rain_in_hr": checkpoint.rain_in_hr,
                "snow_in_hr": checkpoint.snow_in_hr,
                "risk": risk_code(checkpoint.risk),
            }
            for checkpoint in assessment.checkpoints
        ]
        coordinates, _ = simplify(
            [[point.lon, point.lat] for point in assessment.route.geometry]
        )
        routes.append(
            {
                "id": index,
                "rank": index,
                "distance_miles": assessment.route.distance_m / MILES_TO_METERS,
                "duration_hours": assessment.total_duration_hours,
                "severe_miles": assessment.severe_miles,
                "high_miles": assessment.high_miles,
                "average_risk": assessment.avg_risk,
                "covered_miles": assessment.covered_miles,
                "uncovered_miles": assessment.uncovered_miles,
                "is_eligible": assessment.is_eligible,
                "is_recommended": assessment.is_recommended,
                "geometry": {
                    "type": "LineString",
                    "coordinates": coordinates,
                },
                "checkpoints": checkpoints,
            }
        )
    return {
        "routes": routes,
        "recommended_route_id": recommended_id,
        "warnings": serialize_warnings(result.warnings),
    }


class CorridorRequestSerializer(serializers.Serializer):
    geometry = serializers.JSONField()
    load_lb = FiniteFloatField(min_value=0, max_value=config.MAX_LOAD_LB)
    offset_km = FiniteFloatField(
        min_value=0,
        max_value=config.CORRIDOR_MAX_OFFSET_KM,
        default=config.CORRIDOR_DEFAULT_OFFSET_KM,
    )
    spacing_km = FiniteFloatField(
        min_value=config.CORRIDOR_MIN_SPACING_KM,
        max_value=config.CORRIDOR_MAX_SPACING_KM,
        default=config.CORRIDOR_DEFAULT_SPACING_KM,
    )


def serialize_corridor(result):
    return {
        "forecast_start_at": utc_timestamp(result.forecast_start_at),
        "forecast_end_at": utc_timestamp(result.forecast_end_at),
        "grid_spacing_km": result.grid_spacing_km,
        "points": [
            {"id": index, "location": [point.lon, point.lat]}
            for index, point in enumerate(result.points)
        ],
        "frames": [
            {
                "hour": frame.hour,
                "timestamp": utc_timestamp(frame.timestamp),
                "risks": [risk_code(risk) for risk in frame.risks],
            }
            for frame in result.frames
        ],
        "warnings": serialize_warnings(result.warnings),
    }
