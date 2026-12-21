from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from django.test import Client

from route_weather.models import (
    GeoPoint,
    Route,
    Checkpoint,
    RiskLevel,
    TripResult,
    ResultWarning,
)
from route_weather.recommendation import assess_route, recommend
from route_weather.errors import ProviderFailure, RequestTimeout


def request_data():
    return {
        "origin": "Chicago, IL",
        "destination": "Denver, CO",
        "departure_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "load_lb": 40000,
        "interval_miles": 25,
    }


def trip_result(known=True):
    point = GeoPoint(41, -87)
    checkpoint = Checkpoint(
        point,
        1609.344,
        datetime.now(timezone.utc),
        0 if known else None,
        0 if known else None,
        0 if known else None,
        RiskLevel.LOW if known else None,
    )
    assessment = assess_route(
        Route([point, GeoPoint(42, -88)], 1609.344, 3600), [checkpoint]
    )
    return TripResult(
        recommend([assessment]),
        [ResultWarning("route_shortfall", "One distinct route found.")],
    )


@patch("backend.api.views.assess_trip")
def test_trip_response_contract(engine):
    engine.return_value = trip_result()
    response = Client().post(
        "/api/trips/",
        request_data(),
        content_type="application/json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["recommended_route_id"] == 1
    route = data["routes"][0]
    assert route["geometry"]["coordinates"][0] == [-87, 41]
    assert route["checkpoints"][0]["eta"].endswith("Z")
    assert route["checkpoints"][0]["risk"] == "low"
    assert route["is_eligible"]


@patch("backend.api.views.assess_trip")
def test_unknown_weather_is_null(engine):
    engine.return_value = trip_result(False)
    response = Client().post(
        "/api/trips/",
        request_data(),
        content_type="application/json",
        HTTP_HOST="localhost",
    )
    data = response.json()
    assert data["recommended_route_id"] is None
    assert data["routes"][0]["average_risk"] is None
    assert data["routes"][0]["checkpoints"][0]["risk"] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("load_lb", -1),
        ("load_lb", 150001),
        ("load_lb", "NaN"),
        ("load_lb", True),
        ("interval_miles", 0),
        ("origin", " "),
        ("departure_at", "2030-01-01T12:00:00"),
    ],
)
@patch("backend.api.views.assess_trip")
def test_invalid_fields_before_provider(engine, field, value):
    data = request_data()
    data[field] = value
    response = Client().post(
        "/api/trips/", data, content_type="application/json", HTTP_HOST="localhost"
    )
    assert response.status_code == 400
    assert field in response.json()["error"]["fields"]
    engine.assert_not_called()


@pytest.mark.parametrize("minutes,status", [(-4, 200), (-6, 400), (17 * 24 * 60, 400)])
@patch("backend.api.views.assess_trip")
def test_departure_window(engine, minutes, status):
    engine.return_value = trip_result()
    data = request_data()
    data["departure_at"] = (
        datetime.now(timezone.utc) + timedelta(minutes=minutes)
    ).isoformat()
    assert (
        Client()
        .post(
            "/api/trips/", data, content_type="application/json", HTTP_HOST="localhost"
        )
        .status_code
        == status
    )


@pytest.mark.parametrize(
    "error,status",
    [
        (ProviderFailure("weather_failed", "Weather unavailable."), 502),
        (RequestTimeout("provider_timeout", "Timed out."), 504),
    ],
)
@patch("backend.api.views.assess_trip")
def test_provider_errors(engine, error, status):
    engine.side_effect = error
    response = Client().post(
        "/api/trips/",
        request_data(),
        content_type="application/json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == status
    assert set(response.json()["error"]) == {"code", "message", "fields"}


def test_capabilities_match_limits():
    data = Client().get("/api/capabilities/", HTTP_HOST="localhost").json()
    assert data["sampling_intervals_miles"] == [10, 25, 50]
    assert data["limits"]["max_corridor_points"] == 300
