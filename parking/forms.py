import re

from django import forms

from .models import ParkingRecord, ParkingSlot


class VehicleEntryForm(forms.ModelForm):
    """Validates vehicle entry details and prevents duplicate active entries."""

    class Meta:
        model = ParkingRecord
        fields = ["owner_name", "vehicle_number", "phone_number", "vehicle_type"]
        widgets = {
            "owner_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter owner full name",
                    "autocomplete": "off",
                }
            ),
            "vehicle_number": forms.TextInput(
                attrs={
                    "class": "form-control uppercase-input",
                    "placeholder": "e.g., MH12AB1234",
                    "autocomplete": "off",
                }
            ),
            "phone_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "10-digit mobile number",
                    "autocomplete": "off",
                }
            ),
            "vehicle_type": forms.Select(attrs={"class": "form-control"}),
        }

    def clean_owner_name(self):
        name = " ".join(self.cleaned_data["owner_name"].split())
        if len(name) < 2:
            raise forms.ValidationError("Please enter a valid owner name (at least 2 characters).")
        return name

    def clean_vehicle_number(self):
        raw = self.cleaned_data["vehicle_number"]
        normalized = re.sub(r"\s+", "", raw).upper()
        if not re.fullmatch(r"[A-Z0-9-]{4,20}", normalized):
            raise forms.ValidationError(
                "Enter a valid vehicle number (4-20 alphanumeric characters, e.g., MH12AB1234)."
            )
        already_parked = ParkingRecord.objects.filter(
            vehicle_number=normalized,
            status=ParkingRecord.STATUS_PARKED,
        ).exists()
        if already_parked:
            raise forms.ValidationError(
                f"Vehicle {normalized} is already parked in the facility."
            )
        return normalized

    def clean_phone_number(self):
        raw = self.cleaned_data["phone_number"]
        digits = re.sub(r"[\s\-()]+", "", raw)
        if digits.startswith("+"):
            digits = digits[1:]
        if not digits.isdigit() or not (10 <= len(digits) <= 15):
            raise forms.ValidationError("Enter a valid phone number (10 to 15 digits).")
        return digits


class ParkingSlotForm(forms.ModelForm):
    """Validates creation of a new parking slot."""

    class Meta:
        model = ParkingSlot
        fields = ["slot_number", "vehicle_type"]
        widgets = {
            "slot_number": forms.TextInput(
                attrs={
                    "class": "form-control uppercase-input",
                    "placeholder": "e.g., B-11 or C-11",
                    "autocomplete": "off",
                }
            ),
            "vehicle_type": forms.Select(attrs={"class": "form-control"}),
        }

    def clean_slot_number(self):
        slot_number = re.sub(r"\s+", "", self.cleaned_data["slot_number"]).upper()
        if not re.fullmatch(r"[A-Z0-9-]{2,10}", slot_number):
            raise forms.ValidationError(
                "Slot number must be 2-10 characters (letters, numbers, or hyphen)."
            )
        if ParkingSlot.objects.filter(slot_number=slot_number).exists():
            raise forms.ValidationError(f"Slot {slot_number} already exists.")
        return slot_number
