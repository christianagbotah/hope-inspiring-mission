"""Site-scoped navigation: fewer top-level items, only public Wagtail pages."""
from django.conf import settings as django_settings
from wagtail.models import Site
from .mail_config import delivery_enabled


# Intentional editorial groupings; Wagtail page ancestry and URLs do not
# change. Only direct, live, unrestricted site children are advertised.
PUBLIC_NAV_GROUPS = (
    ("about", "About", ("about-us", "team")),
    ("work", "Our Work", ("projects", "causes", "impact")),
    ("updates", "News & Events", ("news", "events", "gallery")),
    ("involved", "Get Involved", ("volunteer", "partner-with-us")),
)


def site_navigation(request):
    """Build accessible grouped menus without exposing drafts or private pages."""
    canonical_url = request.build_absolute_uri(request.path)
    common = {
        "him_staging": django_settings.HIM_STAGING,
        "him_email_ready": delivery_enabled(),
        "canonical_url": canonical_url,
    }
    try:
        site = getattr(request, "site", None) or Site.objects.filter(
            is_default_site=True
        ).first()
        root = site.root_page.specific if site else None
        public_children = list(
            root.get_children().live().public().specific()
        ) if root else []
        allowed = {
            slug for _, _, slugs in PUBLIC_NAV_GROUPS for slug in slugs
        } | {"contact"}
        pages_by_slug = {
            page.slug: page for page in public_children if page.slug in allowed
        }
        groups = [
            {
                "id": group_id,
                "label": label,
                "pages": [
                    pages_by_slug[slug] for slug in slugs
                    if slug in pages_by_slug
                ],
            }
            for group_id, label, slugs in PUBLIC_NAV_GROUPS
        ]
        # Empty menu parents are not rendered and never point to made-up URLs.
        groups = [group for group in groups if group["pages"]]
        return {
            **common,
            "site_home": root,
            "navigation_groups": groups,
            "navigation_contact": pages_by_slug.get("contact"),
            # Existing consumers can still inspect individual public pages.
            "navigation_pages": list(pages_by_slug.values()),
        }
    except (AttributeError, ValueError):
        return {
            **common,
            "site_home": None,
            "navigation_groups": [],
            "navigation_contact": None,
            "navigation_pages": [],
        }
