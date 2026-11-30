from django.contrib.auth.hashers import make_password
from django.db import migrations


def seed_initial_data(apps, schema_editor):
    ParkingSlot = apps.get_model("parking", "ParkingSlot")
    User = apps.get_model("auth", "User")

    slots_to_create = []
    for i in range(1, 11):
        code = f"B-{i:02d}"
        if not ParkingSlot.objects.filter(slot_number=code).exists():
            slots_to_create.append(
                ParkingSlot(slot_number=code, vehicle_type="Bike", is_occupied=False)
            )
    for i in range(1, 11):
        code = f"C-{i:02d}"
        if not ParkingSlot.objects.filter(slot_number=code).exists():
            slots_to_create.append(
                ParkingSlot(slot_number=code, vehicle_type="Car", is_occupied=False)
            )
    if slots_to_create:
        ParkingSlot.objects.bulk_create(slots_to_create)

    if not User.objects.filter(username="admin").exists():
        User.objects.create(
            username="admin",
            email="admin@parking.local",
            password=make_password("admin123"),
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )


def unseed_initial_data(apps, schema_editor):
    ParkingSlot = apps.get_model("parking", "ParkingSlot")
    ParkingSlot.objects.filter(
        slot_number__in=[f"B-{i:02d}" for i in range(1, 11)]
        + [f"C-{i:02d}" for i in range(1, 11)]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("parking", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(seed_initial_data, reverse_code=unseed_initial_data),
    ]
