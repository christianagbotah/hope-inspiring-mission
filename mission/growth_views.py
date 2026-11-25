"""Private Growth & Impact measurement. Amounts are verified gifts only."""
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Count, Sum
from django.shortcuts import render
from django.utils import timezone
from .models import (
    CampaignPage, Enquiry, EnquiryStaffAction, ImpactResult, NewsletterSubscriber, SupportClick,
    VerifiedGift,
)


@user_passes_test(lambda user: user.is_active and user.is_superuser, login_url="/admin/login/")
def growth_dashboard(request):
    from wagtail.models import Site
    from .models import SiteIdentity
    from .editorial_health import editorial_health_for_site
    from .mail_readiness import email_readiness_for_site
    from .production_handover import production_handover_for_site
    from .outreach_measurement import campaign_response_summary
    from .first_response_metrics import first_response_summary
    site = Site.find_for_request(request) or Site.objects.get(is_default_site=True)
    identity = SiteIdentity.for_site(site)
    now = timezone.now()
    month_start = now.date().replace(day=1)
    click_since = now - timedelta(days=30)
    new_since = now - timedelta(days=30)
    active_enquiries = Enquiry.objects.exclude(stage__in=("won", "closed"))
    unscheduled = active_enquiries.filter(follow_up_on__isnull=True)
    unassigned_new = active_enquiries.filter(stage="new", assigned_to__isnull=True)
    past_due = active_enquiries.filter(follow_up_on__lt=now.date())
    due_today = active_enquiries.filter(follow_up_on=now.date())
    follow_up_queue = active_enquiries.filter(
        follow_up_on__lte=now.date()
    ).select_related("assigned_to").order_by("follow_up_on", "received_at")[:12]
    upcoming_followups = active_enquiries.filter(
        follow_up_on__gt=now.date()
    ).select_related("assigned_to").order_by("follow_up_on", "received_at")[:12]
    unscheduled_followups = unscheduled.select_related("assigned_to").order_by("received_at")[:12]
    site_campaigns = CampaignPage.objects.live().filter(
        path__startswith=site.root_page.path
    )
    live_campaigns = list(site_campaigns.order_by("title")[:40])
    campaign_enquiry_counts = {
        row["interested_campaign_id"]: row["count"]
        for row in (
            Enquiry.objects.filter(
                kind="partnership", interested_campaign_id__isnull=False
            )
            .values("interested_campaign_id")
            .annotate(count=Count("pk"))
        )
    }
    campaign_checklist = [
        {"page": campaign, "missing": campaign.readiness_missing,
         "approved": campaign.funding_approved, "ready": campaign.ready_for_giving,
         "enquiries": campaign_enquiry_counts.get(campaign.pk, 0)}
        for campaign in live_campaigns
    ]

    verified_rows = list(
        VerifiedGift.objects.filter(status="verified")
        .values("currency_code")
        .annotate(total=Sum("amount"), gifts=Count("id"))
        .order_by("currency_code")
    )
    for row in verified_rows:
        row["display_currency"] = "₵" if row["currency_code"] == "GHS" else "$"
        row["total"] = row["total"] or Decimal("0")

    outbound = {
        row["channel"]: row["count"] for row in
        SupportClick.objects.filter(created_at__gte=click_since)
        .values("channel").annotate(count=Count("id"))
    }

    tagged_sources = list(
        Enquiry.objects.filter(received_at__gte=new_since)
        .values("referral_source")
        .annotate(count=Count("pk"))
        .order_by("-count", "referral_source")
    )

    mail_handoff_counts = {
        row["mail_handoff_status"]: row["count"] for row in
        Enquiry.objects.filter(received_at__gte=new_since)
        .values("mail_handoff_status").annotate(count=Count("pk"))
    }
    mail_handoff_attention = (
        Enquiry.objects.filter(received_at__gte=new_since)
        .exclude(mail_handoff_status="accepted")
        .order_by("-received_at", "-pk")[:12]
    )

    sponsor_stats = {
        row["stage"]: row["count"] for row in
        Enquiry.objects.filter(kind="partnership")
        .values("stage").annotate(count=Count("id"))
    }

    context = {
        "page_title": "Growth & Impact",
        "editorial_health": editorial_health_for_site(site),
        "today": now.date(),
        "month_start": month_start,
        "donations": verified_rows,
        "gift_count": VerifiedGift.objects.filter(status="verified").count(),
        "unverified_gifts": VerifiedGift.objects.filter(status="pending").count(),
        "reversed_gifts": VerifiedGift.objects.filter(status="reversed").count(),
        "support_click_count": sum(outbound.values()),
        "support_clicks": outbound,
        "lead_source_counts": tagged_sources,
        "first_response_30d": first_response_summary(
            Enquiry.objects.filter(received_at__gte=new_since, received_at__lte=now),
            as_of=now,
        ),
        "outreach_campaign_response": campaign_response_summary(
            Enquiry.objects.filter(received_at__gte=new_since)
        ),
        "approved_impact_count": ImpactResult.objects.filter(status="approved").count(),
        "pending_impact_count": ImpactResult.objects.filter(status="draft").count(),
        "recent_approved_outcomes": ImpactResult.objects.filter(status="approved")
            .select_related("programme").order_by("-outcome_date", "-pk")[:8],
        "campaign_count": site_campaigns.count(),
        "campaign_checklist": campaign_checklist,
        "campaign_ready_count": sum(1 for c in campaign_checklist if c["ready"]),
        "follow_up_overdue": past_due.count(),
        "follow_up_due_today": due_today.count(),
        "follow_up_unassigned": active_enquiries.filter(assigned_to__isnull=True).count(),
        "follow_up_unscheduled": unscheduled.count(),
        "new_leads_unassigned": unassigned_new.count(),
        "new_leads_for_triage": unassigned_new.order_by("received_at")[:10],
        "follow_up_queue": follow_up_queue,
        "upcoming_followups": upcoming_followups,
        "unscheduled_followups": unscheduled_followups,
        "follow_up_max_date": now.date() + timedelta(days=180),
        "mail_readiness": email_readiness_for_site(site.hostname),
        "production_handover": production_handover_for_site(site),
        "mail_handoff_counts": mail_handoff_counts,
        "mail_handoff_attention": mail_handoff_attention,
        "recent_followup_actions": EnquiryStaffAction.objects.select_related(
            "actor", "enquiry"
        ).order_by("-occurred_at", "-pk")[:8],
        "enquiries_month": Enquiry.objects.filter(received_at__gte=new_since).count(),
        "new_volunteers": Enquiry.objects.filter(kind="volunteer", received_at__gte=new_since).count(),
        "new_partners": Enquiry.objects.filter(kind="partnership", received_at__gte=new_since).count(),
        "partner_pipeline": sponsor_stats,
        "newsletter_subscribers": NewsletterSubscriber.objects.filter(active=True).count(),
        "campaigns": live_campaigns,
        "recent_enquiries": Enquiry.objects.order_by("-received_at")[:8],
        "has_external_analytics": bool(identity.analytics_measurement_id),
        "search_console_token_present": bool(identity.search_console_token),
        "analytics_site_host": site.hostname,
    }
    response = render(request, "mission/admin/growth_dashboard.html", context)
    response["Cache-Control"] = "no-store, private"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response



@user_passes_test(lambda user: user.is_active and user.is_superuser, login_url="/admin/login/")
def download_growth_report(request):
    """PII-free monthly CSV. All currency totals are kept separate."""
    import calendar
    import csv
    import re
    from .outreach_measurement import campaign_response_summary
    from .first_response_metrics import first_response_summary
    from datetime import datetime, date
    from django.http import HttpResponse

    month = request.GET.get("month", timezone.localdate().strftime("%Y-%m"))
    if not re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", month):
        return HttpResponse("Invalid month. Use YYYY-MM.",status=400)
    year, number = (int(x) for x in month.split("-"))
    if number == 12:
        following = date(year + 1, 1, 1)
    else:
        following = date(year, number + 1, 1)
    start = timezone.make_aware(datetime(year, number, 1))
    end = timezone.make_aware(datetime.combine(following, datetime.min.time()))

    response_stats = first_response_summary(
        Enquiry.objects.filter(received_at__gte=start, received_at__lt=end),
    )
    rows = [
        ("staff_first_response_" + name, "enquiry_receipt_cohort", value,
         "enquiries" if name not in ("median_recorded_response_hours", "matured_48h_pct") else
         ("hours" if name == "median_recorded_response_hours" else "percent"),
         "Audited staff-attested contact only; as of export, not proof of delivery. "
         "48-hour clock measures elapsed time, not business days; blank means no valid denominator.")
        for name, value in response_stats.items()
        if name not in ("invalid_timing",)
    ]
    for channel in ("paypal", "cashapp", "campaign"):
        clicks = SupportClick.objects.filter(
            channel=channel, created_at__gte=start, created_at__lt=end
        ).count()
        rows.append(("outbound_donation_clicks",channel,clicks,"clicks","Not verified payments"))
    for kind in ("contact", "volunteer", "partnership"):
        leads = Enquiry.objects.filter(
            kind=kind, received_at__gte=start, received_at__lt=end
        ).count()
        rows.append(("new_enquiries",kind,leads,"enquiries","Not completed programme outcomes"))
    for row in (
        Enquiry.objects.filter(received_at__gte=start, received_at__lt=end)
        .values("referral_source").annotate(count=Count("pk"))
    ):
        rows.append((
            "enquiry_referral_tag",row["referral_source"],row["count"],
            "enquiries","Visitor-submitted outreach tags; not independently verified"
        ))
    for row in (
        Enquiry.objects.filter(
            kind="partnership", interested_campaign_id__isnull=False,
            received_at__gte=start, received_at__lt=end
        )
        .values("interested_campaign__slug")
        .annotate(count=Count("pk"))
    ):
        rows.append((
            "campaign_partnership_enquiries",
            row["interested_campaign__slug"], row["count"],
            "enquiries", "Selected published campaign, not a sponsorship agreement"
        ))
    campaign_tags = campaign_response_summary(
        Enquiry.objects.filter(received_at__gte=start, received_at__lt=end),
        limit=None,  # Export the full tag breakdown; dashboard/report show top 12.
    )
    for row in campaign_tags["rows"]:
        for kind in ("enquiries", "partnership", "volunteer", "contact", "partnerships_marked_established"):
            rows.append((
                "outreach_campaign_" + kind,
                row["outreach_campaign"], row[kind], "enquiries",
                "Visitor-submitted tag, not verified campaign attribution or resulting revenue; "
                "established counts reflect current staff-entered status"
            ))
    rows.append(("outreach_campaign_tagged", "all_campaigns", campaign_tags["tagged_enquiries"],
                 "enquiries", "All tagged enquiry submissions during month, not unique visitors"))
    rows.append(("outreach_campaign_untagged", "none", campaign_tags["untagged_enquiries"],
                 "enquiries", "Submissions without a campaign tag"))
    rows.append(("outreach_campaign_other_top_12", "other",
                 sum(row["enquiries"] for row in campaign_tags["rows"][12:]),
                 "enquiries", "Tagged enquiries beyond the 12 displayed campaign tags; all tag labels are exported above"))
    for currency in ("USD", "GHS"):
        gifts = VerifiedGift.objects.filter(
            status="verified", received_on__gte=start.date(),
            received_on__lt=end.date(),currency_code=currency
        )
        total = gifts.aggregate(value=Sum("amount"))["value"] or Decimal("0")
        rows.append(("verified_gifts",currency,gifts.count(),"gifts","Provider-reconciled only"))
        rows.append(("verified_amount",currency,f"{total:.2f}",currency,"Provider-reconciled only"))
    rows.append((
        "follow_up_unscheduled", "current_open",
        Enquiry.objects.exclude(stage__in=("won","closed"))
        .filter(follow_up_on__isnull=True).count(),
        "enquiries","Open requests without a target follow-up date"
    ))
    rows.append((
        "new_enquiries_unassigned", "current_open",
        Enquiry.objects.filter(stage="new",assigned_to__isnull=True).count(),
        "enquiries","Current unassigned new enquiries, not monthly acquisitions"
    ))
    rows.append((
        "follow_up_overdue","current_open",
        Enquiry.objects.exclude(stage__in=("won", "closed"))
        .filter(follow_up_on__lt=timezone.localdate()).count(),
        "enquiries","Current open backlog, not monthly acquisitions"
    ))
    rows.append((
        "follow_up_due_today","current_open",
        Enquiry.objects.exclude(stage__in=("won", "closed"))
        .filter(follow_up_on=timezone.localdate()).count(),
        "enquiries","Current due-today backlog"
    ))
    approved_activity_count = ImpactResult.objects.filter(
        status="approved", outcome_date__gte=start.date(),
        outcome_date__lt=end.date()
    ).count()
    rows.append((
        "approved_impact_records", "activity_level",
        approved_activity_count, "approved_results",
        "Number of reviewed activity records by activity date; NOT unique beneficiaries"
    ))
    rows.append((
        "draft_impact_records", "current_total",
        ImpactResult.objects.filter(status="draft").count(),
        "draft_results", "Current unreviewed evidence backlog"
    ))
    rows.append((
        "newsletter_subscribers","current_total",
        NewsletterSubscriber.objects.filter(active=True).count(),
        "subscribers","Current balance, not monthly acquisitions"
    ))

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="hope-growth-{month}.csv"'
    response["Cache-Control"] = "no-store, private"
    response["X-Robots-Tag"] = "noindex, nofollow"
    writer = csv.writer(response)
    writer.writerow(["report_month","metric","segment","value","unit","definition"])
    for metric,segment,value,unit,definition in rows:
        writer.writerow([month,metric,segment,value,unit,definition])
    return response
