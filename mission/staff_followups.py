"""Private, least-privilege lead desk for individually assigned mission staff.

Only explicitly permissioned staff can open the desk, and only their own
assigned open enquiries appear. Financials, newsletter lists, donations and
other staff's enquiries are never queried for display.
"""
from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import Paginator
from django.db.models import F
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


FOLLOWUP_FILTERS = frozenset({"all", "overdue", "today", "upcoming", "unscheduled"})
PAGE_SIZE = 25


def _followup_filter(value):
    """Only fixed categories may enter queries or be echoed into page links."""
    return value if value in FOLLOWUP_FILTERS else "all"


def _followup_return_url(post_data):
    """Keep the staff member in their queue without trusting redirect inputs."""
    category = _followup_filter(post_data.get("desk_filter", "all"))
    raw_page = post_data.get("desk_page", "1")
    page = raw_page if (raw_page.isascii() and raw_page.isdecimal()
                        and len(raw_page) <= 6 and int(raw_page) > 0) else "1"
    if category == "all" and page == "1":
        return reverse("mission_my_followups")
    return reverse("mission_my_followups") + "?" + urlencode(
        {"filter": category, "page": page}
    )


@require_GET
@user_passes_test(can_handle_assigned_enquiries, login_url="/admin/login/")
def my_followups(request):
    today = timezone.localdate()
    assigned = my_open_enquiries(request.user)
    # Count within the assignment boundary before applying any UI category.
    overdue = assigned.filter(follow_up_on__lt=today).count()
    due_today = assigned.filter(follow_up_on=today).count()
    unscheduled = assigned.filter(follow_up_on__isnull=True).count()
    total_open = assigned.count()
    category = _followup_filter(request.GET.get("filter", "all"))
    if category == "overdue":
        assigned = assigned.filter(follow_up_on__lt=today)
    elif category == "today":
        assigned = assigned.filter(follow_up_on=today)
    elif category == "upcoming":
        assigned = assigned.filter(follow_up_on__gt=today)
    elif category == "unscheduled":
        assigned = assigned.filter(follow_up_on__isnull=True)
    # A stable keyset, including NULL dates last, avoids losing assigned
    # records when the queue exceeds the old 100-row hard limit.
    ordered = assigned.select_related("interested_campaign").order_by(
        F("follow_up_on").asc(nulls_last=True), "received_at", "pk"
    )
    page_obj = Paginator(ordered, PAGE_SIZE).get_page(request.GET.get("page"))
    result = render(request, "mission/admin/my_followups.html", {
        "rows": page_obj.object_list,
        "page_obj": page_obj,
        "active_filter": category,
        "today": today,
        "max_followup_date": today + timedelta(days=180),
        "total_open": total_open,
        "overdue": overdue,
        "due_today": due_today,
        "upcoming": total_open - overdue - due_today - unscheduled,
        "unscheduled": unscheduled,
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
                return redirect(_followup_return_url(request.POST))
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
    return redirect(_followup_return_url(request.POST))
