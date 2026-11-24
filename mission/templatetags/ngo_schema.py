"""Safe, site-scoped NGO structured data from Wagtail organisation settings.

This uses the exact same editable identity as the footer, instead of a
separate hardcoded address and contact information that could become stale.
Only the homepage emits the organisation-wide JSON-LD script.
"""
import json
from urllib.parse import urlsplit

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from wagtail.models import Site

from mission.models import SiteIdentity


register = template.Library()


def _safe_https_url(value):
    if not value:
        return None
    try:
        parsed = urlsplit(value.strip())
        if (parsed.scheme != "https" or not parsed.hostname
                or parsed.username is not None or parsed.password is not None):
            return None
        return value.strip()
    except (TypeError, ValueError):
        return None


def schema_for_request(request):
    """Return plain Python data, excluding empty/unapproved payment details."""
    site = Site.find_for_request(request)
    if site is None:
        return None
    identity = SiteIdentity.for_site(site)
    data = {
        "@context": "https://schema.org",
        "@type": "NGO",
        "name": "Hope Inspiring Mission",
        "url": request.build_absolute_uri("/"),
        "description": (identity.mission or "").strip()[:260]
            or "Supporting education, discipleship and community empowerment.",
    }
    if identity.email:
        data["email"] = identity.email.strip()
    if identity.phone_us or identity.phone_gh:
        data["telephone"] = (identity.phone_us or identity.phone_gh).strip()
    addresses = []
    if (identity.us_address or "").strip():
        addresses.append({
            "@type": "PostalAddress",
            "streetAddress": identity.us_address.strip(),
            "addressCountry": "US",
        })
    if (identity.gh_address or "").strip():
        addresses.append({
            "@type": "PostalAddress",
            "streetAddress": identity.gh_address.strip(),
            "addressCountry": "GH",
        })
    if addresses:
        data["address"] = addresses
    socials = [
        url for url in (
            _safe_https_url(identity.facebook_url),
            _safe_https_url(identity.instagram_url),
            _safe_https_url(identity.youtube_url),
        ) if url
    ]
    if socials:
        data["sameAs"] = list(dict.fromkeys(socials))
    # Payment URLs, donor accounts, internal notes and unverified programme
    # figures must never be advertised in this identity schema.
    return data


@register.simple_tag(takes_context=True)
def ngo_structured_data(context):
    request = context.get("request")
    if request is None:
        return ""
    data = schema_for_request(request)
    if data is None:
        return ""
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    # Escape script-ending markup and HTML-sensitive characters *after* JSON
    # serialisation, without escaping JSON's quotes. This works for arbitrary
    # CMS-supplied text (including literal </script> and Unicode separators).
    for unsafe, escaped in (
        ("&", r"\u0026"), ("<", r"\u003C"), (">", r"\u003E"),
        ("\u2028", r"\u2028"), ("\u2029", r"\u2029"),
    ):
        payload = payload.replace(unsafe, escaped)
    return format_html(
        '<script type="application/ld+json">{}</script>',
        mark_safe(payload),
    )
