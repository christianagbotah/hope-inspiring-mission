"""Audited internal ownership and follow-up actions for saved enquiries.

No automated communication is sent, and the 'contacted' action requires a
staff attestation. Admin-only, CSRF-protected POSTs; no visitor content in
audit events or logs.
"""
import re
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Enquiry, EnquiryStaffAction


def _superuser(user):
    return user.is_active and user.is_superuser


def _owner_return_url(request):
    # Never accept an arbitrary URL or Referer as an action redirect.
    if request.POST.get("return_to") == "triage":
        return reverse("mission_lead_triage") + "?filter=unassigned"
    return reverse("mission_growth_dashboard") + "#follow-up-queue"


def _next_date(value, today):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
        raise ValueError("Choose a valid follow-up date (YYYY-MM-DD).")
    try:
        proposed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Choose a valid calendar date.") from exc
    if not today <= proposed <= today + timedelta(days=180):
        raise ValueError("Follow-up must be between today and the next 180 days.")
    return proposed


@user_passes_test(_superuser, login_url="/admin/login/")
@require_POST
def update_enquiry_followup(request, enquiry_id):
    action = request.POST.get("action")
    if action not in ("claim", "schedule", "contacted"):
        return HttpResponse("Unknown follow-up action.", status=400)
    today = timezone.localdate()
    next_date = None
    if action in ("schedule", "contacted"):
        try:
            next_date = _next_date(request.POST.get("follow_up_on"), today)
        except ValueError as exc:
            return HttpResponse(str(exc), status=400)
    if action == "contacted" and request.POST.get("contact_confirm") != "yes":
        return HttpResponse("Confirm that actual contact occurred before recording it.", status=400)

    with transaction.atomic():
        enquiry = get_object_or_404(
            Enquiry.objects.select_for_update(), pk=enquiry_id
        )
        if enquiry.stage in ("won", "closed"):
            return HttpResponse("This enquiry is no longer open.", status=409)
        if enquiry.assigned_to_id not in (None, request.user.pk):
            # Do not silently take someone else's active follow-up assignment.
            return HttpResponse("This enquiry is assigned to another staff member.", status=409)
        previous_date = enquiry.follow_up_on
        if action == "claim":
            if enquiry.assigned_to_id is None:
                enquiry.assigned_to = request.user
                enquiry.save(update_fields=["assigned_to"])
            else:
                messages.info(request, "This enquiry is already assigned to you.")
                return redirect(_owner_return_url(request))
        elif action == "schedule":
            if enquiry.follow_up_on == next_date:
                messages.info(request, "The existing follow-up date is unchanged.")
                return redirect(_owner_return_url(request))
            enquiry.follow_up_on = next_date
            enquiry.save(update_fields=["follow_up_on"])
        else:
            enquiry.assigned_to = request.user
            enquiry.follow_up_on = next_date
            enquiry.contacted_at = timezone.now()
            enquiry.stage = "contacted"
            enquiry.read = True
            enquiry.save(update_fields=[
                "assigned_to", "follow_up_on", "contacted_at", "stage", "read"
            ])
        EnquiryStaffAction.objects.create(
            enquiry=enquiry, actor=request.user, action=action,
            previous_follow_up_on=previous_date,
            new_follow_up_on=enquiry.follow_up_on,
        )
    messages.success(request, {
        "claim": "Enquiry assigned to you. Arrange the actual follow-up.",
        "schedule": "Follow-up date updated. No message has been sent.",
        "contacted": "Contact recorded with the next follow-up date.",
    }[action])
    return redirect(_owner_return_url(request))
