from django.urls import include, path

from backend.api.views import health

urlpatterns = [path("health/", health), path("api/", include("backend.api.urls"))]
handler400 = "backend.api.errors.bad_request"
handler404 = "backend.api.errors.not_found"
handler500 = "backend.api.errors.server_error"
