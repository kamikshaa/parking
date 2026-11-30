from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from parking.models import ParkingSlot, VEHICLE_TYPE_BIKE, VEHICLE_TYPE_CAR


class Command(BaseCommand):
    help = "Seed 10 Bike slots (B-01..B-10), 10 Car slots (C-01..C-10), and default admin user."

    def handle(self, *args, **options):
        created_slots = 0
        for i in range(1, 11):
            _, created = ParkingSlot.objects.get_or_create(
                slot_number=f"B-{i:02d}",
                defaults={"vehicle_type": VEHICLE_TYPE_BIKE},
            )
            if created:
                created_slots += 1

        for i in range(1, 11):
            _, created = ParkingSlot.objects.get_or_create(
                slot_number=f"C-{i:02d}",
                defaults={"vehicle_type": VEHICLE_TYPE_CAR},
            )
            if created:
                created_slots += 1

        User = get_user_model()
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", "admin@parking.local", "admin123")
            self.stdout.write(self.style.SUCCESS("Created default admin user (admin / admin123)."))

        self.stdout.write(
            self.style.SUCCESS(f"Slot seeding complete ({created_slots} new slots created).")
        )
