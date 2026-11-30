import csv
import re
from datetime import datetime, time
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ParkingSlotForm, VehicleEntryForm
from .models import (
    HOURLY_RATES,
    ParkingRecord,
    ParkingSlot,
    VEHICLE_TYPE_BIKE,
    VEHICLE_TYPE_CAR,
    natural_slot_key,
)


def _build_dashboard_stats():
    """Compute overall and per-vehicle-type slot statistics and revenue."""
    slots = list(ParkingSlot.objects.all())
    bike_slots = sorted(
        [s for s in slots if s.vehicle_type == VEHICLE_TYPE_BIKE],
        key=lambda s: natural_slot_key(s.slot_number),
    )
    car_slots = sorted(
        [s for s in slots if s.vehicle_type == VEHICLE_TYPE_CAR],
        key=lambda s: natural_slot_key(s.slot_number),
    )

    total_slots = len(slots)
    occupied_slots = sum(1 for s in slots if s.is_occupied)
    available_slots = total_slots - occupied_slots

    bike_total = len(bike_slots)
    bike_occupied = sum(1 for s in bike_slots if s.is_occupied)
    bike_available = bike_total - bike_occupied

    car_total = len(car_slots)
    car_occupied = sum(1 for s in car_slots if s.is_occupied)
    car_available = car_total - car_occupied

    today = timezone.localdate()
    today_start = timezone.make_aware(datetime.combine(today, time.min))
    today_end = timezone.make_aware(datetime.combine(today, time.max))
    exited_qs = ParkingRecord.objects.filter(status=ParkingRecord.STATUS_EXITED)
    total_revenue = exited_qs.aggregate(total=Sum("parking_fee"))["total"] or Decimal("0.00")
    today_revenue = (
        exited_qs.filter(exit_time__range=(today_start, today_end)).aggregate(
            total=Sum("parking_fee")
        )["total"]
        or Decimal("0.00")
    )

    return {
        "bike_slots": bike_slots,
        "car_slots": car_slots,
        "total_slots": total_slots,
        "available_slots": available_slots,
        "occupied_slots": occupied_slots,
        "bike_total": bike_total,
        "bike_available": bike_available,
        "bike_occupied": bike_occupied,
        "car_total": car_total,
        "car_available": car_available,
        "car_occupied": car_occupied,
        "total_revenue": total_revenue,
        "today_revenue": today_revenue,
    }


def _attach_active_records(slots):
    """Map currently parked records onto slots to avoid N+1 database queries."""
    active_records = ParkingRecord.objects.filter(
        status=ParkingRecord.STATUS_PARKED,
        slot__isnull=False,
    ).select_related("slot")
    now = timezone.now()
    record_by_slot = {}
    for rec in active_records:
        rec.live_breakdown = rec.calculate_fee_breakdown(now)
        record_by_slot[rec.slot_id] = rec
    for slot in slots:
        slot.active_record = record_by_slot.get(slot.id)
    return slots


def login_view(request):
    """Admin login page."""
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = AuthenticationForm(request, data=request.POST or None)
    for field in form.fields.values():
        field.widget.attrs["class"] = "form-control"
    form.fields["username"].widget.attrs["placeholder"] = "Enter admin username"
    form.fields["password"].widget.attrs["placeholder"] = "Enter password"

    if request.method == "POST":
        if form.is_valid():
            login(request, form.get_user())
            messages.success(request, f"Welcome back, {request.user.username}!")
            next_url = request.GET.get("next") or "dashboard"
            return redirect(next_url)
        messages.error(request, "Invalid username or password. Please try again.")

    return render(request, "parking/login.html", {"form": form})


@require_POST
def logout_view(request):
    """Log out the authenticated admin user."""
    logout(request)
    messages.info(request, "You have been logged out successfully.")
    return redirect("login")


@login_required
def dashboard(request):
    """Main admin dashboard showing live stats, slot map, and active vehicles."""
    stats = _build_dashboard_stats()
    all_slots = stats["bike_slots"] + stats["car_slots"]
    _attach_active_records(all_slots)

    now = timezone.now()
    active_vehicles = list(
        ParkingRecord.objects.filter(status=ParkingRecord.STATUS_PARKED)
        .select_related("slot")
        .order_by("-entry_time")[:8]
    )
    for record in active_vehicles:
        record.live_breakdown = record.calculate_fee_breakdown(now)

    context = {
        **stats,
        "active_vehicles": active_vehicles,
        "rates": HOURLY_RATES,
    }
    return render(request, "parking/dashboard.html", context)


@login_required
def vehicle_entry(request):
    """Vehicle entry form with automatic lowest-number slot allocation."""
    initial = {}
    preselected_type = request.GET.get("vehicle_type")
    if preselected_type in (VEHICLE_TYPE_BIKE, VEHICLE_TYPE_CAR):
        initial["vehicle_type"] = preselected_type

    form = VehicleEntryForm(request.POST or None, initial=initial)
    stats = _build_dashboard_stats()

    if request.method == "POST" and form.is_valid():
        vehicle_type = form.cleaned_data["vehicle_type"]
        with transaction.atomic():
            available_slots = list(
                ParkingSlot.objects.select_for_update().filter(
                    vehicle_type=vehicle_type,
                    is_occupied=False,
                )
            )
            if not available_slots:
                messages.error(
                    request,
                    f"No available {vehicle_type} parking slots right now. All {vehicle_type} slots are occupied.",
                )
            else:
                chosen_slot = min(
                    available_slots,
                    key=lambda s: natural_slot_key(s.slot_number),
                )
                chosen_slot.is_occupied = True
                chosen_slot.save(update_fields=["is_occupied"])

                record = form.save(commit=False)
                record.slot = chosen_slot
                record.slot_label = chosen_slot.slot_number
                record.status = ParkingRecord.STATUS_PARKED
                record.save()

                messages.success(
                    request,
                    f"Vehicle {record.vehicle_number} ({record.vehicle_type}) parked in slot {chosen_slot.slot_number}.",
                )
                return redirect("dashboard")

    return render(
        request,
        "parking/vehicle_entry.html",
        {
            "form": form,
            "rates": HOURLY_RATES,
            **stats,
        },
    )


@login_required
def vehicle_exit_list(request):
    """List all currently parked vehicles with live duration and estimated fee."""
    now = timezone.now()
    query = re.sub(r"\s+", "", request.GET.get("q", "")).upper()

    parked_qs = ParkingRecord.objects.filter(status=ParkingRecord.STATUS_PARKED).select_related("slot")
    if query:
        parked_qs = parked_qs.filter(vehicle_number__icontains=query)

    parked_records = list(parked_qs)
    for record in parked_records:
        record.live_breakdown = record.calculate_fee_breakdown(now)

    return render(
        request,
        "parking/vehicle_exit_list.html",
        {
            "parked_records": parked_records,
            "query": request.GET.get("q", ""),
            "rates": HOURLY_RATES,
        },
    )


@login_required
def vehicle_exit_process(request, record_id):
    """Confirm exit, calculate final fee (min 1 hour), and free the parking slot."""
    record = get_object_or_404(ParkingRecord.objects.select_related("slot"), pk=record_id)
    if record.status == ParkingRecord.STATUS_EXITED:
        messages.info(request, f"Vehicle {record.vehicle_number} has already exited.")
        return redirect("parking_receipt", record_id=record.id)

    now = timezone.now()
    breakdown = record.calculate_fee_breakdown(now)

    if request.method == "POST":
        with transaction.atomic():
            locked_record = get_object_or_404(
                ParkingRecord.objects.select_for_update(),
                pk=record_id,
            )
            if locked_record.status == ParkingRecord.STATUS_EXITED:
                messages.info(request, f"Vehicle {locked_record.vehicle_number} has already exited.")
                return redirect("parking_receipt", record_id=locked_record.id)

            exit_dt = timezone.now()
            final_breakdown = locked_record.calculate_fee_breakdown(exit_dt)

            locked_record.exit_time = exit_dt
            locked_record.duration_hours = final_breakdown["billed_hours"]
            locked_record.parking_fee = final_breakdown["fee"]
            locked_record.status = ParkingRecord.STATUS_EXITED
            locked_record.save()

            if locked_record.slot_id:
                slot = ParkingSlot.objects.select_for_update().filter(pk=locked_record.slot_id).first()
                if slot:
                    slot.is_occupied = False
                    slot.save(update_fields=["is_occupied"])

            messages.success(
                request,
                f"Vehicle {locked_record.vehicle_number} exited from slot {locked_record.slot_label}. "
                f"Total Fee: Rs. {locked_record.parking_fee}.",
            )
            return redirect("parking_receipt", record_id=locked_record.id)

    return render(
        request,
        "parking/vehicle_exit_confirm.html",
        {
            "record": record,
            "breakdown": breakdown,
        },
    )


@login_required
def parking_receipt(request, record_id):
    """Printable parking receipt for an exited (or active) vehicle."""
    record = get_object_or_404(ParkingRecord, pk=record_id)
    breakdown = record.calculate_fee_breakdown(record.exit_time or timezone.now())
    return render(
        request,
        "parking/receipt.html",
        {
            "record": record,
            "breakdown": breakdown,
        },
    )


@login_required
def slot_management(request):
    """Manage Bike & Car parking slots: view Green/Red status, add or remove slots."""
    form = ParkingSlotForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        slot = form.save()
        messages.success(
            request,
            f"Parking slot {slot.slot_number} ({slot.vehicle_type}) added successfully.",
        )
        return redirect("slot_management")

    stats = _build_dashboard_stats()
    all_slots = sorted(
        stats["bike_slots"] + stats["car_slots"],
        key=lambda s: (0 if s.vehicle_type == VEHICLE_TYPE_BIKE else 1, natural_slot_key(s.slot_number)),
    )
    _attach_active_records(all_slots)

    return render(
        request,
        "parking/slot_management.html",
        {
            **stats,
            "all_slots": all_slots,
            "form": form,
        },
    )


@login_required
@require_POST
def slot_delete(request, slot_id):
    """Delete an unoccupied parking slot."""
    with transaction.atomic():
        slot = get_object_or_404(ParkingSlot.objects.select_for_update(), pk=slot_id)
        if slot.is_occupied:
            messages.error(
                request,
                f"Cannot delete slot {slot.slot_number} while it is occupied.",
            )
        else:
            slot_label = slot.slot_number
            slot.delete()
            messages.success(request, f"Slot {slot_label} deleted successfully.")
    return redirect("slot_management")


@login_required
def vehicle_search(request):
    """Search vehicles by vehicle number across active and past parking records."""
    raw_query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "all")
    normalized_query = re.sub(r"\s+", "", raw_query).upper()

    results_qs = ParkingRecord.objects.select_related("slot")
    if normalized_query:
        results_qs = results_qs.filter(vehicle_number__icontains=normalized_query)
    if status_filter in (ParkingRecord.STATUS_PARKED, ParkingRecord.STATUS_EXITED):
        results_qs = results_qs.filter(status=status_filter)

    now = timezone.now()
    results = list(results_qs[:100])
    for rec in results:
        if rec.status == ParkingRecord.STATUS_PARKED:
            rec.live_breakdown = rec.calculate_fee_breakdown(now)

    return render(
        request,
        "parking/vehicle_search.html",
        {
            "results": results,
            "query": raw_query,
            "status_filter": status_filter,
        },
    )


@login_required
def parking_history(request):
    """Complete vehicle parking history with filtering, pagination, and CSV export."""
    vehicle_type = request.GET.get("vehicle_type", "")
    status_filter = request.GET.get("status", "")
    query = request.GET.get("q", "").strip()
    date_filter = request.GET.get("date", "").strip()

    records_qs = ParkingRecord.objects.select_related("slot").all()

    if vehicle_type in (VEHICLE_TYPE_BIKE, VEHICLE_TYPE_CAR):
        records_qs = records_qs.filter(vehicle_type=vehicle_type)
    if status_filter in (ParkingRecord.STATUS_PARKED, ParkingRecord.STATUS_EXITED):
        records_qs = records_qs.filter(status=status_filter)
    if query:
        norm_q = re.sub(r"\s+", "", query).upper()
        records_qs = records_qs.filter(
            Q(vehicle_number__icontains=norm_q)
            | Q(owner_name__icontains=query)
            | Q(slot_label__icontains=norm_q)
        )
    if date_filter:
        records_qs = records_qs.filter(entry_time__date=date_filter)

    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="parking_history.csv"'
        writer = csv.writer(response)
        writer.writerow([
            "ID",
            "Owner Name",
            "Vehicle Number",
            "Phone Number",
            "Vehicle Type",
            "Slot",
            "Entry Time",
            "Exit Time",
            "Billed Hours",
            "Parking Fee (Rs.)",
            "Status",
        ])
        for rec in records_qs:
            writer.writerow([
                rec.id,
                rec.owner_name,
                rec.vehicle_number,
                rec.phone_number,
                rec.vehicle_type,
                rec.slot_label,
                timezone.localtime(rec.entry_time).strftime("%Y-%m-%d %H:%M:%S"),
                timezone.localtime(rec.exit_time).strftime("%Y-%m-%d %H:%M:%S") if rec.exit_time else "-",
                rec.duration_hours if rec.status == ParkingRecord.STATUS_EXITED else "-",
                f"{rec.parking_fee:.2f}" if rec.status == ParkingRecord.STATUS_EXITED else "-",
                rec.status,
            ])
        return response

    filtered_revenue = (
        records_qs.filter(status=ParkingRecord.STATUS_EXITED).aggregate(total=Sum("parking_fee"))["total"]
        or Decimal("0.00")
    )
    total_count = records_qs.count()

    paginator = Paginator(records_qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "parking/parking_history.html",
        {
            "page_obj": page_obj,
            "total_count": total_count,
            "filtered_revenue": filtered_revenue,
            "vehicle_type": vehicle_type,
            "status_filter": status_filter,
            "query": query,
            "date_filter": date_filter,
        },
    )


@login_required
def api_slot_summary(request):
    """Lightweight JSON endpoint for live dashboard/slot status refresh."""
    stats = _build_dashboard_stats()
    return JsonResponse(
        {
            "total_slots": stats["total_slots"],
            "available_slots": stats["available_slots"],
            "occupied_slots": stats["occupied_slots"],
            "bike": {
                "total": stats["bike_total"],
                "available": stats["bike_available"],
                "occupied": stats["bike_occupied"],
            },
            "car": {
                "total": stats["car_total"],
                "available": stats["car_available"],
                "occupied": stats["car_occupied"],
            },
            "today_revenue": str(stats["today_revenue"]),
            "total_revenue": str(stats["total_revenue"]),
        }
    )
