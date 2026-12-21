from django.test import Client


def test_health_without_database():
    response = Client().get("/health/", HTTP_HOST="localhost")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_missing_endpoint_has_error_envelope():
    response = Client().get("/missing/", HTTP_HOST="localhost")
    assert response.status_code == 404
    assert set(response.json()["error"]) == {"code", "message", "fields"}
