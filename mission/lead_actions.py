"""Audited internal ownership and follow-up actions for saved enquiries.

No automated communication is sent, and the 'contacted' action requires a
staff attestation. Admin-only, CSRF-protected POSTs; no visitor content in
audit events or logs.
"""
import re
from urllib.parse import urlencode
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import user_passes_test
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Enquiry, EnquiryStaffAction


# Shared allowlist for the owner-only triage view and return navigation.
# No caller-supplied URL, fragment or arbitrary query parameter is trusted.
TRIAGE_FILTERS = frozenset({
    "unassigned", "overdue", "today", "upcoming", "unscheduled", "all",
})


def _superuser(user):
    return user.is_active and user.is_superuser


def _owner_return_url(request):
    """Return to the same owner queue tab/page without open redirects.

    Only server-known filters and short positive page numbers are allowed;
    the rendered form supplies the effective paginator page, not raw input.
    If the action removes the last row, Paginator.get_page safely clamps it.
    """
    if request.POST.get("return_to") == "triage":
        selected = request.POST.get("return_filter", "unassigned")
        if selected not in TRIAGE_FILTERS:
            selected = "unassigned"
        params = {"filter": selected}
        page_value = request.POST.get("return_page", "")
        if (isinstance(page_value, str) and len(page_value) <= 6
                and page_value.isascii() and page_value.isdecimal()):
            page_number = int(page_value)
            if page_number > 1:
                params["page"] = page_number
        return reverse("mission_lead_triage") + "?" + urlencode(params)
    return reverse("mission_growth_dashboard") + "#follow-up-queue"


def eligible_for_delegation(user):
    """Only active staff allowed to handle Hope enquiries may receive them."""
    return bool(
        user.is_active and user.is_staff
        and (user.is_superuser or (
            user.has_perm("mission.handle_assigned_enquiries")
            and user.has_perm("wagtailadmin.access_admin")
        ))
    )


def eligible_delegate_users(exclude_id=None):
    """Selectable staff identities; never an arbitrary user/email recipient."""
    candidates = get_user_model().objects.filter(
        is_active=True, is_staff=True,
    ).order_by("username", "pk")
    if exclude_id is not None:
        candidates = candidates.exclude(pk=exclude_id)
    return [user for user in candidates if eligible_for_delegation(user)]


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
    if action not in ("claim", "delegate", "schedule", "contacted"):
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
    target = None
    if action == "delegate":
        staff_id = request.POST.get("assigned_to_id", "")
        if (not staff_id.isascii() or not staff_id.isdecimal()
                or len(staff_id) > 12 or staff_id == "0"):
            return HttpResponse("Choose a valid staff member.", status=400)
        if request.POST.get("delegation_confirm") != "yes":
            return HttpResponse("Confirm the staff delegation first.", status=400)
        target = get_user_model().objects.filter(pk=int(staff_id)).first()
        if (target is None or target.pk == request.user.pk
                or not eligible_for_delegation(target)):
            return HttpResponse("Choose another authorised and active staff member.", status=400)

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
        elif action == "delegate":
            # Do not silently displace an existing owner, even another admin.
            if enquiry.assigned_to_id is not None:
                return HttpResponse("This enquiry already has an owner.", status=409)
            # Revalidate inside the write transaction before assigning.
            # A fresh instance avoids using cached Django permissions from
            # pre-validation if access changed before the lock was acquired.
            target = get_user_model().objects.get(pk=target.pk)
            if not eligible_for_delegation(target):
                return HttpResponse("Staff member is no longer eligible.", status=409)
            enquiry.assigned_to = target
            enquiry.save(update_fields=["assigned_to"])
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
            delegated_to=target,
            previous_follow_up_on=previous_date,
            new_follow_up_on=enquiry.follow_up_on,
        )
    messages.success(request, {
        "claim": "Enquiry assigned to you. Arrange the actual follow-up.",
        "delegate": "Enquiry delegated to the selected staff member. No message was sent.",
        "schedule": "Follow-up date updated. No message has been sent.",
        "contacted": "Contact recorded with the next follow-up date.",
    }[action])
    return redirect(_owner_return_url(request))
