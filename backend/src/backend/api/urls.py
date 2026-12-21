from django.urls import path

from backend.api import views

urlpatterns = [
    path("trips/", views.trips),
    path("corridor/", views.corridor),
    path("capabilities/", views.capabilities),
]
