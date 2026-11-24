"""Private, least-privilege lead desk for individually assigned mission staff.

Only explicitly permissioned staff can open the desk, and only their own
assigned open enquiries appear. Financials, newsletter lists, donations and
other staff's enquiries are never queried for display.
"""
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .lead_actions import _next_date
from .models import Enquiry, EnquiryStaffAction


def can_handle_assigned_enquiries(user):
    return bool(
        user.is_authenticated and user.is_active and user.is_staff
        and user.has_perm("mission.handle_assigned_enquiries")
    )


def my_open_enquiries(user):
    return Enquiry.objects.filter(assigned_to=user).exclude(
        stage__in=("won", "closed")
    )


@require_GET
@user_passes_test(can_handle_assigned_enquiries, login_url="/admin/login/")
def my_followups(request):
    today = timezone.localdate()
    assigned = my_open_enquiries(request.user)
    rows = list(
        assigned.select_related("interested_campaign")
        .order_by("follow_up_on", "received_at", "pk")[:100]
    )
    result = render(request, "mission/admin/my_followups.html", {
        "rows": rows,
        "today": today,
        "max_followup_date": today + timedelta(days=180),
        "total_open": assigned.count(),
        "overdue": assigned.filter(follow_up_on__lt=today).count(),
        "due_today": assigned.filter(follow_up_on=today).count(),
        "unscheduled": assigned.filter(follow_up_on__isnull=True).count(),
    })
    result["Cache-Control"] = "private, no-store"
    result["X-Robots-Tag"] = "noindex, nofollow"
    result["Referrer-Policy"] = "same-origin"
    return result


@user_passes_test(can_handle_assigned_enquiries, login_url="/admin/login/")
@require_POST
def update_my_followup(request, enquiry_id):
    action = request.POST.get("action", "")
    if action not in ("schedule", "contacted"):
        return HttpResponse("Only scheduling and attested contact are available.", status=400)
    try:
        follow_date = _next_date(
            request.POST.get("follow_up_on", ""), timezone.localdate()
        )
    except ValueError as exc:
        return HttpResponse(str(exc), status=400)
    if action == "contacted" and request.POST.get("contact_confirm") != "yes":
        return HttpResponse(
            "Confirm that actual contact occurred before recording it.",
            status=400,
        )
    with transaction.atomic():
        # Query-level ownership prevents ID guessing from exposing or changing
        # any other person's lead; the lock also prevents concurrent updates.
        enquiry = get_object_or_404(
            my_open_enquiries(request.user).select_for_update(), pk=enquiry_id
        )
        previous = enquiry.follow_up_on
        if action == "schedule":
            if previous == follow_date:
                messages.info(request, "That follow-up date was already saved.")
                return redirect(reverse("mission_my_followups"))
            enquiry.follow_up_on = follow_date
            enquiry.save(update_fields=["follow_up_on"])
        else:
            enquiry.follow_up_on = follow_date
            enquiry.stage = "contacted"
            enquiry.contacted_at = timezone.now()
            enquiry.read = True
            enquiry.save(update_fields=[
                "follow_up_on", "stage", "contacted_at", "read"
            ])
        EnquiryStaffAction.objects.create(
            enquiry=enquiry,
            actor=request.user,
            action=action,
            previous_follow_up_on=previous,
            new_follow_up_on=follow_date,
        )
    messages.success(request, (
        "Follow-up date saved. No message was sent."
        if action == "schedule" else
        "Actual contact recorded. No automatic message was sent."
    ))
    return redirect(reverse("mission_my_followups"))
