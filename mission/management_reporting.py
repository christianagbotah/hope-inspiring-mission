"""Truthful, PII-free monthly performance reporting for the mission website.

Snapshot fields are intentionally distinguished from monthly event counts.
The records do not prove that a gift originated from a website visit.
"""
from datetime import date, datetime
from decimal import Decimal

from django.db.models import Count, Sum
from django.utils import timezone
from wagtail.models import Page

from .outreach_measurement import campaign_response_summary
from .first_response_metrics import first_response_summary

from .models import (
    Enquiry, ImpactResult, NewsletterSubscriber, SupportClick,
    VerifiedGift, WebsiteExpense, CampaignPage,
)


MONITORING_STARTED = date(2026, 11, 20)


def next_month(month):
    if month.month == 12:
        return date(month.year + 1, 1, 1)
    return date(month.year, month.month + 1, 1)


def previous_month(month):
    if month.month == 1:
        return date(month.year - 1, 12, 1)
    return date(month.year, month.month - 1, 1)


def monthly_range(month):
    start = timezone.make_aware(datetime(month.year, month.month, 1))
    following = next_month(month)
    end = timezone.make_aware(datetime(following.year, following.month, 1))
    return start, end, following


def parse_month(value, today=None):
    """Return first-of-month or raise ValueError; reject future reporting."""
    import re
    if today is None:
        today = timezone.localdate()
    if value is None or value == "":
        return today.replace(day=1)
    if not re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", value):
        raise ValueError("Month must use YYYY-MM and be between 2000 and 2099")
    year, month = [int(part) for part in value.split("-")]
    chosen = date(year, month, 1)
    if chosen > today.replace(day=1):
        raise ValueError("Reports for future months are not available")
    return chosen


def collected_month(month):
    """Collect recorded actions, not estimated audience or attributable ROI."""
    start, end, following = monthly_range(month)
    leads = Enquiry.objects.filter(received_at__gte=start, received_at__lt=end)
    gifts = VerifiedGift.objects.filter(
        status="verified", received_on__gte=month, received_on__lt=following
    )
    costs = WebsiteExpense.objects.filter(
        status="verified", incurred_on__gte=month, incurred_on__lt=following
    )
    clicks = SupportClick.objects.filter(
        created_at__gte=start, created_at__lt=end
    )
    outcomes = ImpactResult.objects.filter(
        status="approved", outcome_date__gte=month, outcome_date__lt=following
    )

    lead_breakdown = {
        kind: leads.filter(kind=kind).count()
        for kind in ("partnership", "volunteer", "contact")
    }
    source_breakdown = list(
        leads.values("referral_source")
        .annotate(total=Count("pk"))
        .order_by("-total", "referral_source")
    )
    source_labels = dict(Enquiry.SOURCE_CHOICES)
    for row in source_breakdown:
        row["label"] = source_labels.get(
            row["referral_source"], row["referral_source"]
        )

    verified_gifts = {}
    website_costs = {}
    for currency in ("GHS", "USD"):
        gift_qs = gifts.filter(currency_code=currency)
        cost_qs = costs.filter(currency_code=currency)
        verified_gifts[currency] = {
            "total": gift_qs.aggregate(value=Sum("amount"))["value"] or Decimal("0.00"),
            "count": gift_qs.count(),
            "symbol": "₵" if currency == "GHS" else "$",
        }
        website_costs[currency] = {
            "total": cost_qs.aggregate(value=Sum("amount"))["value"] or Decimal("0.00"),
            "count": cost_qs.count(),
            "symbol": "₵" if currency == "GHS" else "$",
        }

    result = {
        "month": month,
        "month_label": month.strftime("%B %Y"),
        "measurement_available": following > MONITORING_STARTED,
        "partial_baseline": month < MONITORING_STARTED < following,
        "enquiries": leads.count(),
        "leads_by_kind": lead_breakdown,
        "sources": source_breakdown,
        "outreach_campaign_response": campaign_response_summary(leads),
        "first_response": first_response_summary(leads),
        "support_clicks": clicks.count(),
        "paypal_clicks": clicks.filter(channel="paypal").count(),
        "cashapp_clicks": clicks.filter(channel="cashapp").count(),
        "campaign_clicks": clicks.filter(channel="campaign").count(),
        "verified_gifts": verified_gifts,
        "website_costs": website_costs,
        "approved_impact_records": outcomes.count(),
        "new_active_subscribers": NewsletterSubscriber.objects.filter(
            subscribed_at__gte=start, subscribed_at__lt=end, active=True
        ).count(),
        "new_pages_published": Page.objects.live().filter(
            depth__gte=3, first_published_at__gte=start,
            first_published_at__lt=end
        ).count(),
        "open_from_month": leads.exclude(stage__in=("won", "closed")).count(),
        "partnership_established_now": leads.filter(
            kind="partnership", stage="won"
        ).count(),
    }
    return result


def comparison_label(current, previous, prior_month):
    if next_month(prior_month) <= MONITORING_STARTED:
        return "No pre-launch baseline"
    if previous == 0:
        return "First recorded activity" if current > 0 else "No recorded change"
    percent = (Decimal(str(current)) - Decimal(str(previous))) * 100 / Decimal(str(previous))
    return f"{percent:+.1f}% vs previous month"


def management_report(month):
    prior_month = previous_month(month)
    current = collected_month(month)
    previous = collected_month(prior_month)
    comparisons = {
        "enquiries": comparison_label(current["enquiries"], previous["enquiries"], prior_month),
        "partnerships": comparison_label(
            current["leads_by_kind"]["partnership"], previous["leads_by_kind"]["partnership"], prior_month
        ),
        "volunteers": comparison_label(
            current["leads_by_kind"]["volunteer"], previous["leads_by_kind"]["volunteer"], prior_month
        ),
        "outbound_clicks": comparison_label(
            current["support_clicks"], previous["support_clicks"], prior_month
        ),
        "impact_records": comparison_label(
            current["approved_impact_records"], previous["approved_impact_records"], prior_month
        ),
    }
    money_rows = []
    for currency in ("GHS", "USD"):
        current_gifts = current["verified_gifts"][currency]
        prior_gifts = previous["verified_gifts"][currency]
        current_costs = current["website_costs"][currency]
        money_rows.append({
            "currency": currency,
            "symbol": current_gifts["symbol"],
            "gifts": current_gifts,
            "costs": current_costs,
            "gift_comparison": comparison_label(
                current_gifts["total"], prior_gifts["total"], prior_month
            ),
            "has_recorded_costs": current_costs["count"] > 0,
        })

    # Tasks are an as-of-now snapshot, intentionally not attributed to the period.
    open_enquiries = Enquiry.objects.exclude(stage__in=("won", "closed"))
    due = open_enquiries.filter(follow_up_on__lt=timezone.localdate()).count()
    pending_review = VerifiedGift.objects.filter(status="pending").count()
    campaigns = CampaignPage.objects.live()
    ready_campaigns = sum(1 for campaign in campaigns if campaign.ready_for_giving)
    pending_impact = ImpactResult.objects.filter(status="draft").count()
    readiness = [
        {
            "label": "Fundraising campaigns",
            "value": f"{ready_campaigns} approved / {campaigns.count()} published",
            "needs_attention": ready_campaigns < campaigns.count(),
            "action": "Verify targets, use of funds and donation accounts for each campaign.",
        },
        {
            "label": "Overdue enquiries",
            "value": due,
            "needs_attention": due > 0,
            "action": "Assign staff and contact open enquiries in the Growth dashboard.",
        },
        {
            "label": "Payments awaiting reconciliation",
            "value": pending_review,
            "needs_attention": pending_review > 0,
            "action": "Check provider statements before marking gifts verified.",
        },
        {
            "label": "Impact records awaiting evidence review",
            "value": pending_impact,
            "needs_attention": pending_impact > 0,
            "action": "Confirm activity records and obtain mission review.",
        },
    ]
    return {
        "selected": current,
        "previous": previous,
        "comparisons": comparisons,
        "money_rows": money_rows,
        "readiness": readiness,
        "today": timezone.localdate(),
        "monitoring_started": MONITORING_STARTED,
        "is_current_month": month == timezone.localdate().replace(day=1),
        "previous_month": prior_month,
        "next_month": next_month(month),
    }
