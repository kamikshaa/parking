"""
URL configuration for parking_system project.
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", include("parking.urls")),
]
