from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("entry/", views.vehicle_entry, name="vehicle_entry"),
    path("exit/", views.vehicle_exit_list, name="vehicle_exit_list"),
    path("exit/<int:record_id>/", views.vehicle_exit_process, name="vehicle_exit_process"),
    path("receipt/<int:record_id>/", views.parking_receipt, name="parking_receipt"),
    path("slots/", views.slot_management, name="slot_management"),
    path("slots/delete/<int:slot_id>/", views.slot_delete, name="slot_delete"),
    path("search/", views.vehicle_search, name="vehicle_search"),
    path("history/", views.parking_history, name="parking_history"),
    path("api/slot-summary/", views.api_slot_summary, name="api_slot_summary"),
]
