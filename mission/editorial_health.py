"""Site-scoped, read-only editorial opportunities for the private growth dashboard.

These are suggestions for an authorised human editor, not SEO errors or
proof of visitor growth. Historical imported posts retain their original dates.
"""
from datetime import timedelta

from django.utils import timezone

from .models import (
    ArticlePage, CampaignPage, EventPage, ImpactStoryPage, ProgramPage,
)


EDITORIAL_TYPES = (CampaignPage, ProgramPage, ArticlePage, ImpactStoryPage, EventPage)
PRIORITY = {
    CampaignPage: 5,
    ProgramPage: 4,
    ArticlePage: 3,
    ImpactStoryPage: 3,
    EventPage: 2,
}


def editorial_health_for_site(site, *, today=None):
    """Inspect only live editorial pages beneath this Wagtail site's root."""
    today = today or timezone.localdate()
    cutoff = today - timedelta(days=90)
    pages = [
        page for page in site.root_page.get_descendants().live().specific()
        if isinstance(page, EDITORIAL_TYPES)
    ]
    missing_description = 0
    missing_summary = 0
    missing_cover = 0
    recent_news = 0
    upcoming_events = 0
    opportunities = []

    for page in pages:
        reasons = []
        if not (page.search_description or "").strip():
            missing_description += 1
            reasons.append("Write a custom search description")
        if len((page.summary or "").strip()) < 50:
            missing_summary += 1
            reasons.append("Strengthen the public summary")
        if not page.cover_image_id:
            missing_cover += 1
            reasons.append("Choose a suitable cover photograph")

        if isinstance(page, ArticlePage) and page.published_date:
            if cutoff <= page.published_date <= today:
                recent_news += 1
        if isinstance(page, EventPage) and page.start_date:
            if page.start_date >= timezone.now():
                upcoming_events += 1

        if reasons:
            score = PRIORITY.get(type(page), 1) + len(reasons)
            opportunities.append({
                "page": page,
                "reasons": reasons,
                "score": score,
            })

    opportunities.sort(key=lambda item: (-item["score"], item["page"].title.casefold()))
    return {
        "page_count": len(pages),
        "missing_description": missing_description,
        "missing_summary": missing_summary,
        "missing_cover": missing_cover,
        "recent_news": recent_news,
        "upcoming_events": upcoming_events,
        "news_window_days": 90,
        "opportunities": opportunities[:12],
        "more_opportunities": max(0, len(opportunities) - 12),
    }
