from django.conf import settings as django_settings
from wagtail.models import Site
from .mail_config import delivery_enabled


def site_navigation(request):
    """A single site-aware navigation tree for every Django template."""
    canonical_url = request.build_absolute_uri(request.path)
    try:
        site = getattr(request, "site", None) or Site.objects.filter(is_default_site=True).first()
        root = site.root_page.specific if site else None
        nav = list(root.get_children().live().public().specific()) if root else []
        include = {"about-us", "projects", "impact", "causes", "team", "news", "gallery", "events", "partner-with-us", "contact"}
        nav = [p for p in nav if p.slug in include]
        nav.sort(key=lambda p: (["about-us", "projects", "impact", "causes", "team", "news", "gallery", "events", "partner-with-us", "contact"].index(p.slug)))
        return {"navigation_pages": nav, "site_home": root, "him_staging":django_settings.HIM_STAGING, "him_email_ready":delivery_enabled(), "canonical_url":canonical_url}
    except (AttributeError, ValueError):
        return {"navigation_pages": [], "site_home": None, "him_staging":django_settings.HIM_STAGING, "him_email_ready":delivery_enabled(), "canonical_url":canonical_url}
