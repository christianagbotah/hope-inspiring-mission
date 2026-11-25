"""Private owner triage for real nonprofit enquiries.

GETs are read-only, no mail is sent, and actual ownership/contact changes go
through the existing CSRF-protected, audited follow-up action endpoints.
"""
from datetime import timedelta

from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import Paginator
from django.db.models import F
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .lead_actions import _superuser, eligible_delegate_users
from .models import Enquiry


TRIAGE_FILTERS = frozenset({
    "unassigned", "overdue", "today", "upcoming", "unscheduled", "all",
})
PAGE_SIZE = 25


@require_GET
@user_passes_test(_superuser, login_url="/admin/login/")
def lead_triage(request):
    """Show only open enquiries to an authorised mission owner."""
    today = timezone.localdate()
    open_enquiries = Enquiry.objects.exclude(stage__in=("won", "closed"))
    counts = {
        "all": open_enquiries.count(),
        "unassigned": open_enquiries.filter(assigned_to__isnull=True).count(),
        "overdue": open_enquiries.filter(follow_up_on__lt=today).count(),
        "today": open_enquiries.filter(follow_up_on=today).count(),
        "upcoming": open_enquiries.filter(follow_up_on__gt=today).count(),
        "unscheduled": open_enquiries.filter(follow_up_on__isnull=True).count(),
    }
    selected = request.GET.get("filter", "unassigned")
    if selected not in TRIAGE_FILTERS:
        selected = "unassigned"
    if selected == "unassigned":
        open_enquiries = open_enquiries.filter(assigned_to__isnull=True)
    elif selected == "overdue":
        open_enquiries = open_enquiries.filter(follow_up_on__lt=today)
    elif selected == "today":
        open_enquiries = open_enquiries.filter(follow_up_on=today)
    elif selected == "upcoming":
        open_enquiries = open_enquiries.filter(follow_up_on__gt=today)
    elif selected == "unscheduled":
        open_enquiries = open_enquiries.filter(follow_up_on__isnull=True)

    # Stable pagination, with unscheduled records at the end of mixed views.
    ordered = open_enquiries.select_related("assigned_to").order_by(
        F("follow_up_on").asc(nulls_last=True), "received_at", "pk"
    )
    page_obj = Paginator(ordered, PAGE_SIZE).get_page(request.GET.get("page"))
    response = render(request, "mission/admin/lead_triage.html", {
        "rows": page_obj.object_list,
        "page_obj": page_obj,
        "counts": counts,
        "active_filter": selected,
        "today": today,
        "follow_up_max_date": today + timedelta(days=180),
        "triage": True,
        "delegate_users": eligible_delegate_users(exclude_id=request.user.pk),
    })
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Referrer-Policy"] = "same-origin"
    return response
