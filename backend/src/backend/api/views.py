from rest_framework.decorators import api_view
from rest_framework.response import Response

from route_weather import assess_trip, build_corridor_forecast, config
from route_weather.budget import request_scope
from route_weather.models import RiskLevel
from backend.api.serializers import (
    TripRequestSerializer,
    serialize_trip,
    CorridorRequestSerializer,
    serialize_corridor,
)


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


@api_view(["POST"])
def trips(request):
    with request_scope():
        serializer = TripRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        result = assess_trip(
            data["origin"],
            data["destination"],
            data["departure_at"],
            data["load_lb"],
            data["interval_miles"],
        )
        return Response(serialize_trip(result))


@api_view(["GET"])
def capabilities(request):
    return Response(
        {
            "sampling_intervals_miles": list(config.SAMPLING_INTERVALS),
            "risk_legend": [
                {"code": risk.name.lower(), "label": risk.value} for risk in RiskLevel
            ],
            "units": {
                "distance": "miles",
                "duration": "hours",
                "load": "lb",
                "wind": "mph",
                "rain": "in/hr",
                "snow": "in/hr",
                "corridor": "km",
                "time": "UTC",
            },
            "trip_forecast_days": config.FORECAST_DAYS,
            "corridor_hours": config.CORRIDOR_HOURS,
            "limits": {
                "max_load_lb": config.MAX_LOAD_LB,
                "departure_grace_seconds": config.DEPARTURE_GRACE_SECONDS,
                "spacing_km": {
                    "min": config.CORRIDOR_MIN_SPACING_KM,
                    "max": config.CORRIDOR_MAX_SPACING_KM,
                    "default": config.CORRIDOR_DEFAULT_SPACING_KM,
                },
                "offset_km": {
                    "min": 0,
                    "max": config.CORRIDOR_MAX_OFFSET_KM,
                    "default": config.CORRIDOR_DEFAULT_OFFSET_KM,
                },
                "max_coordinates": config.CORRIDOR_MAX_COORDINATES,
                "max_corridor_points": config.CORRIDOR_MAX_POINTS,
            },
        }
    )


@api_view(["POST"])
def corridor(request):
    with request_scope():
        serializer = CorridorRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = build_corridor_forecast(**serializer.validated_data)
        return Response(serialize_corridor(result))
