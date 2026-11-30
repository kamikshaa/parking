import math
import re
from decimal import Decimal

from django.db import models
from django.utils import timezone

VEHICLE_TYPE_BIKE = "Bike"
VEHICLE_TYPE_CAR = "Car"

VEHICLE_TYPE_CHOICES = [
    (VEHICLE_TYPE_BIKE, "Bike"),
    (VEHICLE_TYPE_CAR, "Car"),
]

HOURLY_RATES = {
    VEHICLE_TYPE_BIKE: 10,
    VEHICLE_TYPE_CAR: 20,
}


def natural_slot_key(slot_number: str):
    """Sort slot labels naturally (e.g., B-01..B-10, B-11)."""
    parts = re.split(r"(\d+)", slot_number.upper())
    return [int(part) if part.isdigit() else part for part in parts]


def format_duration(elapsed_seconds: int) -> str:
    """Format elapsed seconds into a human-readable string like '1h 25m'."""
    total_minutes = max(0, elapsed_seconds // 60)
    hours, minutes = divmod(total_minutes, 60)
    if hours == 0:
        return f"{minutes}m"
    if minutes == 0:
        return f"{hours}h"
    return f"{hours}h {minutes}m"


class ParkingSlot(models.Model):
    """Represents a single physical parking slot for a Bike or Car."""

    slot_number = models.CharField(max_length=10, unique=True)
    vehicle_type = models.CharField(max_length=10, choices=VEHICLE_TYPE_CHOICES)
    is_occupied = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["vehicle_type", "slot_number"]

    def __str__(self) -> str:
        status = "Occupied" if self.is_occupied else "Available"
        return f"{self.slot_number} ({self.vehicle_type} - {status})"


class ParkingRecord(models.Model):
    """Tracks each vehicle parking entry, exit, duration, and calculated fee."""

    STATUS_PARKED = "Parked"
    STATUS_EXITED = "Exited"

    STATUS_CHOICES = [
        (STATUS_PARKED, "Parked"),
        (STATUS_EXITED, "Exited"),
    ]

    owner_name = models.CharField(max_length=100)
    vehicle_number = models.CharField(max_length=20, db_index=True)
    phone_number = models.CharField(max_length=15)
    vehicle_type = models.CharField(max_length=10, choices=VEHICLE_TYPE_CHOICES)
    slot = models.ForeignKey(
        ParkingSlot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="records",
    )
    slot_label = models.CharField(max_length=10)
    entry_time = models.DateTimeField(default=timezone.now)
    exit_time = models.DateTimeField(null=True, blank=True)
    duration_hours = models.PositiveIntegerField(default=0)
    parking_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_PARKED,
        db_index=True,
    )

    class Meta:
        ordering = ["-entry_time"]

    def __str__(self) -> str:
        return f"{self.vehicle_number} - {self.slot_label} ({self.status})"

    @property
    def hourly_rate(self) -> int:
        return HOURLY_RATES.get(self.vehicle_type, 20)

    def calculate_fee_breakdown(self, at_time=None) -> dict:
        """
        Calculate parking duration and fee using:
        - Bike: Rs. 10/hour
        - Car: Rs. 20/hour
        - Minimum 1-hour charge, rounded up to the nearest hour.
        """
        target_time = at_time or self.exit_time or timezone.now()
        elapsed_seconds = max(0, int((target_time - self.entry_time).total_seconds()))
        billed_hours = max(1, math.ceil(elapsed_seconds / 3600))
        rate = self.hourly_rate
        fee = Decimal(billed_hours * rate).quantize(Decimal("0.01"))
        return {
            "elapsed_seconds": elapsed_seconds,
            "elapsed_display": format_duration(elapsed_seconds),
            "billed_hours": billed_hours,
            "hourly_rate": rate,
            "fee": fee,
            "calculated_at": target_time,
        }
