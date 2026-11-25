"""Safe site-scoped public menu with optional graphical Wagtail editing."""
from itertools import islice
from django.conf import settings as django_settings
from wagtail.models import Site
from .mail_config import delivery_enabled
from .models import PublicNavigationSettings


# Trusted, previously reviewed default when editors have not configured a
# bespoke menu. URLs, Wagtail tree structure and public page content are
# unchanged by navigation settings.
PUBLIC_NAV_GROUPS = (
    ("about", "About", ("about-us", "team")),
    ("work", "Our Work", ("projects", "causes", "impact")),
    ("updates", "News & Events", ("news", "events", "gallery")),
    ("involved", "Get Involved", ("volunteer", "partner-with-us")),
)
# These permanently visible links must not be duplicated inside dropdowns.
DIRECT_NAV_SLUGS = frozenset(("contact", "donate", "privacy-policy"))


def _default_groups(pages_by_slug):
    return [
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


def _configured_groups(menu, public_by_id):
    """Use the editor's approved page IDs, never raw slugs or arbitrary URLs."""
    groups = []
    seen = set()
    for group_index, block in enumerate(menu[:4]):
        if block.block_type != "group":
            continue
        label = (block.value.get("label") or "").strip()[:24]
        if not label:
            continue
        pages = []
        # Wagtail ListValue is a MutableSequence whose slice is not a
        # conventional list of values. Iterate without slicing so saved
        # PageChooserBlock entries resolve reliably.
        for candidate in islice(block.value.get("pages", []), 7):
            # PageChooserBlock returns a Wagtail Page for editor input, but
            # saved StreamField JSON can hold a page ID until materialised.
            # Both forms still go through our public site-root whitelist.
            reference = getattr(candidate, "pk", candidate)
            try:
                reference = int(reference)
            except (TypeError, ValueError, OverflowError):
                continue
            page = public_by_id.get(reference)
            if (
                page is None or page.slug in DIRECT_NAV_SLUGS
                or page.pk in seen
            ):
                continue
            pages.append(page)
            seen.add(page.pk)
        if pages:
            groups.append({
                "id": "editorial-" + str(group_index + 1),
                "label": label,
                "pages": pages,
            })
    return groups


def site_navigation(request):
    """Never list unpublished, restricted or other-site menu destinations."""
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
        public_by_id = {page.pk: page for page in public_children}
        public_by_slug = {page.slug: page for page in public_children}
        approved = {
            slug for _, _, slugs in PUBLIC_NAV_GROUPS for slug in slugs
        } | {"contact"}
        menu = PublicNavigationSettings.objects.filter(site=site).first() if site else None
        if menu and menu.menu_groups:
            groups = _configured_groups(menu.menu_groups, public_by_id)
        else:
            groups = _default_groups({
                slug: page for slug, page in public_by_slug.items()
                if slug in approved
            })
        groups = [group for group in groups if group["pages"]]
        contact = public_by_slug.get("contact")
        ordered = [p for group in groups for p in group["pages"]]
        if contact:
            ordered.append(contact)
        return {
            **common,
            "site_home": root,
            "navigation_groups": groups,
            "navigation_contact": contact,
            "navigation_pages": ordered,
        }
    except (AttributeError, ValueError):
        return {
            **common,
            "site_home": None,
            "navigation_groups": [],
            "navigation_contact": None,
            "navigation_pages": [],
        }
