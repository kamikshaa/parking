from django.contrib import admin

from .models import ParkingRecord, ParkingSlot


@admin.register(ParkingSlot)
class ParkingSlotAdmin(admin.ModelAdmin):
    list_display = ("slot_number", "vehicle_type", "is_occupied", "created_at")
    list_filter = ("vehicle_type", "is_occupied")
    search_fields = ("slot_number",)
    ordering = ("vehicle_type", "slot_number")


@admin.register(ParkingRecord)
class ParkingRecordAdmin(admin.ModelAdmin):
    list_display = (
        "vehicle_number",
        "owner_name",
        "vehicle_type",
        "slot_label",
        "entry_time",
        "exit_time",
        "duration_hours",
        "parking_fee",
        "status",
    )
    list_filter = ("status", "vehicle_type")
    search_fields = ("vehicle_number", "owner_name", "phone_number", "slot_label")
    ordering = ("-entry_time",)
