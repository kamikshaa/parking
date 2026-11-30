from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ParkingRecord, ParkingSlot, VEHICLE_TYPE_BIKE, VEHICLE_TYPE_CAR


class ParkingSystemTests(TestCase):
    """End-to-end tests for the Vehicle Parking Management System."""

    def setUp(self):
        self.user_model = get_user_model()
        self.admin = self.user_model.objects.get(username="admin")

    def login_admin(self):
        logged_in = self.client.login(username="admin", password="admin123")
        self.assertTrue(logged_in)

    def test_initial_seed_slots_and_admin(self):
        self.assertEqual(ParkingSlot.objects.count(), 20)
        self.assertEqual(ParkingSlot.objects.filter(vehicle_type=VEHICLE_TYPE_BIKE).count(), 10)
        self.assertEqual(ParkingSlot.objects.filter(vehicle_type=VEHICLE_TYPE_CAR).count(), 10)
        self.assertTrue(ParkingSlot.objects.filter(slot_number="B-01").exists())
        self.assertTrue(ParkingSlot.objects.filter(slot_number="B-10").exists())
        self.assertTrue(ParkingSlot.objects.filter(slot_number="C-01").exists())
        self.assertTrue(ParkingSlot.objects.filter(slot_number="C-10").exists())
        self.assertTrue(self.admin.is_superuser)

    def test_auth_login_and_logout(self):
        # Unauthenticated dashboard redirects to login
        resp = self.client.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp.url)

        # Login succeeds
        resp = self.client.post(
            reverse("login"),
            {"username": "admin", "password": "admin123"},
        )
        self.assertRedirects(resp, reverse("dashboard"))

        # Logout redirects to login
        resp = self.client.post(reverse("logout"))
        self.assertRedirects(resp, reverse("login"))

    def test_vehicle_entry_auto_slot_allocation_and_duplicate_guard(self):
        self.login_admin()

        resp1 = self.client.post(
            reverse("vehicle_entry"),
            {
                "owner_name": "Rahul Sharma",
                "vehicle_number": "mh12 ab 1234",
                "phone_number": "9876543210",
                "vehicle_type": VEHICLE_TYPE_BIKE,
            },
        )
        self.assertRedirects(resp1, reverse("dashboard"))
        rec1 = ParkingRecord.objects.get(vehicle_number="MH12AB1234")
        self.assertEqual(rec1.slot_label, "B-01")
        self.assertTrue(ParkingSlot.objects.get(slot_number="B-01").is_occupied)

        # Duplicate active vehicle rejected
        dup_resp = self.client.post(
            reverse("vehicle_entry"),
            {
                "owner_name": "Rahul Sharma",
                "vehicle_number": "MH12AB1234",
                "phone_number": "9876543210",
                "vehicle_type": VEHICLE_TYPE_BIKE,
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertContains(dup_resp, "already parked")

        # Next bike gets B-02; first car gets C-01
        self.client.post(
            reverse("vehicle_entry"),
            {
                "owner_name": "Anita Verma",
                "vehicle_number": "MH14XY9988",
                "phone_number": "9123456789",
                "vehicle_type": VEHICLE_TYPE_BIKE,
            },
        )
        self.assertEqual(
            ParkingRecord.objects.get(vehicle_number="MH14XY9988").slot_label,
            "B-02",
        )

        self.client.post(
            reverse("vehicle_entry"),
            {
                "owner_name": "Vikram Rao",
                "vehicle_number": "KA01CD4321",
                "phone_number": "9988776655",
                "vehicle_type": VEHICLE_TYPE_CAR,
            },
        )
        self.assertEqual(
            ParkingRecord.objects.get(vehicle_number="KA01CD4321").slot_label,
            "C-01",
        )

    def test_full_capacity_prevents_overbooking(self):
        self.login_admin()
        for i in range(1, 11):
            self.client.post(
                reverse("vehicle_entry"),
                {
                    "owner_name": f"Rider {i}",
                    "vehicle_number": f"MH12BK{i:04d}",
                    "phone_number": "9876543210",
                    "vehicle_type": VEHICLE_TYPE_BIKE,
                },
            )
        self.assertEqual(
            ParkingSlot.objects.filter(vehicle_type=VEHICLE_TYPE_BIKE, is_occupied=False).count(),
            0,
        )

        overflow_resp = self.client.post(
            reverse("vehicle_entry"),
            {
                "owner_name": "Extra Rider",
                "vehicle_number": "MH12BK9999",
                "phone_number": "9876543210",
                "vehicle_type": VEHICLE_TYPE_BIKE,
            },
        )
        self.assertEqual(overflow_resp.status_code, 200)
        self.assertContains(overflow_resp, "No available Bike parking slots")

    def test_fee_calculation_and_exit_frees_slot(self):
        self.login_admin()

        # Bike parked 20 minutes ago -> minimum 1 hour -> Rs. 10.00
        bike_slot = ParkingSlot.objects.get(slot_number="B-01")
        bike_slot.is_occupied = True
        bike_slot.save()
        bike_rec = ParkingRecord.objects.create(
            owner_name="Suresh",
            vehicle_number="MH01BK1111",
            phone_number="9876500001",
            vehicle_type=VEHICLE_TYPE_BIKE,
            slot=bike_slot,
            slot_label="B-01",
            entry_time=timezone.now() - timedelta(minutes=20),
        )
        resp = self.client.post(reverse("vehicle_exit_process", args=[bike_rec.id]))
        self.assertRedirects(resp, reverse("parking_receipt", args=[bike_rec.id]))
        bike_rec.refresh_from_db()
        bike_slot.refresh_from_db()
        self.assertEqual(bike_rec.status, ParkingRecord.STATUS_EXITED)
        self.assertEqual(bike_rec.duration_hours, 1)
        self.assertEqual(bike_rec.parking_fee, Decimal("10.00"))
        self.assertFalse(bike_slot.is_occupied)

        # Car parked 1 hour 15 minutes ago -> 2 hours -> Rs. 40.00
        car_slot = ParkingSlot.objects.get(slot_number="C-01")
        car_slot.is_occupied = True
        car_slot.save()
        car_rec = ParkingRecord.objects.create(
            owner_name="Meena",
            vehicle_number="DL04CA2222",
            phone_number="9876500002",
            vehicle_type=VEHICLE_TYPE_CAR,
            slot=car_slot,
            slot_label="C-01",
            entry_time=timezone.now() - timedelta(hours=1, minutes=15),
        )
        self.client.post(reverse("vehicle_exit_process", args=[car_rec.id]))
        car_rec.refresh_from_db()
        car_slot.refresh_from_db()
        self.assertEqual(car_rec.duration_hours, 2)
        self.assertEqual(car_rec.parking_fee, Decimal("40.00"))
        self.assertFalse(car_slot.is_occupied)

    def test_slot_management_add_and_delete(self):
        self.login_admin()
        add_resp = self.client.post(
            reverse("slot_management"),
            {"slot_number": "B-11", "vehicle_type": VEHICLE_TYPE_BIKE},
        )
        self.assertRedirects(add_resp, reverse("slot_management"))
        new_slot = ParkingSlot.objects.get(slot_number="B-11")

        # Occupy it and verify deletion is blocked
        new_slot.is_occupied = True
        new_slot.save()
        del_occupied = self.client.post(reverse("slot_delete", args=[new_slot.id]))
        self.assertRedirects(del_occupied, reverse("slot_management"))
        self.assertTrue(ParkingSlot.objects.filter(pk=new_slot.id).exists())

        # Free it and delete
        new_slot.is_occupied = False
        new_slot.save()
        del_free = self.client.post(reverse("slot_delete", args=[new_slot.id]))
        self.assertRedirects(del_free, reverse("slot_management"))
        self.assertFalse(ParkingSlot.objects.filter(pk=new_slot.id).exists())

    def test_search_and_history_views(self):
        self.login_admin()
        self.client.post(
            reverse("vehicle_entry"),
            {
                "owner_name": "Karan Patel",
                "vehicle_number": "GJ05ZZ7788",
                "phone_number": "9825012345",
                "vehicle_type": VEHICLE_TYPE_CAR,
            },
        )
        search_resp = self.client.get(reverse("vehicle_search"), {"q": "gj05"})
        self.assertEqual(search_resp.status_code, 200)
        self.assertContains(search_resp, "GJ05ZZ7788")
        self.assertContains(search_resp, "Karan Patel")

        history_resp = self.client.get(reverse("parking_history"), {"vehicle_type": "Car"})
        self.assertEqual(history_resp.status_code, 200)
        self.assertContains(history_resp, "GJ05ZZ7788")

        csv_resp = self.client.get(reverse("parking_history"), {"export": "csv"})
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("text/csv", csv_resp["Content-Type"])
        self.assertIn(b"GJ05ZZ7788", csv_resp.content)
