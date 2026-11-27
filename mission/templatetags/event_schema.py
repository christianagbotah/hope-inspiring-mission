"""Site-scoped Event JSON-LD for verified, dated public event detail pages.

This is an honest representation of editor-provided information, not a claim
of registration availability, organiser verification or Google eligibility.
"""
import json
from urllib.parse import urlsplit

from django import template
from django.utils import timezone
from django.utils.html import format_html, strip_tags
from django.utils.safestring import mark_safe
from wagtail.models import Site

from mission.models import EventPage

register = template.Library()


def event_schema_for_request(request, page):
    """Return an Event schema only for a dated, located, public site page."""
    if request is None or not isinstance(page, EventPage):
        return None
    if not page.live or page.start_date is None or page.start_date <= timezone.now():
        return None
    venue = (page.venue or "").strip()
    if not venue:
        # Without an approved location, don't imply the venue is known.
        return None
    site = Site.find_for_request(request)
    if site is None or not page.path.startswith(site.root_page.path):
        return None
    if not EventPage.objects.live().public().filter(pk=page.pk).exists():
        return None
    page_url = page.get_url(request=request)
    if not page_url:
        return None
    canonical = request.build_absolute_uri(page_url)
    if (urlsplit(canonical).netloc != request.get_host()
            or urlsplit(canonical).path != request.path):
        return None
    data = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": page.title,
        "startDate": page.start_date.isoformat(),
        "url": canonical,
        "location": {"@type": "Place", "name": venue},
    }
    description = strip_tags((page.search_description or page.summary or "").strip())
    if description:
        data["description"] = description[:300]
    if page.cover_image_id and page.cover_image and page.cover_image.file:
        data["image"] = request.build_absolute_uri(page.cover_image.file.url)
    # Unknown attendance mode, tickets, price, end date, organizer and event
    # status are omitted rather than inferred from the registration URL.
    return data


@register.simple_tag(takes_context=True)
def event_structured_data(context):
    data = event_schema_for_request(context.get("request"), context.get("page"))
    if data is None:
        return ""
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for original, escaped in (
        ("&", r"\u0026"), ("<", r"\u003C"), (">", r"\u003E"),
        ("\u2028", r"\u2028"), ("\u2029", r"\u2029"),
    ):
        payload = payload.replace(original, escaped)
    return format_html('<script type="application/ld+json">{}</script>', mark_safe(payload))
