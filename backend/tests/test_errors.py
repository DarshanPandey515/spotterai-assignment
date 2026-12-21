from django.test import Client, override_settings


def test_malformed_json_error():
    response = Client().post(
        "/api/trips/", "{", content_type="application/json", HTTP_HOST="localhost"
    )
    assert response.status_code == 400
    assert set(response.json()["error"]) == {"code", "message", "fields"}


def test_method_error():
    response = Client().get("/api/trips/", HTTP_HOST="localhost")
    assert response.status_code == 405
    assert "error" in response.json()


def test_media_type_error():
    response = Client().post(
        "/api/trips/", "x", content_type="text/plain", HTTP_HOST="localhost"
    )
    assert response.status_code == 415
    assert "error" in response.json()


def test_cors_only_for_allowed_origin():
    with override_settings(CORS_ALLOWED_ORIGINS=["https://frontend.example"]):
        client = Client()
        response = client.get(
            "/health/", HTTP_HOST="localhost", HTTP_ORIGIN="https://frontend.example"
        )
        assert response["Access-Control-Allow-Origin"] == "https://frontend.example"
        response = client.get(
            "/health/", HTTP_HOST="localhost", HTTP_ORIGIN="https://other.example"
        )
        assert "Access-Control-Allow-Origin" not in response


def test_unexpected_api_error_is_sanitized():
    from unittest.mock import patch

    with patch(
        "backend.api.views.assess_trip", side_effect=RuntimeError("private detail")
    ):
        from datetime import datetime, timedelta, timezone

        payload = {
            "origin": "a",
            "destination": "b",
            "departure_at": (
                datetime.now(timezone.utc) + timedelta(hours=1)
            ).isoformat(),
            "load_lb": 1000,
        }
        response = Client().post(
            "/api/trips/",
            payload,
            content_type="application/json",
            HTTP_HOST="localhost",
        )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert b"private detail" not in response.content
